import base64
import binascii
from html import escape
from typing import Annotated, Any, Literal

import httpx
from fastapi import APIRouter, HTTPException, Path, Query, Request, Response, status
from pydantic import BaseModel, Field

from src.api.deps import CurrentUser, OptionalUser, ServicesDep
from src.api.routes.modules import ModuleId, _module
from src.api.schemas import Vote, card
from src.social import InvalidCollectionModules

router = APIRouter(prefix="/v1", tags=["social"])

CommentId = Annotated[int, Path(ge=1)]
CollectionId = Annotated[str, Path(pattern=r"^[a-z2-7]{10}$")]
Descriptions = dict[Literal["en", "ru", "uk", "de", "fr", "ja", "uz", "kk"], Annotated[str, Field(max_length=500)]]


class CommentBody(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    parent_id: int | None = None


class CommentEdit(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class VoteBody(BaseModel):
    vote: Vote


class CollectionBody(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=500)
    descriptions: Descriptions = Field(default_factory=dict)
    public: bool = True
    modules: list[Annotated[str, Field(pattern=r"^[a-z2-7]{12}$")]] = Field(default_factory=list, max_length=200)
    avatar: str | None = Field(default=None, max_length=7_000_000)


class CollectionEdit(BaseModel):
    modules: list[Annotated[str, Field(pattern=r"^[a-z2-7]{12}$")]] | None = Field(default=None, max_length=200)
    avatar: str | None = Field(default=None, max_length=7_000_000)
    name: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    descriptions: Descriptions | None = None
    public: bool | None = None


def _slow(svc: ServicesDep, user: dict[str, Any], kind: str) -> None:
    if not svc.writes.allow(f"{kind}:{user['uid'].hex()}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "slow down")


def _translations(value: dict[str, str]) -> dict[str, str]:
    return {lang: text.strip() for lang, text in sorted(value.items()) if text.strip()}


async def _encoded(svc: ServicesDep, value: str) -> tuple[bytes, str]:
    try:
        data = base64.b64decode(value, validate=True)
    except binascii.Error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "avatar_invalid") from None
    if len(data) > svc.settings.avatar_max_bytes:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "avatar_too_large")
    encoded = await svc.social.encode_avatar(data)
    if encoded is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "avatar_invalid")
    return encoded


def _text(value: str) -> str:
    text = value.replace("\x00", " ").strip()
    if not text:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "empty text")
    return text


async def _own_comment(svc: ServicesDep, user: dict[str, Any], comment_id: int, admin: bool) -> None:
    owner = await svc.social.comment_owner(comment_id)
    if owner is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "comment not found")
    if owner != user["uid"] and not (admin and user["tg_id"] in svc.settings.admin_ids):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not yours")


async def _visible(svc: ServicesDep, user: dict[str, Any] | None, cid: str) -> None:
    if not await svc.social.visible(cid, user["uid"] if user else None):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "collection not found")


async def _post(svc: ServicesDep, user: dict[str, Any], body: CommentBody, **target: str) -> dict:
    _slow(svc, user, "comment")
    comment_id = await svc.social.add_comment(user["uid"], _text(body.body), body.parent_id, **target)
    if comment_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "parent not found")
    return await svc.social.comment(comment_id, user["uid"])


