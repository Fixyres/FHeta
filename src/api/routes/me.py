from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Header, HTTPException, Path, Query, Request, status
from pydantic import BaseModel, Field

from src import installs
from src.admin import AdminError
from src.api.deps import CurrentUser, OptionalUser, ServicesDep
from src.api.routes.modules import ModuleId, _module
from src.api.schemas import DeveloperDashboard, DeveloperProfile, ModuleCard, card
from src.api.services import Services
from src.catalog.models import Platform, platforms

router = APIRouter(prefix="/v1", tags=["me"])

InstallId = Annotated[int, Path(ge=1)]
Userbot = Annotated[str, Header(alias="X-Userbot", pattern=r"^([0-9a-f]{32})?$")]


class InstallReport(BaseModel):
    result: installs.Result
    deps: list[Annotated[str, Field(max_length=100)]] = Field(default_factory=list, max_length=50)


def _install(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "action": row["action"],
        "module_id": row["module_id"],
        "name": row["name"],
        "platform": row["platform"],
        "revision": row["revision"],
        "repo": row["repo"],
        "path": row["path"],
    }


@router.get("/me")
async def me(svc: ServicesDep, user: CurrentUser) -> dict:
    tried = user["profile_tried_at"]
    if user["via"] == "app" and (
        tried is None or datetime.now(UTC) - tried > timedelta(seconds=svc.settings.profiles_fresh)
    ):
        user |= await svc.profiles.refresh(user["uid"], user["tg_id"], user["photo"], user["photo_id"]) or {}
    rows = await svc.db.fetch(
        "select u.module_id, min(u.revision) as revision, bool_or(u.revision <> m.revision) as outdated "
        "from user_modules u join modules m on m.id = u.module_id where u.uid = %s group by u.module_id",
        user["uid"],
    )
    bots = await installs.userbots(svc.db, user["uid"])
    return {
        "name": user["name"],
        "username": user["username"],
        "photo": user["photo"],
        "lang": user["lang"],
        "platform": user["platform"],
        "connected": bool(bots),
        "legacy": bool(bots) and not installs.modern(bots),
        "installs": not bots or any(bot["accepts_installs"] for bot in bots),
        "admin": user["tg_id"] in svc.settings.admin_ids,
        "bot": svc.settings.bot_username,
        "repo": ((await svc.bindings.binding(user["uid"])) or {}).get("repo"),
        "userbot": {"prefix": user["prefix"], "bot": user["inline_bot"]} if user["prefix"] else None,
        "installed": [row["module_id"] for row in rows],
        "outdated": [row["module_id"] for row in rows if row["outdated"]],
        "revisions": {row["module_id"]: row["revision"] for row in rows if row["revision"]},
    }


class LangRequest(BaseModel):
    lang: Literal["ua", "ru", "en", "de", "fr", "jp", "uz", "kz"]


@router.put("/me/lang", status_code=status.HTTP_204_NO_CONTENT)
async def set_lang(svc: ServicesDep, user: CurrentUser, body: LangRequest) -> None:
    if body.lang != user["lang"]:
        await svc.users.set_lang(user["tg_id"], body.lang)


class UserbotRequest(BaseModel):
    prefix: Annotated[str, Field(min_length=1, max_length=32)]
    bot: Annotated[str | None, Field(pattern=r"^[A-Za-z0-9_]{4,32}$")] = None


@router.put("/me/userbot", status_code=status.HTTP_204_NO_CONTENT)
async def set_userbot(svc: ServicesDep, user: CurrentUser, body: UserbotRequest) -> None:
    await svc.users.set_userbot(user["uid"], body.prefix, body.bot)


class LoadedModule(BaseModel):
    name: Annotated[str | None, Field(max_length=200)] = None
    origin: Annotated[str | None, Field(max_length=2000)] = None
    sha256: Annotated[str | None, Field(pattern=r"^[0-9a-f]{64}$")] = None


class LoadedRequest(BaseModel):
    modules: Annotated[list[LoadedModule], Field(max_length=1000)]


@router.put("/me/modules")
async def set_modules(svc: ServicesDep, user: CurrentUser, body: LoadedRequest, userbot: Userbot = "") -> dict:
    ids = await installs.sync(svc.db, user["uid"], userbot, [m.model_dump() for m in body.modules])
    return {"installed": ids}


class InstallRequest(BaseModel):
    module_id: Annotated[str | None, Field(pattern=r"^[a-z2-7]{12}$")] = None
    collection_id: Annotated[str | None, Field(pattern=r"^[a-z2-7]{10}$")] = None
    revision: Annotated[str | None, Field(pattern=r"^[0-9a-f]{64}$")] = None
    done: bool = False
    action: installs.Action = "install"


