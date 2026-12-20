import asyncio
import difflib
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from fastapi.responses import PlainTextResponse

from src.api.deps import CurrentUser, OptionalUser, ServicesDep
from src.api.render import diff_view, highlighted
from src.api.schemas import (
    Diff,
    HighlightedSource,
    ModuleDetail,
    Rating,
    RatingRequest,
    Revision,
    SearchResponse,
    card,
    detail,
    rating,
)
from src.catalog.models import Platform, platforms
from src.search.engine import SearchResult

router = APIRouter(prefix="/v1", tags=["modules"])

ModuleId = Annotated[str, Path(pattern=r"^[a-z2-7]{12}$")]
RevisionSha = Annotated[str | None, Query(pattern=r"^[0-9a-f]{64}$")]


async def _module(svc: ServicesDep, module_id: str) -> dict:
    module = await svc.catalog.get(module_id)
    if not module:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "module not found")
    return module


async def _source(svc: ServicesDep, module_id: str, revision: str | None) -> dict:
    found = await svc.catalog.source(module_id, revision)
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "revision not found")
    return found


@router.get("/search", response_model=SearchResponse)
async def search(
    svc: ServicesDep,
    user: OptionalUser,
    query: Annotated[str, Query(min_length=1)],
    userbot: Platform = "heroku",
    official_only: bool = False,
    preview: bool = False,
) -> dict:
    text = " ".join(query.split())
    if not text:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "empty query")
    if len(text) > svc.settings.query_max_length:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "query too long")

    async def modules() -> SearchResult:
        semantic = not preview and user is not None and await svc.users.consume_semantic(user["tg_id"], svc.quota)
        return await svc.engine.search(text, userbot, official_only, semantic)

    collections = []
    if official_only:
        found = await modules()
    else:
        found, collections = await asyncio.gather(
            modules(), svc.social.find_collections(text, user["uid"] if user else None, userbot)
        )

    entries = [c.entry.module for c in found.items]
    entries.extend(m for collection in collections for m in collection["modules"])
    attached = await svc.bindings.attach(entries)
    offset = len(found.items)
    results = [
        card(m, svc.settings.public_url, c.likes, c.dislikes)
        for c, m in zip(found.items, attached[:offset], strict=True)
    ]
    for collection in collections:
        end = offset + len(collection["modules"])
        collection["modules"] = attached[offset:end]
        offset = end
    return {"query": text, "mode": found.mode, "collections": collections, "results": results}


@router.get("/modules/{module_id}", response_model=ModuleDetail)
async def module(svc: ServicesDep, module_id: ModuleId) -> dict:
    return detail((await svc.bindings.attach([await _module(svc, module_id)]))[0], svc.settings.public_url)


@router.get("/modules/{module_id}/revisions", response_model=list[Revision])
async def revisions(svc: ServicesDep, module_id: ModuleId) -> list[dict]:
    await _module(svc, module_id)
    return [
        {"revision": r["sha256"], "created_at": r["created_at"], "has_diff": bool(r["previous"])}
        for r in await svc.catalog.revisions(module_id)
    ]


@router.api_route("/modules/{module_id}/source", methods=["GET", "HEAD"], response_class=PlainTextResponse)
async def source(
    svc: ServicesDep, module_id: ModuleId, revision: RevisionSha = None, download: bool = False
) -> PlainTextResponse:
    module = await _module(svc, module_id)
    found = await _source(svc, module_id, revision)
    filename = module["path"].rsplit("/", 1)[-1]
    headers = {
        "Content-Disposition": f'{"attachment" if download else "inline"}; filename="{filename}"',
        "Cache-Control": "no-cache",
    }
    if download:
        headers["Access-Control-Allow-Origin"] = "https://web.telegram.org"
    return PlainTextResponse(
        found["source"],
        media_type="application/octet-stream" if download else "text/x-python; charset=utf-8",
        headers=headers,
    )


@router.get("/modules/{module_id}/source/highlighted", response_model=HighlightedSource)
async def highlighted_source(svc: ServicesDep, module_id: ModuleId, revision: RevisionSha = None) -> dict:
    found = await _source(svc, module_id, revision)
    return {"revision": found["sha256"], "created_at": found["created_at"], "lines": highlighted(found["source"])}