async def _own_collection(svc: ServicesDep, user: dict[str, Any], cid: str) -> None:
    owner = await svc.social.owner(cid)
    if owner is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "collection not found")
    if owner != user["uid"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not yours")


@router.get("/modules/{module_id}/comments")
async def comments(
    svc: ServicesDep,
    user: OptionalUser,
    module_id: ModuleId,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> dict:
    await _module(svc, module_id)
    return await svc.social.comments(module_id, user["uid"] if user else None, limit, offset)


@router.post("/modules/{module_id}/comments", status_code=status.HTTP_201_CREATED)
async def add_comment(svc: ServicesDep, user: CurrentUser, module_id: ModuleId, body: CommentBody) -> dict:
    await _module(svc, module_id)
    return await _post(svc, user, body, module=module_id)


@router.get("/collections/{cid}/comments")
async def collection_comments(
    svc: ServicesDep,
    user: OptionalUser,
    cid: CollectionId,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> dict:
    await _visible(svc, user, cid)
    if not await svc.social.public(cid):
        return {"total": 0, "more": False, "items": []}
    return await svc.social.comments(cid, user["uid"] if user else None, limit, offset)


@router.post("/collections/{cid}/comments", status_code=status.HTTP_201_CREATED)
async def add_collection_comment(svc: ServicesDep, user: CurrentUser, cid: CollectionId, body: CommentBody) -> dict:
    await _visible(svc, user, cid)
    if not await svc.social.public(cid):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "comments off")
    return await _post(svc, user, body, collection=cid)


@router.patch("/comments/{comment_id}")
async def edit_comment(svc: ServicesDep, user: CurrentUser, comment_id: CommentId, body: CommentEdit) -> dict:
    await _own_comment(svc, user, comment_id, False)
    _slow(svc, user, "comment")
    await svc.social.edit_comment(comment_id, _text(body.body))
    return await svc.social.comment(comment_id, user["uid"])


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comment(svc: ServicesDep, user: CurrentUser, comment_id: CommentId) -> None:
    await _own_comment(svc, user, comment_id, True)
    owner = await svc.social.comment_owner(comment_id)
    if owner != user["uid"]:
        await svc.admin.comment_deleted(user["tg_id"], comment_id, owner)
    await svc.social.delete_comment(comment_id)


async def _vote(svc: ServicesDep, user: dict[str, Any], comment_id: int, value: int) -> dict:
    _slow(svc, user, "vote")
    counts = await svc.social.vote_comment(comment_id, user["uid"], value)
    if counts is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "comment not found")
    return counts | {"my_vote": {1: "like", -1: "dislike"}.get(value)}


@router.put("/comments/{comment_id}/rating")
async def rate_comment(svc: ServicesDep, user: CurrentUser, comment_id: CommentId, body: VoteBody) -> dict:
    return await _vote(svc, user, comment_id, 1 if body.vote == "like" else -1)


@router.delete("/comments/{comment_id}/rating")
async def unrate_comment(svc: ServicesDep, user: CurrentUser, comment_id: CommentId) -> dict:
    return await _vote(svc, user, comment_id, 0)


@router.get("/collections")
async def popular_collections(svc: ServicesDep, user: OptionalUser) -> list[dict]:
    return await svc.social.collections(user["uid"] if user else None)


@router.get("/me/collections")
async def my_collections(
    svc: ServicesDep,
    user: CurrentUser,
    module: Annotated[str | None, Query(pattern=r"^[a-z2-7]{12}$")] = None,
) -> list[dict]:
    return await svc.social.collections(user["uid"], owner=user["uid"], module=module)


@router.post("/collections", status_code=status.HTTP_201_CREATED)
async def create_collection(svc: ServicesDep, user: CurrentUser, body: CollectionBody) -> dict:
    if not body.modules:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "collection_needs_module")
    _slow(svc, user, "collection")
    cid = await svc.social.create_collection(
        user["uid"],
        _text(body.name),
        body.description.strip(),
        _translations(body.descriptions),
        body.public,
        body.modules,
        await _encoded(svc, body.avatar) if body.avatar is not None else None,
    )
    if cid is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "module not found")
    return await collection(svc, user, cid)


@router.get("/collections/{cid}")
async def collection(svc: ServicesDep, user: OptionalUser, cid: CollectionId) -> dict:
    found = await svc.social.collection(cid, user["uid"] if user else None)
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "collection not found")
    found["modules"] = [card(m, svc.settings.public_url) for m in await svc.bindings.attach(found["modules"])]
    return found


