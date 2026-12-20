import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from psycopg import AsyncConnection

from src.db import Database
from src.security import Keyring, Vault

VoteValue = Literal[1, -1]


class Banned(Exception):
    def __init__(self, reason: str | None) -> None:
        super().__init__(reason or "banned")
        self.reason = reason


@dataclass(frozen=True, slots=True)
class Quota:
    per_minute: int
    per_day: int
    per_week: int


class Users:
    def __init__(self, db: Database, keys: Keyring, vault: Vault) -> None:
        self.db = db
        self.keys = keys
        self.vault = vault

    def decode(self, row: dict[str, Any] | None) -> dict[str, Any] | None:
        if row is None:
            return None
        uid = row["uid"]
        reason = row.get("ban_reason")
        return {
            "uid": uid,
            "tg_id": int(self.vault.open(row["tg_id"], f"tg:{uid.hex()}")),
            "lang": row.get("lang"),
            "name": row.get("name"),
            "username": row.get("username"),
            "photo": row.get("photo"),
            "photo_id": row.get("photo_id"),
            "profile_tried_at": row.get("profile_tried_at"),
            "connected_at": row.get("connected_at"),
            "platform": row.get("platform"),
            "prefix": row.get("userbot_prefix"),
            "inline_bot": row.get("userbot_bot"),
            "banned": row.get("banned_at") is not None,
            "banned_at": row.get("banned_at"),
            "ban_reason": self.vault.open(reason, f"ban:{uid.hex()}") if reason else None,
            "created_at": row.get("created_at"),
        }

    def seal_tg(self, tg_id: int) -> bytes:
        return self.vault.seal(int(tg_id), f"tg:{self.keys.user(tg_id).hex()}")

    async def _ensure(self, conn: AsyncConnection, tg_id: int) -> bytes:
        uid = self.keys.user(tg_id)
        await conn.execute(
            "insert into users (uid, tg_id) values (%s, %s) on conflict (uid) do nothing", (uid, self.seal_tg(tg_id))
        )
        return uid

    @staticmethod
    def _profile(tg_user: dict[str, Any]) -> tuple[str | None, str | None, str | None]:
        name = " ".join(filter(None, (tg_user.get("first_name"), tg_user.get("last_name")))) or None
        return name, tg_user.get("username"), tg_user.get("photo_url")

    @staticmethod
    def _stale(row: dict[str, Any], name: str | None, username: str | None, photo: str | None) -> bool:
        return (row.get("name"), row.get("username")) != (name, username) or (
            row.get("profile_at") is None and row.get("photo") != photo
        )

    async def sync(self, tg_user: dict[str, Any], row: dict[str, Any] | None = None) -> dict[str, Any]:
        tg_id = int(tg_user["id"])
        name, username, photo = self._profile(tg_user)
        if row is not None and not self._stale(row, name, username, photo):
            return self.decode(row)
        synced = await self.db.fetchrow(
            "insert into users (uid, tg_id, name, username, photo) values (%s, %s, %s, %s, %s) "
            "on conflict (uid) do update set name = excluded.name, username = excluded.username, "
            "photo = case when users.profile_at is null then excluded.photo else users.photo end "
            "where (users.name, users.username) is distinct from (excluded.name, excluded.username) "
            "or users.profile_at is null and users.photo is distinct from excluded.photo returning *",
            self.keys.user(tg_id),
            self.seal_tg(tg_id),
            name,
            username,
            photo,
        )
        return self.decode(synced) if synced is not None else await self.get(tg_id)

    async def seen(self, tg_id: int, name: str | None, username: str | None, fresh: int) -> None:
        await self.db.execute(
            "update users set name = coalesce(%s, name), username = %s, profile_tried_at = null where uid = %s "
            "and ((name, username) is distinct from (coalesce(%s, name), %s) "
            "or profile_tried_at < now() - make_interval(secs => %s))",
            name,
            username,
            self.keys.user(tg_id),
            name,
            username,
            fresh,
        )

    async def get(self, tg_id: int) -> dict[str, Any] | None:
        return await self.by_uid(self.keys.user(tg_id))

    async def by_uid(self, uid: bytes) -> dict[str, Any] | None:
        return self.decode(await self._row(uid))

    async def _row(self, uid: bytes) -> dict[str, Any] | None:
        return await self.db.fetchrow("select * from users where uid = %s", uid)

    async def profile_row(self, tg_id: int) -> dict[str, Any] | None:
        return await self._row(self.keys.user(tg_id))

    async def token(self, tg_id: int) -> str:
        user = await self.get(tg_id)
        if user and user["banned"]:
            raise Banned(user["ban_reason"])
        async with self.db.tx() as conn:
            uid = await self._ensure(conn, tg_id)
            cursor = await conn.execute("select token from users where uid = %s for update", (uid,))
            row = await cursor.fetchone()
            if row["token"]:
                return self.vault.open(row["token"], f"token:{uid.hex()}")
            token = "fh_" + secrets.token_urlsafe(32)
            await conn.execute(
                "update users set token = %s, token_hash = %s where uid = %s",
                (self.seal_token(uid, token), self.keys.token(token), uid),
            )
        return token

    def seal_token(self, uid: bytes, token: str) -> bytes:
        return self.vault.seal(token, f"token:{uid.hex()}")

    async def authenticate(self, token: str) -> dict[str, Any] | None:
        if not token or len(token) > 256:
            return None
        return self.decode(await self.db.fetchrow("select * from users where token_hash = %s", self.keys.token(token)))

    async def set_lang(self, tg_id: int, lang: str) -> None:
        async with self.db.tx() as conn:
            uid = await self._ensure(conn, tg_id)
            await conn.execute("update users set lang = %s where uid = %s", (lang, uid))

    async def set_userbot(self, uid: bytes, prefix: str, bot: str | None) -> None:
        await self.db.execute("update users set userbot_prefix = %s, userbot_bot = %s where uid = %s", prefix, bot, uid)

    async def ban(self, tg_id: int, reason: str | None, *, purge: bool = False) -> bool:
        uid = self.keys.user(tg_id)
        sealed = self.vault.seal(reason, f"ban:{uid.hex()}") if reason else None
        async with self.db.tx() as conn:
            await self._ensure(conn, tg_id)
            cursor = await conn.execute(
                "update users set banned_at = now(), ban_reason = %s where uid = %s and banned_at is null",
                (sealed, uid),
            )
            if purge:
                await self._purge(conn, uid)
            return bool(cursor.rowcount) or purge

    async def _purge(self, conn: AsyncConnection, uid: bytes) -> None:
        await conn.execute(
            "update modules m set likes = m.likes - v.likes, dislikes = m.dislikes - v.dislikes from ("
            "select module_id, count(*) filter (where value = 1) likes, count(*) filter (where value = -1) dislikes"
            " from votes where uid = %s group by module_id) v where m.id = v.module_id",
            (uid,),
        )
        await conn.execute(
            "insert into dirty_votes (module_id) select module_id from votes where uid = %s on conflict do nothing",
            (uid,),
        )
        await conn.execute("delete from votes where uid = %s", (uid,))
        await conn.execute("delete from userbots where uid = %s", (uid,))
        await conn.execute(
            "update comments c set likes = c.likes - v.likes, dislikes = c.dislikes - v.dislikes from ("
            "select comment_id, count(*) filter (where value = 1) likes,"
            " count(*) filter (where value = -1) dislikes"
            " from comment_votes where uid = %s group by comment_id) v where c.id = v.comment_id",
            (uid,),
        )
        await conn.execute("delete from comment_votes where uid = %s", (uid,))
        await conn.execute(
            "update collections c set likes = c.likes - v.likes, dislikes = c.dislikes - v.dislikes from ("
            "select collection_id, count(*) filter (where value = 1) likes,"
            " count(*) filter (where value = -1) dislikes"
            " from collection_votes where uid = %s group by collection_id) v where c.id = v.collection_id",
            (uid,),
        )
        await conn.execute("delete from collection_votes where uid = %s", (uid,))
        await conn.execute("update comments set deleted = true, body = '-' where uid = %s and not deleted", (uid,))
        await conn.execute(
            "delete from collection_posts where not announced and collection_id in "
            "(select id from collections where uid = %s)",
            (uid,),
        )
        await conn.execute("delete from collections where uid = %s", (uid,))
        cursor = await conn.execute(
            "update repo_binds set status = case status when 'approved' then 'unlinked' else 'cancelled' end, "
            "ended_at = now() where uid = %s and status in ('approved', 'pending') returning repo, status",
            (uid,),
        )
        repos = [r["repo"].lower() for r in await cursor.fetchall() if r["status"] == "unlinked"]
        await conn.execute("update repos set enabled = false where lower(name) = any(%s)", (repos,))
        cursor = await conn.execute(
            "update modules set removed = true, updated_at = now() where lower(repo) = any(%s) and not removed",
            (repos,),
        )
        if cursor.rowcount:
            await self.db.bump_catalog(conn)
        await conn.execute("delete from notifications where %s in (uid, actor)", (uid,))
        await conn.execute(
            "update users set name = null, username = null, photo = null, photo_id = null, profile_at = null, "
            "profile_tried_at = null, platform = null, connected_at = null, userbot_prefix = null, "
            "userbot_bot = null, token = null, token_hash = null where uid = %s",
            (uid,),
        )

    async def voters(self, target: str, *, collection: bool = False) -> dict[str, list[dict[str, Any]]]:
        rows = await self.db.fetch(
            "select v.value, u.uid, u.tg_id, u.name, u.username, u.photo from collection_votes v "
            "join users u using (uid) where v.collection_id = %s order by v.at"
            if collection else
            "select v.value, u.uid, u.tg_id, u.name, u.username, u.photo from votes v "
            "join users u using (uid) where v.module_id = %s order by v.at",
            target,
        )
        result: dict[str, list[dict[str, Any]]] = {"likes": [], "dislikes": []}
        for row in rows:
            tg_id = int(self.vault.open(row["tg_id"], f"tg:{row['uid'].hex()}"))
            result["likes" if row["value"] == 1 else "dislikes"].append(
                {"id": tg_id, "name": row["name"], "username": row["username"], "photo": row["photo"]}
            )
        return result

    async def unban(self, tg_id: int) -> bool:
        return bool(
            await self.db.execute(
                "update users set banned_at = null, ban_reason = null where uid = %s and banned_at is not null",
                self.keys.user(tg_id),
            )
        )

    async def vote(self, mid: str, tg_id: int, value: VoteValue) -> dict[str, int]:
        async with self.db.tx() as conn:
            uid = await self._ensure(conn, tg_id)
            cursor = await conn.execute(
                "select value from votes where module_id = %s and uid = %s for update", (mid, uid)
            )
            previous = await cursor.fetchone()
            if previous and previous["value"] == value:
                return await self._counts(conn, mid)
            await conn.execute(
                "insert into votes (module_id, uid, value) values (%s, %s, %s) "
                "on conflict (module_id, uid) do update set value = excluded.value, at = now()",
                (mid, uid, value),
            )
            likes = (value == 1) - (previous is not None and previous["value"] == 1)
            dislikes = (value == -1) - (previous is not None and previous["value"] == -1)
            return await self._apply(conn, mid, likes, dislikes)

    async def unvote(self, mid: str, tg_id: int) -> dict[str, int]:
        async with self.db.tx() as conn:
            cursor = await conn.execute(
                "delete from votes where module_id = %s and uid = %s returning value", (mid, self.keys.user(tg_id))
            )
            vote = await cursor.fetchone()
            if not vote:
                return await self._counts(conn, mid)
            return await self._apply(conn, mid, -(vote["value"] == 1), -(vote["value"] == -1))

    async def my_vote(self, mid: str, tg_id: int) -> int:
        return (
            await self.db.fetchval(
                "select value from votes where module_id = %s and uid = %s", mid, self.keys.user(tg_id)
            )
            or 0
        )

    async def counts(self, mid: str) -> dict[str, int]:
        return await self.db.fetchrow("select likes, dislikes from modules where id = %s", mid) or {
            "likes": 0,
            "dislikes": 0,
        }

    async def _counts(self, conn: AsyncConnection, mid: str) -> dict[str, int]:
        cursor = await conn.execute("select likes, dislikes from modules where id = %s", (mid,))
        return await cursor.fetchone() or {"likes": 0, "dislikes": 0}

    async def _apply(self, conn: AsyncConnection, mid: str, likes: int, dislikes: int) -> dict[str, int]:
        cursor = await conn.execute(
            "update modules set likes = likes + %s, dislikes = dislikes + %s where id = %s returning likes, dislikes",
            (likes, dislikes, mid),
        )
        await conn.execute("insert into dirty_votes (module_id) values (%s) on conflict do nothing", (mid,))
        return await cursor.fetchone() or {"likes": 0, "dislikes": 0}

    async def consume_semantic(self, tg_id: int, quota: Quota) -> bool:
        now = datetime.now(UTC)
        async with self.db.tx() as conn:
            uid = await self._ensure(conn, tg_id)
            await conn.execute("insert into usage (uid) values (%s) on conflict do nothing", (uid,))
            cursor = await conn.execute("select * from usage where uid = %s for update", (uid,))
            row = await cursor.fetchone()
            update: dict[str, Any] = {}
            for name, span, limit in self._windows(quota):
                start, count = row[f"{name}_start"], row[f"{name}_count"]
                if start is None or now - start >= span:
                    update[name] = (now, 1)
                    continue
                if count >= limit:
                    return False
                update[name] = (start, count + 1)
            await conn.execute(
                "update usage set minute_start = %s, minute_count = %s, day_start = %s, day_count = %s, "
                "week_start = %s, week_count = %s where uid = %s",
                (*update["minute"], *update["day"], *update["week"], uid),
            )
        return True

    @staticmethod
    def _windows(quota: Quota) -> tuple[tuple[str, timedelta, int], ...]:
        return (
            ("minute", timedelta(minutes=1), quota.per_minute),
            ("day", timedelta(days=1), quota.per_day),
            ("week", timedelta(weeks=1), quota.per_week),
        )
