import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from psycopg_pool import PoolTimeout

from src.admin import Admin
from src.api.deps import block_banned
from src.api.gate import Gate
from src.api.renderer import RenderBusy, Renderer, RenderLimited
from src.api.routes import admin, binds, me, modules, social, web
from src.api.services import AuthCache, Services
from src.api.shared import Board, Limiter
from src.catalog.service import Catalog
from src.config import Settings, get_settings
from src.db import ReadTimeout, connect
from src.installs import Hub
from src.limits import RateLimited
from src.search.engine import SearchEngine
from src.search.index import CatalogIndex
from src.search.voyage import Voyage
from src.security import Keyring, Vault
from src.social import Social
from src.users.bindings import Bindings, GitHub
from src.users.profiles import Profiles
from src.users.service import Quota, Users

log = logging.getLogger(__name__)


async def beat(board: Board, number: int) -> None:
    while True:
        board.beat(number)
        await asyncio.sleep(1)


async def build_services(settings: Settings, board: Board) -> Services:
    db = await connect(
        settings,
        "fheta-api",
        size=max(4, settings.pg_api_pool // settings.api_workers),
        timeout=settings.pg_api_pool_timeout,
        read_timeout=settings.pg_api_read_timeout,
    )
    vault = Vault(settings.data_key.get_secret_value())
    users = Users(db, Keyring(settings.token_pepper.get_secret_value()), vault)
    voyage = Voyage(settings)
    index = CatalogIndex(db, settings.voyage_embed_dim)
    catalog = Catalog(db)
    bindings = Bindings(db, users, settings)
    social = Social(db, settings)
    renderer = Renderer(settings)
    return Services(
        settings=settings,
        db=db,
        catalog=catalog,
        users=users,
        index=index,
        voyage=voyage,
        engine=SearchEngine(index, voyage, db, settings),
        auth=AuthCache(users, settings.auth_cache_ttl, settings.auth_cache_size),
        limiter=Limiter(board, "ip", settings.ip_rate_per_minute),
        writes=Limiter(board, "write", settings.writes_per_minute),
        views=Limiter(board, "view", settings.views_per_minute),
        renders=Limiter(board, "render", settings.render_rate_per_minute),
        renderer=renderer,
        quota=Quota(settings.semantic_per_minute, settings.semantic_per_day, settings.semantic_per_week),
        social=social,
        hub=Hub(settings.pg_dsn.get_secret_value()),
        bindings=bindings,
        github=GitHub(settings),
        profiles=Profiles(db, vault, settings),
        admin=Admin(db, settings, catalog, users, vault, bindings, social, renderer),
    )


def create_app(settings: Settings | None = None, board: Board | None = None, number: int = 0) -> FastAPI:
    settings = settings or get_settings()
    board = board or Board()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        svc = await build_services(settings, board)
        app.state.services = svc
        await svc.index.refresh()
        svc.tasks.append(asyncio.create_task(svc.index.follow(settings.index_refresh_interval)))
        svc.tasks.append(asyncio.create_task(svc.hub.run()))
        svc.tasks.append(asyncio.create_task(beat(board, number)))
        try:
            yield
        finally:
            for task in svc.tasks:
                task.cancel()
            await svc.renderer.close()
            await svc.voyage.close()
            await svc.profiles.close()
            await svc.db.close()

    app = FastAPI(
        title="FHeta",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        dependencies=[Depends(block_banned)],
    )

    @app.exception_handler(RateLimited)
    async def rate_limited(request: Request, exc: RateLimited) -> JSONResponse:
        return JSONResponse(
            {"detail": f"{exc.action}_rate_limited"}, status_code=429, headers={"Retry-After": str(exc.seconds)}
        )

    @app.exception_handler(RenderLimited)
    async def render_limited(request: Request, exc: RenderLimited) -> JSONResponse:
        return JSONResponse({"detail": "too many requests"}, status_code=429, headers={"Retry-After": "5"})

    @app.exception_handler(PoolTimeout)
    @app.exception_handler(ReadTimeout)
    @app.exception_handler(RenderBusy)
    async def overloaded(request: Request, exc: Exception) -> JSONResponse:
        log.warning("%s: %s %s", type(exc).__name__, request.method, request.url.path)
        return JSONResponse({"detail": "overloaded"}, status_code=503, headers={"Retry-After": "3"})

    app.add_middleware(Gate, settings=settings)
    app.include_router(me.router)
    app.include_router(modules.router)
    app.include_router(social.router)
    app.include_router(binds.router)
    app.include_router(admin.router)
    app.include_router(web.router)
    return app
