import asyncio
import contextlib
import logging
import re
from collections import defaultdict
from typing import Any, Literal

from psycopg import AsyncConnection

from src.catalog.models import platforms
from src.config import get_settings
from src.db import Database
from src.hosts import parse_origin

log = logging.getLogger(__name__)

Via = Literal["app", "bot", "module"]
Action = Literal["install", "uninstall"]
Result = Literal["success", "overwrite", "error", "requirements", "unsigned"]


async def userbots(db: Database, uid: bytes) -> list[dict[str, Any]]:
    return await db.fetch(
        "select id, platform, accepts_installs from userbots "
        "where uid = %s and connected_at > now() - make_interval(secs => %s) order by id",
        uid,
        get_settings().install_connected_window,
    )


def modern(bots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [bot for bot in bots if bot["id"]]


def fits(module: dict[str, Any], bots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [bot for bot in bots if module["platform"] in platforms(bot["platform"])]


async def queue(
    db: Database,
    uid: bytes,
    modules: list[dict[str, Any]],
    via: Via,
    bots: list[dict[str, Any]],
    action: Action = "install",
    collection: str | None = None,
) -> list[int]:
    async with db.tx() as conn:
        ids = []
        for module in modules:
            targets = fits(module, bots)
            if action == "uninstall":
                cursor = await conn.execute(
                    "select userbot from user_modules where uid = %s and module_id = %s", (uid, module["id"])
                )
                owners = {row["userbot"] for row in await cursor.fetchall()}
                targets = [bot for bot in bots if bot["id"] in owners or "" in owners] or bots
            for bot in targets:
                cursor = await conn.execute(
                    "insert into installs (uid, module_id, revision, via, action, collection_id, userbot) "
                    "values (%s, %s, %s, %s, %s, %s, %s) returning id",
                    (uid, module["id"], module["revision"], via, action, collection, bot["id"]),
                )
                ids.append((await cursor.fetchone())["id"])
        return ids


async def claim(
    db: Database, uid: bytes, userbot: str, platform: str, uninstall: bool, accept: bool
) -> list[dict[str, Any]]:
    # nearly every poll finds nothing new, and one read is enough to know that
    if await db.fetchval(
        "select exists (select 1 from userbots where uid = %s and id = %s and platform = %s and accepts_installs = %s "
        "and connected_at > now() - make_interval(secs => %s)) "
        "and not (%s and exists (select 1 from installs where uid = %s and status = 'queued'))",
        uid,
        userbot,
        platform,
        accept,
        get_settings().install_heartbeat,
        accept,
        uid,
    ):
        return []
    async with db.tx(durable=False) as conn:
        await conn.execute(
            "insert into userbots (uid, id, platform, accepts_installs) values (%s, %s, %s, %s) "
            "on conflict (uid, id) do update set platform = excluded.platform, "
            "accepts_installs = excluded.accepts_installs, connected_at = now()",
            (uid, userbot, platform, accept),
        )
        if userbot:
            await conn.execute("delete from userbots where uid = %s and id = ''", (uid,))
        await conn.execute(
            "update users set connected_at = now(), platform = (select platform from userbots "
            "where uid = %s and connected_at > now() - make_interval(secs => %s) order by array_position("
            "array['ataraxia', 'mcub', 'heroku', 'hikka', 'ethene', 'hotaru'], platform) limit 1) where uid = ("
            "select uid from users where uid = %s for no key update skip locked)",
            (uid, get_settings().install_connected_window, uid),
        )
        if not accept:
            return []
        await conn.execute(
            "update installs set status = 'failed', detail = 'timeout', done_at = now() "
            "where uid = %s and status = 'queued' and created_at <= now() - make_interval(secs => %s)",
            (uid, get_settings().install_queue_timeout),
        )
        cursor = await conn.execute(
            "update installs i set status = 'sent' from modules m where i.id in ("
            "select id from installs where uid = %s and status = 'queued' and case action when 'install' then %s else %s end "
            "and (userbot is null or userbot = %s) order by id for update skip locked) and m.id = i.module_id "
            "returning i.id, i.module_id, i.revision, i.action, m.name, m.platform, m.repo, m.path",
            (uid, bool(userbot), uninstall, userbot),
        )
        return await cursor.fetchall()


async def finish(db: Database, uid: bytes, userbot: str, install_id: int, result: Result, deps: list[str]) -> bool:
    detail = f"requirements:{', '.join(deps)}" if result == "requirements" and deps else result
    done = result in ("success", "overwrite")
    row = await db.fetchrow(
        "update installs set status = case when not %s then 'failed' when action = 'uninstall' then 'removed' "
        "else 'installed' end, detail = %s, done_at = now() "
        "where id = %s and uid = %s and status in ('queued', 'sent') returning module_id, revision, action",
        done,
        detail,
        install_id,
        uid,
    )
    if row and done and row["action"] == "uninstall":
        await db.execute(
            "delete from user_modules where uid = %s and userbot in (%s, '') and module_id = %s",
            uid,
            userbot,
            row["module_id"],
        )
    elif row and done:
        await remember(db, uid, userbot, {row["module_id"]: row["revision"]})
    return row is not None


async def outcome(db: Database, install_ids: list[int], seconds: float) -> dict[str, Any] | None:
    poll = get_settings().install_poll_interval
    for _ in range(int(seconds / poll)):
        rows = await db.fetch("select status, detail from installs where id = any(%s)", install_ids)
        if rows and all(row["status"] in ("installed", "failed") for row in rows):
            return next((row for row in rows if row["status"] == "failed"), rows[0])
        await asyncio.sleep(poll)
    await db.execute(
        "update installs set status = 'failed', detail = 'timeout', done_at = now() "
        "where id = any(%s) and status in ('queued', 'sent')",
        install_ids,
    )
    return None


async def outcomes(db: Database, install_ids: list[int], seconds: float) -> dict[str, str]:
    poll = get_settings().install_poll_interval
    for _ in range(int(seconds / poll)):
        rows = await db.fetch("select module_id, status from installs where id = any(%s)", install_ids)
        if all(row["status"] in ("installed", "failed") for row in rows):
            break
        await asyncio.sleep(poll)
    results: dict[str, str] = {}
    for row in rows:
        if results.get(row["module_id"]) != "failed" and row["status"] != "installed":
            results[row["module_id"]] = "failed" if row["status"] == "failed" else "pending"
        else:
            results.setdefault(row["module_id"], row["status"])
    return results


class Hub:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn
        self.waiters: defaultdict[str, set[asyncio.Event]] = defaultdict(set)

    async def run(self) -> None:
        while True:
            try:
                async with await AsyncConnection.connect(self.dsn, autocommit=True) as conn:
                    await conn.execute("listen installs")
                    async for note in conn.notifies():
                        for event in self.waiters.get(note.payload, ()):
                            event.set()
            except Exception:
                log.exception("install hub failed")
            for events in self.waiters.values():
                for event in events:
                    event.set()
            await asyncio.sleep(get_settings().install_hub_reconnect)

    async def wait(self, uid: bytes, seconds: float) -> None:
        key = uid.hex()
        event = asyncio.Event()
        self.waiters[key].add(event)
        try:
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(event.wait(), seconds)
        finally:
            self.waiters[key].discard(event)
            if not self.waiters[key]:
                del self.waiters[key]


async def remember(db: Database, uid: bytes, userbot: str, versions: dict[str, str | None]) -> None:
    await db.execute(
        "insert into user_modules (uid, userbot, module_id, revision) "
        "select %s, %s, * from unnest(%s::text[], %s::text[]) "
        "on conflict (uid, userbot, module_id) do update set revision = excluded.revision, synced_at = now()",
        uid,
        userbot,
        list(versions),
        list(versions.values()),
    )


async def sync(db: Database, uid: bytes, userbot: str, loaded: list[dict[str, Any]]) -> list[str]:
    platform = await db.fetchval("select platform from userbots where uid = %s and id = %s", uid, userbot)
    kinds = platforms(platform) if platform else platforms("ataraxia", "ethene", "mcub", "hotaru")
    shas = [m["sha256"] for m in loaded if m.get("sha256")]
    direct: list[str] = []
    pinned: list[str] = []
    repos: list[str] = []
    rests: list[str] = []
    names: list[str] = []
    for item in loaded:
        origin = item.get("origin") or ""
        if found := re.search(r"/v1/modules/([a-z2-7]{12})/source", origin):
            direct.append(found.group(1))
            if found := re.search(r"[?&]revision=([0-9a-f]{64})", origin):
                pinned.append(found.group(1))
        elif parsed := parse_origin(origin):
            repos.append(parsed[0])
            rests.append(parsed[1])
        if item.get("name"):
            names.append(item["name"].lower())
    rows = await db.fetch(
        "select id from modules where not removed and ("
        "revision = any(%s) or id = any(%s) "
        "or exists (select 1 from unnest(%s::text[], %s::text[]) o (repo, rest) "
        "where lower(modules.repo) = o.repo and (o.rest = modules.path or o.rest like '%%/' || modules.path)) "
        "or id in (select min(id) from modules where not removed and platform = any(%s) "
        "group by lower(name) having count(*) = 1 and lower(name) = any(%s)))",
        shas,
        direct,
        repos,
        rests,
        kinds,
        names,
    )
    ids = [row["id"] for row in rows]
    known = await db.fetch(
        "select module_id, sha256 from revisions where module_id = any(%s) and (sha256 = any(%s) or sha256 = any(%s)) "
        "order by sha256 = any(%s)",
        ids,
        shas,
        pinned,
        shas,
    )
    await db.execute(
        "delete from user_modules where uid = %s "
        "and (userbot = %s and not (module_id = any(%s)) or userbot = '' and %s)",
        uid,
        userbot,
        ids,
        bool(userbot),
    )
    await remember(db, uid, userbot, dict.fromkeys(ids) | {row["module_id"]: row["sha256"] for row in known})
    return ids
