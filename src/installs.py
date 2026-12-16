import asyncio
import contextlib
import logging
import re
from collections import defaultdict
from typing import Any, Literal
from urllib.parse import unquote

from psycopg import AsyncConnection

from src.config import get_settings
from src.db import Database

log = logging.getLogger(__name__)

Via = Literal["app", "bot", "module"]
Action = Literal["install", "uninstall"]
Result = Literal["success", "overwrite", "error", "requirements"]


async def connected(db: Database, uid: bytes) -> bool:
    return bool(
        await db.fetchval(
            "select connected_at > now() - make_interval(secs => %s) from users where uid = %s",
            get_settings().install_connected_window,
            uid,
        )
    )


async def queue(
    db: Database,
    uid: bytes,
    modules: list[dict[str, Any]],
    via: Via,
    action: Action = "install",
    collection: str | None = None,
) -> list[int]:
    async with db.tx() as conn:
        ids = []
        for module in modules:
            cursor = await conn.execute(
                "insert into installs (uid, module_id, revision, via, action, collection_id) "
                "values (%s, %s, %s, %s, %s, %s) returning id",
                (uid, module["id"], module["revision"], via, action, collection),
            )
            ids.append((await cursor.fetchone())["id"])
        return ids


async def claim(db: Database, uid: bytes, platform: str, uninstall: bool) -> list[dict[str, Any]]:
    async with db.tx() as conn:
        await conn.execute(
            "update users set connected_at = now(), platform = %s where uid = %s",
            (platform, uid),
        )
        await conn.execute(
            "update installs set status = 'failed', detail = 'timeout', done_at = now() "
            "where uid = %s and status = 'queued' and created_at <= now() - make_interval(secs => %s)",
            (uid, get_settings().install_queue_timeout),
        )
        cursor = await conn.execute(
            "update installs i set status = 'sent' from modules m where i.id in ("
            "select id from installs where uid = %s and status = 'queued' and (action = 'install' or %s) "
            "order by id for update skip locked) and m.id = i.module_id "
            "returning i.id, i.module_id, i.revision, i.action, m.name, m.platform, m.repo, m.path",
            (uid, uninstall),
        )
        return await cursor.fetchall()


async def finish(db: Database, uid: bytes, install_id: int, result: Result, deps: list[str]) -> bool:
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
        await db.execute("delete from user_modules where uid = %s and module_id = %s", uid, row["module_id"])
    elif row and done:
        await remember(db, uid, {row["module_id"]: row["revision"]})
    return row is not None


async def outcome(db: Database, install_id: int, seconds: float) -> dict[str, Any] | None:
    poll = get_settings().install_poll_interval
    for _ in range(int(seconds / poll)):
        row = await db.fetchrow("select status, detail from installs where id = %s", install_id)
        if row and row["status"] in ("installed", "failed"):
            return row
        await asyncio.sleep(poll)
    await db.execute(
        "update installs set status = 'failed', detail = 'timeout', done_at = now() "
        "where id = %s and status in ('queued', 'sent')",
        install_id,
    )
    return None


async def outcomes(db: Database, install_ids: list[int], seconds: float) -> list[str]:
    poll = get_settings().install_poll_interval
    for _ in range(int(seconds / poll)):
        rows = await db.fetch("select status from installs where id = any(%s)", install_ids)
        if all(row["status"] in ("installed", "failed") for row in rows):
            break
        await asyncio.sleep(poll)
    return [row["status"] for row in rows]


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


async def remember(db: Database, uid: bytes, versions: dict[str, str | None]) -> None:
    await db.execute(
        "insert into user_modules (uid, module_id, revision) select %s, * from unnest(%s::text[], %s::text[]) "
        "on conflict (uid, module_id) do update set revision = excluded.revision, synced_at = now()",
        uid,
        list(versions),
        list(versions.values()),
    )


async def sync(db: Database, uid: bytes, loaded: list[dict[str, Any]]) -> list[str]:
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
        elif found := re.match(
            r"https?://(?:raw\.githubusercontent\.com/([^/]+/[^/]+)/|github\.com/([^/]+/[^/]+)/(?:raw|blob)/)(.+)",
            origin.split("?")[0],
        ):
            repos.append((found.group(1) or found.group(2)).lower())
            rests.append(unquote(found.group(3)))
        if item.get("name"):
            names.append(item["name"].lower())
    rows = await db.fetch(
        "select id from modules where not removed and ("
        "revision = any(%s) or id = any(%s) "
        "or exists (select 1 from unnest(%s::text[], %s::text[]) o (repo, rest) "
        "where lower(modules.repo) = o.repo and (o.rest = modules.path or o.rest like '%%/' || modules.path)) "
        "or lower(name) in (select n from unnest(%s::text[]) n "
        "where (select count(*) from modules x where not x.removed and lower(x.name) = n) = 1))",
        shas,
        direct,
        repos,
        rests,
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
    await db.execute("delete from user_modules where uid = %s and not (module_id = any(%s))", uid, ids)
    await remember(db, uid, dict.fromkeys(ids) | {row["module_id"]: row["sha256"] for row in known})
    return ids
