import base64
import time
from typing import Annotated, Literal

from cryptography.exceptions import InvalidTag
from fastapi import APIRouter, HTTPException, Path, Query, Response, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from src.admin import AdminError
from src.api.deps import AdminApp, AdminUser, ServicesDep

router = APIRouter(prefix="/v1/admin", tags=["admin"])

ReviewId = Annotated[int, Path(ge=1)]
Status = Literal["pending", "decided"]


def _fail(exc: AdminError) -> HTTPException:
    return HTTPException(exc.status, exc.code)


@router.get("/summary")
async def summary(svc: ServicesDep, user: AdminApp) -> dict:
    return await svc.admin.summary()


@router.get("/log")
async def log(
    svc: ServicesDep,
    user: AdminApp,
    before: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    actor: int | None = None,
    action: Annotated[str | None, Query(pattern=r"^[a-z_]{1,40}$")] = None,
) -> list[dict]:
    return await svc.admin.feed(before, limit, actor, action)


@router.get("/reviews")
async def reviews(
    svc: ServicesDep,
    user: AdminApp,
    state: Status = "pending",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict]:
    return await svc.admin.reviews(state, user["tg_id"], limit, offset)


@router.get("/reviews/{review_id}")
async def review(svc: ServicesDep, user: AdminUser, review_id: ReviewId) -> dict:
    try:
        return await svc.admin.review(review_id, user["tg_id"])
    except AdminError as exc:
        raise _fail(exc) from None


@router.get("/reviews/{review_id}/diff")
async def review_diff(svc: ServicesDep, user: AdminApp, review_id: ReviewId) -> dict:
    try:
        return await svc.admin.diff(review_id)
    except AdminError as exc:
        raise _fail(exc) from None


@router.post("/reviews/{review_id}/download")
async def download_ticket(svc: ServicesDep, user: AdminApp, review_id: ReviewId, response: Response) -> dict:
    try:
        item = await svc.admin.item(review_id)
    except AdminError as exc:
        raise _fail(exc) from None
    ticket = svc.admin.vault.seal(
        [user["tg_id"], review_id, item["sha256"], int(time.time()) + svc.settings.review_download_ttl], "review-diff"
    )
    response.headers["Cache-Control"] = "no-store"
    return {"ticket": base64.urlsafe_b64encode(ticket).decode()}


@router.api_route("/download.diff", methods=["GET", "HEAD"], response_class=PlainTextResponse)
async def download_diff(
    svc: ServicesDep, ticket: Annotated[str, Query(min_length=40, max_length=512, pattern=r"^[A-Za-z0-9_-]+=*$")]
) -> PlainTextResponse:
    try:
        admin_id, review_id, sha, until = svc.admin.vault.open(base64.urlsafe_b64decode(ticket), "review-diff")
    except (InvalidTag, ValueError):
        raise HTTPException(403, "invalid_download") from None
    if time.time() >= until or not svc.admin.is_admin(admin_id):
        raise HTTPException(403, "expired_download")
    try:
        item = await svc.admin.item(review_id)
        if item["sha256"] != sha:
            raise HTTPException(410, "review_changed")
        diff = await svc.admin.diff(review_id, full=True)
    except AdminError as exc:
        raise _fail(exc) from None
    if not diff["available"] or not diff["text"]:
        raise HTTPException(404, "no_diff")
    filename = (
        diff["name"]
        if "revision" in diff
        else f"{diff['name'].removesuffix('.py')}-{diff['from_revision'][:10]}-{diff['to_revision'][:10]}.diff"
    )
    return PlainTextResponse(
        diff["text"],
        media_type="application/octet-stream",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Allow-Origin": "https://web.telegram.org",
        },
    )


@router.get("/reviews/{review_id}/source", response_class=PlainTextResponse)
async def review_source(svc: ServicesDep, user: AdminUser, review_id: ReviewId) -> PlainTextResponse:
    try:
        item, source = await svc.admin.candidate(review_id)
    except AdminError as exc:
        raise _fail(exc) from None
    return PlainTextResponse(
        source,
        media_type="text/plain; charset=utf-8",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'inline; filename="{item["path"].rsplit("/", 1)[-1]}"',
        },
    )