@router.post("/me/installs", status_code=status.HTTP_202_ACCEPTED)
async def install(svc: ServicesDep, user: CurrentUser, body: InstallRequest, userbot: Userbot = "") -> dict:
    if (body.module_id is None) == (body.collection_id is None) or (body.done and body.module_id is None):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "give module_id or collection_id")
    if body.revision and (body.module_id is None or body.done or body.action == "uninstall"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "revision needs one module_id")
    if body.action == "uninstall" and (body.module_id is None or body.done):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "uninstall takes one module_id")
    if not svc.writes.allow(f"install:{user['uid'].hex()}"):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "slow down")
    if body.collection_id:
        found = await svc.social.collection(body.collection_id, user["uid"])
        if not found:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "collection not found")
        modules = found["modules"]
    else:
        modules = [await _module(svc, body.module_id)]
    if body.revision:
        if not await svc.db.fetchval(
            "select exists (select 1 from revisions where module_id = %s and sha256 = %s)",
            body.module_id,
            body.revision,
        ):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "revision not found")
        modules = [modules[0] | {"revision": body.revision}]
    if body.done:
        await svc.db.execute(
            "insert into installs (uid, module_id, revision, via, status, done_at) "
            "values (%s, %s, %s, 'module', 'installed', now())",
            user["uid"],
            modules[0]["id"],
            modules[0]["revision"],
        )
        await installs.remember(svc.db, user["uid"], userbot, {modules[0]["id"]: modules[0]["revision"]})
        return {"ids": [], "skipped": 0}
    if user["via"] != "app":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "installs are queued from the app")
    bots = await installs.userbots(svc.db, user["uid"])
    if not bots:
        raise HTTPException(status.HTTP_409_CONFLICT, "fheta module is not connected")
    if body.action == "install":
        bots = installs.modern(bots)
        if not bots:
            raise HTTPException(status.HTTP_409_CONFLICT, "fheta is outdated")
    accepting = [bot for bot in bots if bot["accepts_installs"]]
    if not accepting:
        raise HTTPException(status.HTTP_409_CONFLICT, "installs are disabled")
    if body.action == "uninstall":
        if not await svc.db.fetchval(
            "select exists (select 1 from user_modules where uid = %s and module_id = %s)",
            user["uid"],
            modules[0]["id"],
        ):
            raise HTTPException(status.HTTP_409_CONFLICT, "module is not installed")
        return {"ids": await installs.queue(svc.db, user["uid"], modules, "app", accepting, "uninstall"), "skipped": 0}
    allowed = [m for m in modules if installs.fits(m, accepting)]
    if not allowed:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "installs are disabled"
            if installs.fits(modules[0], bots)
            else "module needs ataraxia"
            if modules[0]["platform"] == "ataraxia"
            else "module needs heroku",
        )
    return {
        "ids": await installs.queue(svc.db, user["uid"], allowed, "app", accepting, collection=body.collection_id),
        "skipped": len(modules) - len(allowed),
    }


@router.get("/me/installs/{install_id}")
async def install_status(svc: ServicesDep, user: CurrentUser, install_id: InstallId) -> dict:
    row = await svc.db.fetchrow(
        "select id, module_id, action, status, detail from installs where id = %s and uid = %s",
        install_id,
        user["uid"],
    )
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "install not found")
    return row


@router.patch("/me/installs/{install_id}", status_code=status.HTTP_204_NO_CONTENT)
async def install_report(
    svc: ServicesDep, user: CurrentUser, install_id: InstallId, body: InstallReport, userbot: Userbot = ""
) -> None:
    if not await installs.finish(svc.db, user["uid"], userbot, install_id, body.result, body.deps):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "install not found")


@router.post("/me/inbox")
async def inbox(
    svc: ServicesDep,
    user: CurrentUser,
    platform: Platform = "heroku",
    wait: Annotated[int, Query(ge=0, le=25)] = 0,
    uninstall: bool = False,
    accept: bool = True,
    userbot: Userbot = "",
) -> list[dict]:
    claimed = await installs.claim(svc.db, user["uid"], userbot, platform, uninstall, accept)
    if not claimed and wait and accept:
        await svc.hub.wait(user["uid"], wait)
        claimed = await installs.claim(svc.db, user["uid"], userbot, platform, uninstall, accept)
    return [_install(row) for row in claimed]


@router.post("/modules/{module_id}/views", status_code=status.HTTP_204_NO_CONTENT)
async def view(svc: ServicesDep, request: Request, user: OptionalUser, module_id: ModuleId) -> None:
    await _module(svc, module_id)
    viewer = user["uid"].hex() if user else request.client.host if request.client else "unknown"
    if svc.views.allow(f"{viewer}:{module_id}"):
        await svc.social.view(module_id)


