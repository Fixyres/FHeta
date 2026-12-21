import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, Response

from src.admin import Admin
from src.api.deps import block_banned
from src.api.routes import admin, binds, me, modules, social, web
from src.api.services import AuthCache, IpLimiter, Services
from src.catalog.service import Catalog
from src.config import Settings, get_settings
from src.db import connect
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


async def build_services(settings: Settings) -> Services:
    db = await connect(settings, "fheta-api")
    vault = Vault(settings.data_key.get_secret_value())
    users = Users(db, Keyring(settings.token_pepper.get_secret_value()), vault)
    voyage = Voyage(settings)
    index = CatalogIndex(db, settings.voyage_embed_dim, settings.self_repo)
    catalog = Catalog(db)
    bindings = Bindings(db, users, settings)
    social = Social(db, settings)
    return Services(
        settings=settings,
        db=db,
        catalog=catalog,
        users=users,
        index=index,
        voyage=voyage,
        engine=SearchEngine(index, voyage, db, settings),
        auth=AuthCache(users, settings.auth_cache_ttl, settings.auth_cache_size),
        limiter=IpLimiter(settings.ip_rate_per_minute),
        writes=IpLimiter(settings.writes_per_minute),
        views=IpLimiter(settings.views_per_minute),
        quota=Quota(settings.semantic_per_minute, settings.semantic_per_day, settings.semantic_per_week),
        social=social,
        hub=Hub(settings.pg_dsn.get_secret_value()),
        bindings=bindings,
        github=GitHub(settings),
        profiles=Profiles(db, vault, settings),
        admin=Admin(db, settings, catalog, users, vault, bindings, social),
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        svc = await build_services(settings)
        app.state.services = svc
        await svc.index.refresh()
        svc.tasks.append(asyncio.create_task(svc.index.follow(settings.index_refresh_interval)))
        svc.tasks.append(asyncio.create_task(svc.hub.run()))
        try:
            yield
        finally:
            for task in svc.tasks:
                task.cancel()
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

    own = urlsplit(settings.public_url)
    origin = f"{own.scheme}://{own.netloc}"

    @app.middleware("http")
    async def guard(request: Request, call_next) -> Response:
        if request.url.path.startswith("/v1/"):
            site = request.headers.get("sec-fetch-site")
            sender = request.headers.get("origin")
            foreign = sender is not None and sender != origin and request.method not in ("GET", "HEAD", "OPTIONS")
            telegram_file = (
                request.url.path == "/v1/admin/download.diff"
                and request.method in ("GET", "HEAD")
                and sender in (None, "https://web.telegram.org")
            )
            if (site == "cross-site" and not telegram_file) or foreign:
                return JSONResponse({"detail": "forbidden"}, status_code=403)
        ip = request.client.host if request.client else "unknown"
        if not request.app.state.services.limiter.allow(ip):
            return JSONResponse({"detail": "too many requests"}, status_code=429, headers={"Retry-After": "60"})
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = settings.content_security_policy
        return response

    app.include_router(me.router)
    app.include_router(modules.router)
    app.include_router(social.router)
    app.include_router(binds.router)
    app.include_router(admin.router)
    app.include_router(web.router)
    return app
