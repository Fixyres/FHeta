import re
import time
from typing import Any

import httpx
from psycopg.types.json import Jsonb

from src.config import Settings, get_settings
from src.db import Database
from src.limits import check_bind
from src.users.service import Users


class BindError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def normalize_repo(value: str) -> str | None:
    match = re.fullmatch(
        r"(?:(?:https?://)?(?:www\.)?github\.com/|git@github\.com:)?"
        r"([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9._-]{1,100}?)(?:\.git)?/?(?:[/?#].*)?",
        value.strip(),
        flags=re.IGNORECASE,
    )
    if not match or match.group(2) in (".", ".."):
        return None
    return f"{match.group(1)}/{match.group(2)}"


def repo_url(repo: str) -> str:
    return f"{get_settings().github_url}/{repo}"


def person(user: dict[str, Any] | None) -> dict[str, Any] | None:
    if user is None:
        return None
    return {
        "id": user["tg_id"],
        "name": user["name"],
        "username": user["username"],
        "photo": user["photo"],
        "banned": user["banned"],
        "admin": user["tg_id"] in get_settings().admin_ids,
        "banned_at": user["banned_at"],
        "ban_reason": user["ban_reason"],
    }


def request_view(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return {
        "id": row["id"],
        "repo": row["repo"],
        "url": repo_url(row["repo"]),
        "status": row["status"],
        "created_at": row["created_at"],
        "decided_at": row["decided_at"],
        "ended_at": row["ended_at"],
    }


class GitHub:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.cache: dict[str, tuple[float, dict[str, Any]]] = {}

    async def repo(self, name: str) -> dict[str, Any] | None:
        key = name.lower()
        hit = self.cache.get(key)
        if hit and time.monotonic() - hit[0] < self.settings.github_cache_ttl:
            return hit[1]
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(self.settings.github_timeout),
                follow_redirects=True,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": self.settings.github_user_agent,
                    "Authorization": f"Bearer {self.settings.github_token.get_secret_value()}",
                },
            ) as http:
                response = await http.get(f"{self.settings.github_api_url}/repos/{name}")
            data = response.json() if response.status_code == 200 else {}
        except (httpx.HTTPError, ValueError):
            return None
        if response.status_code == 404:
            found: dict[str, Any] = {"exists": False}
        elif response.status_code == 200 and isinstance(data, dict):
            found = {"exists": True, "full_name": normalize_repo(str(data.get("full_name") or ""))}
        else:
            return None
        if len(self.cache) > self.settings.github_cache_size:
            self.cache.clear()
        self.cache[key] = (time.monotonic(), found)
        return found