@router.get("/me/developer", response_model=DeveloperDashboard)
async def developer(svc: ServicesDep, user: CurrentUser, repo: str | None = None) -> dict:
    binding = await svc.bindings.dashboard(user["uid"], repo)
    if not binding:
        if repo:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "repo not bound")
        return {"repo": None, "modules": [], "reviews": []}
    found = await svc.social.developer(binding["repo"])
    return {
        "repo": binding["repo"],
        "modules": [
            card(m, svc.settings.public_url) | {"installs": m["installs"]}
            for m in await svc.bindings.attach(found["modules"])
        ],
        "reviews": await svc.admin.verdicts(found["reviews"]),
    }


@router.get("/me/developer/stats")
async def developer_stats(
    svc: ServicesDep, user: CurrentUser, days: Literal["7", "30", "90", "365"] = "30", repo: str | None = None
) -> dict:
    binding = await svc.bindings.dashboard(user["uid"], repo)
    if not binding:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "repo not bound")
    unit, count = {"7": ("day", 7), "30": ("day", 30), "90": ("week", 13), "365": ("month", 12)}[days]
    return await svc.social.stats(binding["repo"], unit, count)


async def _profile(svc: Services, user: dict[str, Any] | None, person: dict[str, Any], repo: str | None) -> dict:
    modules = (
        await svc.db.fetch(
            "select * from modules where not removed and lower(repo) = lower(%s) "
            "order by likes - dislikes desc, likes desc, name",
            repo,
        )
        if repo
        else []
    )
    collections = await svc.social.collections(user["uid"] if user else None, owner=person["uid"])
    return {
        "key": person["uid"].hex(),
        "name": person["name"],
        "username": person["username"],
        "photo": person["photo"],
        "repo": repo,
        "banned": person["banned"],
        "admin": person["tg_id"] in svc.settings.admin_ids,
        "modules": [card(m, svc.settings.public_url) for m in await svc.bindings.attach(modules)],
        "collections": [c for c in collections if c["public"] and c["size"]],
    }


@router.get("/developers/{login}/{name}", response_model=DeveloperProfile)
async def developer_profile(
    svc: ServicesDep,
    user: OptionalUser,
    login: Annotated[str, Path(pattern=r"^[A-Za-z0-9-]{1,39}$")],
    name: Annotated[str, Path(pattern=r"^[A-Za-z0-9._-]{1,100}$")],
) -> dict:
    binding = await svc.db.fetchrow(
        "select uid, repo from repo_binds where status = 'approved' and lower(repo) = lower(%s)",
        f"{login}/{name}",
    )
    person = binding and await svc.users.by_uid(binding["uid"])
    if not person:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "developer not found")
    return await _profile(svc, user, person, binding["repo"])


@router.get("/people/{key}", response_model=DeveloperProfile)
async def person_profile(
    svc: ServicesDep, user: OptionalUser, key: Annotated[str, Path(pattern=r"^[0-9a-f]{64}$")]
) -> dict:
    person = await svc.users.by_uid(bytes.fromhex(key))
    if not person:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "user not found")
    binding = await svc.bindings.binding(person["uid"])
    return await _profile(svc, user, person, binding["repo"] if binding else None)


Sort = Literal["popular", "new", "updated"]


@router.get("/modules", response_model=list[ModuleCard])
async def feed(
    svc: ServicesDep,
    sort: Sort = "popular",
    userbot: Platform = "heroku",
    official_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict]:
    rows = await svc.db.fetch(
        {
            "popular": "select * from modules where not removed and platform = any(%s) and (official or not %s) "
            "order by likes - dislikes desc, likes desc, name limit %s offset %s",
            "new": "select * from modules where not removed and platform = any(%s) and (official or not %s) "
            "order by created_at desc limit %s offset %s",
            "updated": "select * from modules where not removed and platform = any(%s) and (official or not %s) "
            "order by updated_at desc limit %s offset %s",
        }[sort],
        platforms(userbot),
        official_only,
        limit,
        offset,
    )
    return [card(m, svc.settings.public_url) for m in await svc.bindings.attach(rows)]


@router.delete("/me/developer/modules/{module_id}", status_code=status.HTTP_204_NO_CONTENT)
async def drop_module(svc: ServicesDep, user: CurrentUser, module_id: ModuleId) -> None:
    if user["via"] != "app":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "app only")
    try:
        await svc.admin.drop_own_module(user["uid"], user["tg_id"], module_id)
    except AdminError as exc:
        raise HTTPException(exc.status, exc.code) from None


@router.delete("/me/developer/repo", status_code=status.HTTP_204_NO_CONTENT)
async def drop_repo(svc: ServicesDep, user: CurrentUser) -> None:
    if user["via"] != "app":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "app only")
    try:
        await svc.admin.drop_own_repo(user["uid"], user["tg_id"])
    except AdminError as exc:
        raise HTTPException(exc.status, exc.code) from None