@router.get("/collections/{cid}/history")
async def collection_history(svc: ServicesDep, user: OptionalUser, cid: CollectionId) -> list[dict]:
    await _visible(svc, user, cid)
    return await svc.social.history(cid)


async def _update(svc: ServicesDep, cid: str, **changes: Any) -> None:
    try:
        if not await svc.social.update_collection(cid, **changes):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "collection not found")
    except InvalidCollectionModules:
        if "remove" in changes:
            raise HTTPException(status.HTTP_409_CONFLICT, "collection_needs_module") from None
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_collection_modules") from None


@router.patch("/collections/{cid}")
async def edit_collection(svc: ServicesDep, user: CurrentUser, cid: CollectionId, body: CollectionEdit) -> dict:
    await _own_collection(svc, user, cid)
    _slow(svc, user, "collection")
    if body.modules == []:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "collection_needs_module")
    await _update(
        svc,
        cid,
        name=_text(body.name) if body.name is not None else None,
        description=body.description.strip() if body.description is not None else None,
        descriptions=_translations(body.descriptions) if body.descriptions is not None else None,
        public=body.public,
        modules=body.modules,
        avatar=await _encoded(svc, body.avatar) if body.avatar is not None else None,
        remove_avatar="avatar" in body.model_fields_set and body.avatar is None,
    )
    return await collection(svc, user, cid)


@router.delete("/collections/{cid}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_collection(svc: ServicesDep, user: CurrentUser, cid: CollectionId) -> None:
    await _own_collection(svc, user, cid)
    await svc.social.delete_collection(cid)


@router.put("/collections/{cid}/modules/{module_id}", status_code=status.HTTP_204_NO_CONTENT)
async def add_to_collection(svc: ServicesDep, user: CurrentUser, cid: CollectionId, module_id: ModuleId) -> None:
    await _own_collection(svc, user, cid)
    await _module(svc, module_id)
    _slow(svc, user, "collection")
    await _update(svc, cid, add=module_id)


@router.delete("/collections/{cid}/modules/{module_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_from_collection(svc: ServicesDep, user: CurrentUser, cid: CollectionId, module_id: ModuleId) -> None:
    await _own_collection(svc, user, cid)
    _slow(svc, user, "collection")
    await _update(svc, cid, remove=module_id)


async def _rate_collection(svc: ServicesDep, user: dict[str, Any], cid: str, value: int) -> dict:
    await _visible(svc, user, cid)
    _slow(svc, user, "vote")
    counts = await svc.social.vote_collection(cid, user["uid"], value)
    return counts | {"my_vote": {1: "like", -1: "dislike"}.get(value)}


@router.put("/collections/{cid}/avatar")
async def set_avatar(svc: ServicesDep, user: CurrentUser, cid: CollectionId, request: Request) -> dict:
    await _own_collection(svc, user, cid)
    _slow(svc, user, "avatar")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > svc.settings.avatar_max_bytes:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "avatar_too_large")
    avatar = await svc.social.encode_avatar(bytes(data))
    if avatar is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "avatar_invalid")
    await _update(svc, cid, avatar=avatar)
    return await collection(svc, user, cid)


@router.delete("/collections/{cid}/avatar")
async def remove_avatar(svc: ServicesDep, user: CurrentUser, cid: CollectionId) -> dict:
    await _own_collection(svc, user, cid)
    _slow(svc, user, "avatar")
    await _update(svc, cid, remove_avatar=True)
    return await collection(svc, user, cid)


@router.get("/collections/{cid}/avatar.{ext}")
async def avatar(
    svc: ServicesDep,
    cid: CollectionId,
    ext: Annotated[str, Path(pattern=r"^(jpg|png)$")],
    v: Annotated[str, Query(pattern=r"^[0-9a-f]{16}$")],
    request: Request,
) -> Response:
    found = await svc.social.avatar(cid, v, "image/png" if ext == "png" else "image/jpeg")
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "avatar not found")
    headers = {"Cache-Control": "public, max-age=31536000, immutable", "ETag": f'"{found["etag"]}"'}
    if request.headers.get("if-none-match") == headers["ETag"]:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    return Response(found["data"], media_type=found["mime"], headers=headers)