class Bindings:
    def __init__(self, db: Database, users: Users, settings: Settings) -> None:
        self.db = db
        self.users = users
        self.settings = settings

    async def canonical(self, repo: str) -> str | None:
        return await self.db.fetchval(
            "select name from repos where lower(name) = lower(%s) union all "
            "select repo from modules where lower(repo) = lower(%s) limit 1",
            repo,
            repo,
        )

    async def binding(self, uid: bytes) -> dict[str, Any] | None:
        return await self.db.fetchrow("select * from repo_binds where uid = %s and status = 'approved'", uid)

    async def dashboard(self, uid: bytes, repo: str | None) -> dict[str, Any] | None:
        if not repo:
            return await self.binding(uid)
        return await self.db.fetchrow(
            "select repo from repo_binds where uid = %s and lower(repo) = lower(%s) "
            "and status in ('approved', 'shared')",
            uid,
            repo,
        )

    async def remove_member(self, uid: bytes, member_id: int) -> bool:
        return bool(
            await self.db.execute(
                "update repo_binds m set status = 'unlinked', ended_at = now() "
                "where m.id = %s and m.status = 'shared' and (m.uid = %s or exists ("
                "select 1 from repo_binds b where b.id = m.owner_bind_id and b.status = 'approved' and b.uid = %s))",
                member_id,
                uid,
                uid,
            )
        )

    async def mine(self, uid: bytes) -> dict[str, Any]:
        rows = await self.db.fetch(
            "(select * from repo_binds where uid = %s and status in ('approved', 'pending')) union all "
            "(select * from repo_binds where uid = %s and status not in ('approved', 'pending') "
            "order by coalesce(decided_at, created_at) desc limit 1)",
            uid,
            uid,
        )
        by_status = {"approved": None, "pending": None, "latest": None}
        for row in rows:
            by_status[row["status"] if row["status"] in ("approved", "pending") else "latest"] = row
        team = await self.db.fetch(
            "select m.id, b.repo, b.uid = %s as owned, u.name, u.username, u.photo, u.uid "
            "from repo_binds m join repo_binds b on b.id = m.owner_bind_id "
            "join users u on u.uid = case when b.uid = %s then m.uid else b.uid end "
            "where m.status = 'shared' and b.status = 'approved' and (m.uid = %s or b.uid = %s) order by m.id",
            uid,
            uid,
            uid,
            uid,
        )
        return {
            "team": [dict(row, uid=row["uid"].hex()) for row in team],
            "binding": await self._decided(by_status["approved"]),
            "pending": request_view(by_status["pending"]),
            "latest": await self._decided(by_status["latest"]),
        }

    async def _decided(self, row: dict[str, Any] | None) -> dict[str, Any] | None:
        view = request_view(row)
        if view and view["status"] in ("approved", "rejected"):
            view["reason"] = await self.reason(view["id"])
            view["judge"] = await self.voter(row["decided_by"]) if row["decided_by"] else None
        return view

    async def voter(self, tg_id: int) -> dict[str, Any]:
        user = await self.users.get(tg_id) or {}
        uid = self.users.keys.user(tg_id)
        bind = await self.binding(uid)
        return {
            "name": user.get("name"),
            "username": user.get("username"),
            "photo": user.get("photo"),
            "key": uid.hex(),
            "repo": bind["repo"] if bind else None,
        }

    async def reason(self, bind_id: int) -> str | None:
        return await self.db.fetchval(
            "select details->>'reason' from admin_log where action in ('bind_approved', 'bind_rejected') "
            "and details->>'bind' = %s order by id desc limit 1",
            str(bind_id),
        )

    async def request(self, uid: bytes, repo: str) -> dict[str, Any]:
        async with self.db.tx() as conn:
            await conn.execute("select uid from users where uid = %s for update", (uid,))
            cursor = await conn.execute(
                "select * from repo_binds where uid = %s and status in ('pending', 'approved', 'shared')", (uid,)
            )
            for row in await cursor.fetchall():
                if row["repo"].lower() != repo.lower():
                    continue
                if row["status"] in ("approved", "shared"):
                    raise BindError("repo_already_yours")
                return request_view(row)
            cursor = await conn.execute(
                "select statement_timestamp() as at, array_agg(created_at order by created_at desc) as recent "
                "from repo_binds where uid = %s and created_at > statement_timestamp() - interval '1 day'",
                (uid,),
            )
            history = await cursor.fetchone()
            check_bind(history["at"], history["recent"] or [], self.settings)
            await conn.execute(
                "update repo_binds set status = 'cancelled', decided_at = now() where uid = %s and status = 'pending'",
                (uid,),
            )
            cursor = await conn.execute("insert into repo_binds (uid, repo) values (%s, %s) returning *", (uid, repo))
            return request_view(await cursor.fetchone())

    async def cancel(self, uid: bytes) -> bool:
        return bool(
            await self.db.execute(
                "update repo_binds set status = 'cancelled', decided_at = now() where uid = %s and status = 'pending'",
                uid,
            )
        )

    async def decide(
        self, bind_id: int, approve: bool, admin_id: int, *, coauthor: bool = False, owner_id: int | None = None
    ) -> dict[str, Any] | None:
        async with self.db.tx() as conn:
            cursor = await conn.execute(
                "select * from repo_binds where id = %s and status = 'pending' for update", (bind_id,)
            )
            row = await cursor.fetchone()
            if not row:
                return None
            if approve:
                await conn.execute("select pg_advisory_xact_lock(hashtext(lower(%s)))", (row["repo"],))
                cursor = await conn.execute(
                    "select id, uid, repo from repo_binds where lower(repo) = lower(%s) "
                    "and status = 'approved' for update",
                    (row["repo"],),
                )
                owner = await cursor.fetchone()
                if (owner["id"] if owner else None) != owner_id or (owner and owner["uid"] == row["uid"]):
                    raise BindError("owner_changed")
                if coauthor:
                    if not owner:
                        raise BindError("owner_changed")
                    cursor = await conn.execute(
                        "update repo_binds set status = 'shared', repo = %s, "
                        "owner_bind_id = %s, decided_by = %s, decided_at = now() where id = %s returning *",
                        (owner["repo"], owner_id, admin_id, bind_id),
                    )
                    return await cursor.fetchone()
                await conn.execute(
                    "update repo_binds set status = case when uid = %s then 'replaced' else 'revoked' end, "
                    "settled = settled and uid = %s, ended_at = now() "
                    "where status = 'approved' and (uid = %s or lower(repo) = lower(%s))",
                    (row["uid"], row["uid"], row["uid"], row["repo"]),
                )
            if approve and row["repo"].lower() not in {name.lower() for name in self.settings.ignored_repos}:
                await conn.execute(
                    "insert into repos (name) values (%s) on conflict (name) do update set enabled = true "
                    "where not repos.enabled",
                    (row["repo"],),
                )
            cursor = await conn.execute(
                "update repo_binds set status = %s, decided_by = %s, decided_at = now() where id = %s returning *",
                ("approved" if approve else "rejected", admin_id, bind_id),
            )
            return await cursor.fetchone()

    async def unlink(self, repo: str, *, owner_uid: bytes | None = None) -> bool:
        return bool(
            await self.db.execute(
                "update repo_binds set status = 'unlinked', ended_at = now() "
                "where status = 'approved' and lower(repo) = lower(%s) and (%s::bytea is null or uid = %s)",
                repo,
                owner_uid,
                owner_uid,
            )
        )

    async def owners(self, repos: list[str]) -> dict[str, dict[str, Any]]:
        if not repos:
            return {}
        rows = await self.db.fetch(
            "select b.repo, b.uid, u.name, u.username, u.photo, u.banned_at is not null banned "
            "from repo_binds b join users u using (uid) "
            "where b.status = 'approved' and lower(b.repo) = any(%s)",
            list({repo.lower() for repo in repos}),
        )
        admins = {self.users.keys.user(tg) for tg in self.settings.admin_ids}
        return {
            r["repo"].lower(): {k: r[k] for k in ("name", "username", "photo", "repo", "banned")}
            | {"admin": r["uid"] in admins, "key": r["uid"].hex()}
            for r in rows
        }

    async def attach(self, modules: list[dict[str, Any]], *, include_handles: bool = False) -> list[dict[str, Any]]:
        found = await self.owners([m["repo"] for m in modules])
        owners = [found.get(m["repo"].lower()) for m in modules]
        authors = [m.get("author") if re.search(r"@|t\.me/", m.get("author") or "") else None for m in modules]
        rows = (
            await self.db.fetch(
                "select a.i, h.username, coalesce(t.kind, 'user') as kind, coalesce(p.name, t.name) as name, "
                "coalesce(p.photo, t.photo) as photo, p.repo "
                "from unnest(%s::text[]) with ordinality a(author, i) "
                "cross join lateral author_handles(a.author) with ordinality h(username, n) "
                "left join telegram_handles t on t.username = h.username "
                "left join lateral (select u.name, u.photo, b.repo from users u join repo_binds b using (uid) "
                "where coalesce(t.kind, 'user') = 'user' and b.status = 'approved' "
                "and lower(u.username) = h.username limit 1) p on true "
                "where %s or p.repo is not null or t.kind in ('user', 'channel') order by a.i, h.n",
                authors,
                include_handles,
            )
            if any(authors)
            else []
        )
        extra: dict[int, dict[str, dict[str, Any]]] = {}
        for row in rows:
            extra.setdefault(row["i"] - 1, {}).setdefault(
                row["username"],
                {k: row[k] for k in ("username", "kind", "name", "photo", "repo")},
            )
        return [
            m
            | {
                "owner": owner,
                "coauthors": [
                    c
                    for c in extra.get(i, {}).values()
                    if not owner or (c["username"] != (owner["username"] or "").lower() and c["repo"] != owner["repo"])
                ],
            }
            for i, (m, owner) in enumerate(zip(modules, owners, strict=True))
        ]

    async def review(self, bind_id: int) -> dict[str, Any] | None:
        row = await self.db.fetchrow("select * from repo_binds where id = %s", bind_id)
        if not row:
            return None
        repo = row["repo"]
        owner = await self.db.fetchrow(
            "select id, uid, decided_at from repo_binds where status = 'approved' and lower(repo) = lower(%s)", repo
        )
        binding = await self.binding(row["uid"])
        rivals = await self.db.fetch(
            "select * from repo_binds where status = 'pending' and lower(repo) = lower(%s) and uid <> %s "
            "order by created_at",
            repo,
            row["uid"],
        )
        judge = await self.users.get(row["decided_by"]) if row["decided_by"] else None
        return request_view(row) | {
            "decided_by": {
                "id": row["decided_by"],
                "name": judge["name"] if judge else None,
                "username": judge["username"] if judge else None,
                "photo": judge["photo"] if judge else None,
            }
            if row["decided_by"]
            else None,
            "user": person(await self.users.by_uid(row["uid"])),
            "binding": request_view(binding),
            "target": {
                "repo": repo,
                "url": repo_url(repo),
                "owner": person(await self.users.by_uid(owner["uid"]))
                | {"since": owner["decided_at"], "bind_id": owner["id"]}
                if owner
                else None,
                "rivals": [request_view(r) | {"user": person(await self.users.by_uid(r["uid"]))} for r in rivals],
            },
        }

    async def unnotified(self) -> list[dict[str, Any]]:
        return await self.db.fetch(
            "select id from repo_binds where status = 'pending' and not notified order by created_at limit 20"
        )

    async def notified(self, bind_id: int, messages: list[list[int]]) -> dict[str, Any]:
        return await self.db.fetchrow(
            "update repo_binds set notified = true, admin_messages = %s where id = %s returning *",
            Jsonb(messages),
            bind_id,
        )

    async def claim(self, bind_id: int | None = None) -> list[dict[str, Any]]:
        return await self.db.fetch(
            "update repo_binds set settled = true where id in (select id from repo_binds b where not settled "
            "and status <> 'pending' and (%s::bigint is null or id = %s) and (decided_by is null "
            "or decided_at < now() - interval '15 seconds' or exists (select 1 from admin_log l where l.action in "
            "('bind_approved', 'bind_rejected') and l.details->>'bind' = b.id::text)) order by created_at limit 20 "
            "for update skip locked) returning *",
            bind_id,
            bind_id,
        )