async def _pair(
    svc: ServicesDep, module_id: str, from_revision: str | None, to_revision: str | None
) -> tuple[dict, dict]:
    new = await _source(svc, module_id, to_revision)
    if from_revision:
        await _module(svc, module_id)
        old = await svc.catalog.source(module_id, from_revision)
    else:
        old = await svc.catalog.previous_revision(module_id, new["sha256"])
    if not old:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no earlier revision")
    return old, new


@router.get("/modules/{module_id}/diff", response_model=Diff)
async def diff(
    svc: ServicesDep, module_id: ModuleId, from_revision: RevisionSha = None, to_revision: RevisionSha = None
) -> dict:
    old, new = await _pair(svc, module_id, from_revision, to_revision)
    return {
        "from_revision": old["sha256"],
        "to_revision": new["sha256"],
        "hunks": diff_view(old["source"], new["source"]),
    }


@router.api_route("/modules/{module_id}/diff/raw", methods=["GET", "HEAD"], response_class=PlainTextResponse)
async def raw_diff(
    svc: ServicesDep,
    module_id: ModuleId,
    from_revision: RevisionSha = None,
    to_revision: RevisionSha = None,
    download: bool = False,
) -> PlainTextResponse:
    module = await _module(svc, module_id)
    old, new = await _pair(svc, module_id, from_revision, to_revision)
    name = module["path"].rsplit("/", 1)[-1]
    text = "".join(
        difflib.unified_diff(
            old["source"].splitlines(keepends=True),
            new["source"].splitlines(keepends=True),
            f"a/{name}@{old['sha256'][:10]}",
            f"b/{name}@{new['sha256'][:10]}",
        )
    )
    filename = f"{name.removesuffix('.py')}-{old['sha256'][:10]}-{new['sha256'][:10]}.diff"
    headers = {
        "Content-Disposition": f'{"attachment" if download else "inline"}; filename="{filename}"',
        "Cache-Control": "no-cache",
    }
    if download:
        headers["Access-Control-Allow-Origin"] = "https://web.telegram.org"
    return PlainTextResponse(
        text,
        media_type="application/octet-stream" if download else "text/x-diff; charset=utf-8",
        headers=headers,
    )


@router.get("/modules/{module_id}/rating", response_model=Rating)
async def get_rating(svc: ServicesDep, user: OptionalUser, module_id: ModuleId) -> dict:
    await _module(svc, module_id)
    mine = await svc.users.my_vote(module_id, user["tg_id"]) if user else 0
    return rating(await svc.users.counts(module_id), mine)


@router.put("/modules/{module_id}/rating", response_model=Rating)
async def rate(svc: ServicesDep, user: CurrentUser, module_id: ModuleId, body: RatingRequest) -> dict:
    await _module(svc, module_id)
    value = 1 if body.vote == "like" else -1
    return rating(await svc.users.vote(module_id, user["tg_id"], value), value)


@router.delete("/modules/{module_id}/rating", response_model=Rating)
async def unrate(svc: ServicesDep, user: CurrentUser, module_id: ModuleId) -> dict:
    await _module(svc, module_id)
    return rating(await svc.users.unvote(module_id, user["tg_id"]), 0)


@router.get("/ratings")
async def ratings(svc: ServicesDep, userbot: Platform = "heroku") -> list[dict]:
    return await svc.db.fetch(
        "select id, name, author, likes, dislikes from modules where not removed and platform = any(%s) order by id",
        platforms(userbot),
    )


@router.get("/modules/{module_id}/signatures")
async def signatures(
    svc: ServicesDep, module_id: ModuleId, revision: Annotated[str, Query(pattern=r"^[0-9a-f]{64}$")]
) -> dict:
    return {
        "needed": svc.admin.needed(),
        "signatures": await svc.admin.revision_signatures(module_id, revision),
    }


@router.get("/signatures/legacy", response_class=PlainTextResponse)
async def legacy(svc: ServicesDep) -> PlainTextResponse:
    return PlainTextResponse(
        await svc.admin.legacy(),
        media_type="text/plain; charset=utf-8",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@router.get("/signatures/keys")
async def keys(svc: ServicesDep) -> list[dict]:
    return [
        {"admin": member["id"], "key": member["key"], "fingerprint": member["fingerprint"]}
        for member in await svc.admin.team()
        if member["key"]
    ]