@router.post("/reviews/{review_id}/sign-request", status_code=status.HTTP_204_NO_CONTENT)
async def sign_request(svc: ServicesDep, user: AdminApp, review_id: ReviewId) -> None:
    try:
        await svc.admin.request_sign(review_id, user["tg_id"])
    except AdminError as exc:
        raise _fail(exc) from None


class SignBody(BaseModel):
    payload: Annotated[str, Field(min_length=10, max_length=400)]
    signature: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{86}$")]
    reason: Annotated[str | None, Field(max_length=500)] = None


@router.post("/reviews/{review_id}/signatures")
async def sign(svc: ServicesDep, user: AdminUser, review_id: ReviewId, body: SignBody) -> dict:
    if not svc.writes.allow(f"sign:{user['tg_id']}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "sign_rate_limited")
    try:
        return await svc.admin.sign(review_id, user["tg_id"], body.payload, body.signature, body.reason)
    except AdminError as exc:
        raise _fail(exc) from None


class DecideBody(BaseModel):
    accept: bool
    reason: Annotated[str | None, Field(max_length=500)] = None


@router.post("/reviews/{review_id}/decision")
async def decide(svc: ServicesDep, user: AdminApp, review_id: ReviewId, body: DecideBody) -> dict:
    try:
        return await svc.admin.decide_remove(review_id, user["tg_id"], body.accept, body.reason)
    except AdminError as exc:
        raise _fail(exc) from None


@router.get("/sign/inbox")
async def sign_inbox(svc: ServicesDep, user: AdminUser) -> list[dict]:
    return await svc.admin.sign_inbox(user["tg_id"])


@router.get("/sign/revisions")
async def unsigned_revisions(
    svc: ServicesDep, user: AdminUser, limit: Annotated[int, Query(ge=1, le=500)] = 500
) -> list[dict]:
    try:
        return await svc.admin.unsigned_revisions(user["tg_id"], limit)
    except AdminError as exc:
        raise _fail(exc) from None


class RevisionsBody(BaseModel):
    items: Annotated[list[SignBody], Field(min_length=1, max_length=500)]


@router.post("/sign/revisions")
async def sign_revisions(svc: ServicesDep, user: AdminUser, body: RevisionsBody) -> dict:
    try:
        return {"signed": await svc.admin.sign_revisions(user["tg_id"], [item.model_dump() for item in body.items])}
    except AdminError as exc:
        raise _fail(exc) from None


class SignedBody(BaseModel):
    count: Annotated[int, Field(ge=0, le=10**7)]


@router.post("/sign/revisions/done", status_code=status.HTTP_204_NO_CONTENT)
async def signed_all(svc: ServicesDep, user: AdminUser, body: SignedBody) -> None:
    await svc.admin.signed_all(user["tg_id"], body.count)


class KeyBody(BaseModel):
    public_key: Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{43}$")]


@router.put("/key")
async def register_key(svc: ServicesDep, user: AdminUser, body: KeyBody) -> dict:
    try:
        row = await svc.admin.register_key(user["tg_id"], body.public_key)
    except AdminError as exc:
        raise _fail(exc) from None
    return {"public_key": row["public_key"], "created_at": row["created_at"]}


@router.delete("/key", status_code=status.HTTP_204_NO_CONTENT)
async def reset_key(svc: ServicesDep, user: AdminApp) -> None:
    if not await svc.admin.reset_key(user["tg_id"]):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no_key")


@router.get("/binds")
async def binds(
    svc: ServicesDep,
    user: AdminApp,
    state: Status = "pending",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict]:
    return await svc.admin.binds(state, user["tg_id"], limit, offset)


class BindDecision(BaseModel):
    approve: bool
    reason: Annotated[str | None, Field(max_length=500)] = None


@router.post("/binds/{bind_id}")
async def decide_bind(
    svc: ServicesDep, user: AdminApp, bind_id: Annotated[int, Path(ge=1)], body: BindDecision
) -> dict:
    try:
        return await svc.admin.decide_bind(user["tg_id"], bind_id, body.approve, body.reason)
    except AdminError as exc:
        raise _fail(exc) from None


@router.get("/users")
async def find_user(
    svc: ServicesDep, user: AdminApp, query: Annotated[str, Query(min_length=1, max_length=141)]
) -> dict:
    try:
        return await svc.admin.find_user(query)
    except AdminError as exc:
        raise _fail(exc) from None


@router.get("/bans")
async def bans(
    svc: ServicesDep,
    user: AdminApp,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict]:
    return await svc.admin.bans(limit, offset)


class BanBody(BaseModel):
    reason: Annotated[str | None, Field(max_length=500)] = None
    purge: bool = False


TgId = Annotated[int, Path(ge=1, le=10**13)]


@router.put("/users/{tg_id}/ban")
async def ban(svc: ServicesDep, user: AdminApp, tg_id: TgId, body: BanBody) -> dict:
    try:
        return await svc.admin.ban(user["tg_id"], tg_id, body.reason, body.purge)
    except AdminError as exc:
        raise _fail(exc) from None


@router.delete("/users/{tg_id}/ban")
async def unban(svc: ServicesDep, user: AdminApp, tg_id: TgId) -> dict:
    try:
        return await svc.admin.unban(user["tg_id"], tg_id)
    except AdminError as exc:
        raise _fail(exc) from None


@router.get("/repos")
async def repos(svc: ServicesDep, user: AdminApp) -> list[dict]:
    return await svc.admin.repos()


class RepoBody(BaseModel):
    repo: Annotated[str, Field(min_length=3, max_length=300)]


Owner = Annotated[str, Path(pattern=r"^[A-Za-z0-9-]{1,39}$")]
Name = Annotated[str, Path(pattern=r"^[A-Za-z0-9._-]{1,100}$")]


@router.post("/repos", status_code=status.HTTP_204_NO_CONTENT)
async def add_repo(svc: ServicesDep, user: AdminApp, body: RepoBody) -> None:
    try:
        await svc.admin.add_repo(user["tg_id"], body.repo)
    except AdminError as exc:
        raise _fail(exc) from None


@router.delete("/repos/{owner}/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def disable_repo(svc: ServicesDep, user: AdminApp, owner: Owner, name: Name) -> None:
    try:
        await svc.admin.disable_repo(user["tg_id"], f"{owner}/{name}")
    except AdminError as exc:
        raise _fail(exc) from None


@router.delete("/repos/{owner}/{name}/binding", status_code=status.HTTP_204_NO_CONTENT)
async def unlink_repo(svc: ServicesDep, user: AdminApp, owner: Owner, name: Name) -> None:
    try:
        await svc.admin.unlink_repo(user["tg_id"], f"{owner}/{name}")
    except AdminError as exc:
        raise _fail(exc) from None


class ModuleBody(BaseModel):
    url: Annotated[str, Field(min_length=20, max_length=500)]


@router.post("/modules")
async def queue_module(svc: ServicesDep, user: AdminApp, body: ModuleBody) -> dict:
    try:
        return await svc.admin.queue_module(user["tg_id"], body.url)
    except AdminError as exc:
        raise _fail(exc) from None


ModuleId = Annotated[str, Path(pattern=r"^[a-z2-7]{12}$")]


@router.delete("/modules/{module_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_module(svc: ServicesDep, user: AdminApp, module_id: ModuleId) -> None:
    try:
        await svc.admin.delete_module(user["tg_id"], module_id)
    except AdminError as exc:
        raise _fail(exc) from None


@router.get("/modules/{module_id}/voters")
async def voters(svc: ServicesDep, user: AdminApp, module_id: ModuleId) -> dict:
    try:
        return await svc.admin.voters(module_id)
    except AdminError as exc:
        raise _fail(exc) from None


@router.delete("/collections/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_collection(
    svc: ServicesDep, user: AdminApp, collection_id: Annotated[str, Path(pattern=r"^[a-z2-7]{10}$")]
) -> None:
    try:
        await svc.admin.delete_collection(user["tg_id"], collection_id)
    except AdminError as exc:
        raise _fail(exc) from None


@router.get("/collections/{collection_id}/voters")
async def collection_voters(
    svc: ServicesDep, user: AdminApp, collection_id: Annotated[str, Path(pattern=r"^[a-z2-7]{10}$")]
) -> dict:
    try:
        return await svc.admin.collection_voters(collection_id)
    except AdminError as exc:
        raise _fail(exc) from None