@router.get("/photos/{etag}.jpg")
async def photo(svc: ServicesDep, etag: Annotated[str, Path(pattern=r"^[0-9a-f]{16}$")], request: Request) -> Response:
    headers = {"Cache-Control": "public, max-age=31536000, immutable", "ETag": f'"{etag}"'}
    if request.headers.get("if-none-match") == headers["ETag"]:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers=headers)
    data = await svc.db.fetchval(
        "select data from user_photos where etag = %s union all select data from handle_photos where etag = %s limit 1",
        etag,
        etag,
    )
    if data is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "photo not found")
    return Response(data, media_type="image/jpeg", headers=headers)


@router.put("/collections/{cid}/rating")
async def rate_collection(svc: ServicesDep, user: CurrentUser, cid: CollectionId, body: VoteBody) -> dict:
    return await _rate_collection(svc, user, cid, 1 if body.vote == "like" else -1)


@router.delete("/collections/{cid}/rating")
async def unrate_collection(svc: ServicesDep, user: CurrentUser, cid: CollectionId) -> dict:
    return await _rate_collection(svc, user, cid, 0)


class ShareBody(BaseModel):
    kind: Literal["module", "collection"]
    id: str = Field(pattern=r"^[a-z2-7]{10,12}$")
    lang: str = Field(default="en", max_length=8)


@router.post("/share")
async def prepare_share(svc: ServicesDep, user: CurrentUser, body: ShareBody) -> dict:
    if body.kind == "module":
        module = await _module(svc, body.id)
        name, author = module["name"], module.get("author")
    else:
        found = await svc.social.collection(body.id, user["uid"])
        if not found:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "collection not found")
        name, author = found["name"], found["owner"]["name"] or found["owner"]["username"]
    link = f"{svc.settings.telegram_url}/{svc.settings.bot_username}?startapp={body.kind}_{body.id}"
    phrase = {
        "ru": "{name} от {author}",
        "uk": "{name} від {author}",
        "de": "{name} von {author}",
        "fr": "{name} par {author}",
        "ja": "{author} の {name}",
        "uz": "{name}, muallif {author}",
        "kk": "{name}, авторы {author}",
    }.get(body.lang, "{name} by {author}")
    text = phrase.format(name=escape(name), author=escape(author)) if author else escape(name)
    kind = {
        "module": {"ru": "Модуль", "uk": "Модуль", "de": "Modul", "ja": "モジュール", "uz": "Modul", "kk": "Модуль"},
        "collection": {
            "ru": "Коллекция",
            "uk": "Колекція",
            "de": "Sammlung",
            "ja": "コレクション",
            "uz": "To'plam",
            "kk": "Жинақ",
        },
    }[body.kind].get(body.lang, body.kind.capitalize())
    text = f"{kind} {text}"
    result = {
        "type": "article",
        "id": f"{body.kind}_{body.id}",
        "title": name,
        "input_message_content": {
            "message_text": f'<b><a href="{link}">{text}</a></b>',
            "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True},
        },
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(svc.settings.telegram_api_timeout)) as http:
            response = await http.post(
                f"{svc.settings.telegram_api_url}/bot{svc.settings.bot_token.get_secret_value()}/savePreparedInlineMessage",
                json={
                    "user_id": user["tg_id"],
                    "result": result,
                    "allow_user_chats": True,
                    "allow_bot_chats": True,
                    "allow_group_chats": True,
                    "allow_channel_chats": True,
                },
            )
        prepared = response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "share_failed") from None
    if not prepared.get("ok"):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "share_failed")
    return {"id": prepared["result"]["id"]}
