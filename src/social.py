import asyncio
import base64
import hashlib
import io
import secrets
from typing import Any

from PIL import Image, ImageOps
from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from src.catalog.models import platforms
from src.config import Settings
from src.db import Database
from src.limits import consume_collection, reserve_comment
from src.security import Keyring


def avatar_url(base: str, cid: str, mime: str | None, etag: str | None) -> str | None:
    if not etag:
        return None
    return f"{base}/v1/collections/{cid}/avatar.{'png' if mime == 'image/png' else 'jpg'}?v={etag}"


def _avatar(data: bytes, settings: Settings) -> tuple[bytes, str] | None:
    try:
        with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP", "GIF")) as source:
            source.draft(None, (settings.avatar_side, settings.avatar_side))
            if source.width * source.height > settings.avatar_max_pixels:
                return None
            image = ImageOps.exif_transpose(source).convert("RGBA")
            side = min(settings.avatar_side, *image.size)
            image = ImageOps.fit(image, (side, side), Image.Resampling.LANCZOS)
    except (OSError, ValueError, Image.DecompressionBombError):
        return None
    out = io.BytesIO()
    if image.getchannel("A").getextrema()[0] < 255:
        image.save(out, "PNG", optimize=True)
        return out.getvalue(), "image/png"
    image.convert("RGB").save(out, "JPEG", quality=settings.avatar_quality, optimize=True, progressive=True)
    return out.getvalue(), "image/jpeg"


def _author(row: dict[str, Any], admins: set[bytes]) -> dict[str, Any] | None:
    if row.get("deleted"):
        return None
    return {
        "name": row["author_name"],
        "username": row["author_username"],
        "photo": row["author_photo"],
        "repo": row["author_repo"],
        "banned": row["author_banned"],
        "admin": row["uid"] in admins,
        "key": row["uid"].hex(),
    }


def _comment(row: dict[str, Any], uid: bytes | None, admins: set[bytes]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "parent_id": row["parent_id"],
        "root_id": row["root_id"],
        "body": "" if row["deleted"] else row["body"],
        "deleted": row["deleted"],
        "likes": row["likes"],
        "dislikes": row["dislikes"],
        "my_vote": {1: "like", -1: "dislike"}.get(row.get("my_vote") or 0),
        "mine": uid is not None and row["uid"] == uid,
        "author": _author(row, admins),
        "created_at": row["created_at"],
        "edited_at": row["edited_at"],
    }


class InvalidCollectionModules(ValueError):
    pass


class Social:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.public_url = settings.public_url
        keys = Keyring(settings.token_pepper.get_secret_value())
        self.admins = {keys.user(tg) for tg in settings.admin_ids}

    async def _votes(self, uid: bytes | None, ids: list[int]) -> dict[int, int]:
        if uid is None or not ids:
            return {}
        rows = await self.db.fetch(
            "select comment_id, value from comment_votes where uid = %s and comment_id = any(%s)",
            uid,
            ids,
        )
        return {r["comment_id"]: r["value"] for r in rows}

    async def comments(self, target: str, uid: bytes | None, limit: int, offset: int) -> dict[str, Any]:
        found, total = await asyncio.gather(
            self.db.fetch(
                "select * from comment_view c where target = %s and root_id is null and "
                "(not deleted or exists (select 1 from comments r where r.root_id = c.id and not r.deleted)) "
                "order by created_at desc, id desc limit %s offset %s",
                target,
                limit + 1,
                offset,
            ),
            self.db.fetchval("select count(*) from comments where target = %s and not deleted", target),
        )
        roots = found[:limit]
        branch = (
            await self.db.fetch(
                "select * from comment_view where root_id = any(%s) order by created_at, id",
                [r["id"] for r in roots],
            )
            if roots
            else []
        )
        kept: set[int] = set()
        for row in reversed(branch):
            if not row["deleted"] or row["id"] in kept:
                kept.update((row["id"], row["parent_id"]))
        replies = [r for r in branch if r["id"] in kept]
        votes = await self._votes(uid, [r["id"] for r in [*roots, *replies]])
        grouped: dict[int, list[dict[str, Any]]] = {}
        for reply in replies:
            grouped.setdefault(reply["root_id"], []).append(
                _comment(reply | {"my_vote": votes.get(reply["id"])}, uid, self.admins)
            )
        return {
            "total": total,
            "more": len(found) > limit,
            "items": [
                _comment(r | {"my_vote": votes.get(r["id"])}, uid, self.admins) | {"replies": grouped.get(r["id"], [])}
                for r in roots
            ],
        }

    async def comment(self, comment_id: int, uid: bytes | None) -> dict[str, Any] | None:
        row = await self.db.fetchrow("select * from comment_view where id = %s", comment_id)
        if not row:
            return None
        votes = await self._votes(uid, [comment_id])
        return _comment(row | {"my_vote": votes.get(comment_id)}, uid, self.admins) | {"replies": []}

    async def add_comment(
        self, uid: bytes, body: str, parent_id: int | None, *, module: str | None = None, collection: str | None = None
    ) -> int | None:
        target = module or collection
        if not target:
            return None
        async with self.db.tx() as conn:
            root_id = None
            dialogue = False
            if parent_id is not None:
                cursor = await conn.execute(
                    "select coalesce(p.root_id, p.id) as root_id, "
                    "p.uid <> %s and p.created_at > now() - make_interval(secs => %s) and original.uid = %s "
                    "and not original.deleted as dialogue "
                    "from comments p left join comments original on original.id = p.parent_id "
                    "where p.id = %s and p.target = %s and not p.deleted for share of p",
                    (uid, self.settings.comment_dialogue_window, uid, parent_id, target),
                )
                parent = await cursor.fetchone()
                if not parent:
                    return None
                root_id = parent["root_id"]
                dialogue = bool(parent["dialogue"])
            blocked = await reserve_comment(conn, self.settings, uid, body, target, dialogue=dialogue)
            if blocked is None:
                cursor = await conn.execute(
                    "with c as (insert into comments (module_id, collection_id, uid, parent_id, root_id, body) "
                    "values (%s, %s, %s, %s, %s, %s) returning id, uid, parent_id), "
                    "n as (insert into notifications (uid, kind, actor, comment_id) "
                    "select p.uid, 'comment_reply', c.uid, c.id from c join comments p on p.id = c.parent_id "
                    "where p.uid <> c.uid) "
                    "select id from c",
                    (module, collection, uid, parent_id, root_id, body),
                )
                return (await cursor.fetchone())["id"]
        raise blocked

    async def comment_owner(self, comment_id: int) -> bytes | None:
        return await self.db.fetchval("select uid from comments where id = %s and not deleted", comment_id)

    async def edit_comment(self, comment_id: int, body: str) -> None:
        async with self.db.tx() as conn:
            cursor = await conn.execute(
                "select uid, target, edit_count from comments where id = %s and not deleted and body <> %s for update",
                (comment_id, body),
            )
            row = await cursor.fetchone()
            if not row:
                return
            blocked = await reserve_comment(
                conn,
                self.settings,
                row["uid"],
                body,
                row["target"],
                free_edit=row["edit_count"] < self.settings.comment_free_edits,
            )
            if blocked is None:
                await conn.execute(
                    "update comments set body = %s, edited_at = now(), edit_count = edit_count + 1 where id = %s",
                    (body, comment_id),
                )
                return
        raise blocked

    async def delete_comment(self, comment_id: int) -> None:
        await self.db.execute("update comments set deleted = true, body = '-' where id = %s", comment_id)

    async def vote_comment(self, comment_id: int, uid: bytes, value: int) -> dict[str, int] | None:
        async with self.db.tx() as conn:
            cursor = await conn.execute(
                "select c.id from comments c left join collections k on k.id = c.collection_id "
                "where c.id = %s and not c.deleted and (c.collection_id is null or k.public) for update of c",
                (comment_id,),
            )
            if not await cursor.fetchone():
                return None
            cursor = await conn.execute(
                "select value from comment_votes where comment_id = %s and uid = %s",
                (comment_id, uid),
            )
            previous = ((await cursor.fetchone()) or {}).get("value", 0)
            if value:
                await conn.execute(
                    "insert into comment_votes (comment_id, uid, value) values (%s, %s, %s) "
                    "on conflict (comment_id, uid) do update set value = excluded.value, at = now()",
                    (comment_id, uid, value),
                )
            else:
                await conn.execute(
                    "delete from comment_votes where comment_id = %s and uid = %s",
                    (comment_id, uid),
                )
            cursor = await conn.execute(
                "update comments set likes = likes + %s, dislikes = dislikes + %s where id = %s "
                "returning likes, dislikes",
                ((value == 1) - (previous == 1), (value == -1) - (previous == -1), comment_id),
            )
            return await cursor.fetchone()

    async def collections(
        self, uid: bytes | None, *, owner: bytes | None = None, module: str | None = None
    ) -> list[dict[str, Any]]:
        if owner:
            rows = await self.db.fetch(
                "select * from collection_view where uid = %s order by updated_at desc limit 200",
                owner,
            )
        else:
            rows = await self.db.fetch(
                "select * from collection_view where public order by likes desc, updated_at desc limit 50"
            )
        ids = [r["id"] for r in rows]
        votes = {
            r["collection_id"]: r["value"]
            for r in await self.db.fetch(
                "select collection_id, value from collection_votes where uid = %s and collection_id = any(%s)",
                uid,
                ids,
            )
        }
        has = {
            r["collection_id"]
            for r in await self.db.fetch(
                "select collection_id from collection_items where module_id = %s and collection_id = any(%s)",
                module,
                ids,
            )
        }
        counts: dict[str, int] = {}
        if owner and uid == owner:
            counts = {
                r["collection_id"]: r["installs"]
                for r in await self.db.fetch(
                    "select collection_id, count(distinct uid) installs from installs "
                    "where collection_id = any(%s) and status = 'installed' "
                    "and created_at > now() - interval '30 days' group by collection_id",
                    ids,
                )
            }
        items = [self._collection(r | {"my_vote": votes.get(r["id"]), "has": r["id"] in has}, uid) for r in rows]
        if owner and uid == owner:
            for item in items:
                item["installs"] = counts.get(item["id"], 0)
        return items

    def _collection(self, row: dict[str, Any], uid: bytes | None) -> dict[str, Any]:
        return {
            "id": row["id"],
            "name": row["name"],
            "description": row["description"],
            "descriptions": row["descriptions"],
            "public": row["public"],
            "likes": row["likes"],
            "dislikes": row["dislikes"],
            "my_vote": {1: "like", -1: "dislike"}.get(row["my_vote"] or 0),
            "has": row["has"],
            "mine": uid is not None and row["uid"] == uid,
            "size": row["size"],
            "avatar": avatar_url(self.public_url, row["id"], row["avatar_mime"], row["avatar_etag"]),
            "owner": {
                "name": row["owner_name"],
                "username": row["owner_username"],
                "photo": row["owner_photo"],
                "repo": row["owner_repo"],
                "banned": row["owner_banned"],
                "admin": row["uid"] in self.admins,
                "key": row["uid"].hex(),
            },
            "updated_at": row["updated_at"],
        }

    async def find_collections(self, text: str, uid: bytes | None, userbots: tuple[str, ...]) -> list[dict[str, Any]]:
        pattern = "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        rows = await self.db.fetch(
            "select *, (select value from collection_votes l where l.collection_id = v.id and l.uid = %s) my_vote "
            "from collection_view v where public and size > 0 and (name ilike %s or description ilike %s "
            "or exists (select 1 from jsonb_each_text(descriptions) d where d.value ilike %s)) "
            "order by likes desc, updated_at desc limit 5",
            uid,
            pattern,
            pattern,
            pattern,
        )
        items: dict[str, list[dict[str, Any]]] = {r["id"]: [] for r in rows}
        for item in await self.db.fetch(
            "select i.collection_id, m.id, m.name, m.author from collection_items i "
            "join modules m on m.id = i.module_id where i.collection_id = any(%s) and not m.removed "
            "and m.platform = any(%s) order by i.position",
            list(items),
            platforms(*userbots),
        ):
            items[item.pop("collection_id")].append(item)
        return [self._collection(r | {"has": False}, uid) | {"modules": items[r["id"]]} for r in rows if items[r["id"]]]

    async def collection(self, cid: str, uid: bytes | None) -> dict[str, Any] | None:
        row = await self.db.fetchrow(
            "select *, (select value from collection_votes l where l.collection_id = v.id and l.uid = %s) my_vote "
            "from collection_view v where id = %s and (public or uid = %s)",
            uid,
            cid,
            uid,
        )
        if not row:
            return None
        modules = await self.db.fetch(
            "select m.* from collection_items i join modules m on m.id = i.module_id "
            "where i.collection_id = %s and not m.removed order by i.position",
            cid,
        )
        return self._collection(row | {"has": False}, uid) | {"modules": modules}

    async def history(self, cid: str) -> list[dict[str, Any]]:
        return await self.db.fetch(
            "select e.id, e.kind, case when m.removed then null else e.module_id end module_id, e.detail, e.at "
            "from collection_events e left join modules m on m.id = e.module_id where e.collection_id = %s "
            "order by e.at desc, e.kind = 'created', e.id desc limit 100",
            cid,
        )

    async def visible(self, cid: str, uid: bytes | None) -> bool:
        return await self.db.fetchval(
            "select exists (select 1 from collections where id = %s and (public or uid = %s))", cid, uid
        )

    async def public(self, cid: str) -> bool:
        return bool(await self.db.fetchval("select public from collections where id = %s", cid))

    async def owner(self, cid: str) -> bytes | None:
        return await self.db.fetchval("select uid from collections where id = %s", cid)

    async def create_collection(
        self,
        uid: bytes,
        name: str,
        description: str,
        descriptions: dict[str, str],
        public: bool,
        modules: list[str],
        avatar: tuple[bytes, str] | None,
    ) -> str | None:
        cid = base64.b32encode(secrets.token_bytes(10)).decode().lower()[:10]
        ordered = list(dict.fromkeys(modules))
        async with self.db.tx() as conn:
            cursor = await conn.execute(
                "select count(*) found from modules where id = any(%s) and not removed", (ordered,)
            )
            if not ordered or (await cursor.fetchone())["found"] != len(ordered):
                return None
            await consume_collection(conn, self.settings, uid)
            await conn.execute(
                "insert into collections (id, uid, name, description, descriptions, public) "
                "values (%s, %s, %s, %s, %s, %s)",
                (cid, uid, name, description, Jsonb(descriptions), public),
            )
            await conn.execute(
                "insert into collection_items (collection_id, module_id, position) "
                "select %s, item, position from unnest(%s::text[]) with ordinality u (item, position)",
                (cid, ordered),
            )
            if avatar:
                await conn.execute(
                    "insert into collection_avatars (collection_id, data, mime, etag) values (%s, %s, %s, %s)",
                    (cid, avatar[0], avatar[1], hashlib.sha256(avatar[0]).hexdigest()[:16]),
                )
            await conn.execute(
                "insert into collection_events (collection_id, kind, detail) values (%s, 'created', %s)",
                (cid, name),
            )
            if public:
                await self._announce(conn, cid)
        return cid

    @staticmethod
    async def _announce(conn: AsyncConnection, cid: str) -> None:
        await conn.execute(
            "insert into collection_posts (collection_id, pending, name, owner) "
            "select id, 'added', name, coalesce('@' || owner_username, owner_name, 'anonymous') from collection_view "
            "where id = %s and public on conflict (collection_id) do update set "
            "pending = case when collection_posts.announced then 'updated' else 'added' end, "
            "name = excluded.name, owner = excluded.owner, attempts = 0, queued_at = now()",
            (cid,),
        )

    @staticmethod
    async def _retract(conn: AsyncConnection, cid: str) -> None:
        await conn.execute("delete from collection_posts where collection_id = %s and not announced", (cid,))
        await conn.execute(
            "update collection_posts set pending = 'removed', attempts = 0, queued_at = now() where collection_id = %s",
            (cid,),
        )

    @staticmethod
    async def _items(conn: AsyncConnection, cid: str, modules: list[str]) -> bool:
        cursor = await conn.execute("select count(*) found from modules where id = any(%s) and not removed", (modules,))
        if not modules or (await cursor.fetchone())["found"] != len(modules):
            return False
        await conn.execute(
            "with removed as (delete from collection_items where collection_id = %s and not (module_id = any(%s)) "
            "returning module_id) insert into collection_events (collection_id, kind, module_id, detail) "
            "select %s, 'module_removed', m.id, m.name from removed r join modules m on m.id = r.module_id",
            (cid, modules, cid),
        )
        await conn.execute(
            "insert into collection_events (collection_id, kind, module_id, detail) "
            "select %s, 'module_added', m.id, m.name from modules m where m.id = any(%s) and not exists "
            "(select 1 from collection_items where collection_id = %s and module_id = m.id)",
            (cid, modules, cid),
        )
        await conn.execute(
            "insert into collection_items (collection_id, module_id, position) "
            "select %s, item, position from unnest(%s::text[]) with ordinality u (item, position) "
            "on conflict (collection_id, module_id) do update set position = excluded.position",
            (cid, modules),
        )
        return True

    async def update_collection(
        self,
        cid: str,
        name: str | None = None,
        description: str | None = None,
        descriptions: dict[str, str] | None = None,
        public: bool | None = None,
        *,
        modules: list[str] | None = None,
        add: str | None = None,
        remove: str | None = None,
        avatar: tuple[bytes, str] | None = None,
        remove_avatar: bool = False,
    ) -> bool:
        async with self.db.tx() as conn:
            cursor = await conn.execute(
                "select c.*, a.etag from collections c left join collection_avatars a on a.collection_id = c.id "
                "where c.id = %s for update of c",
                (cid,),
            )
            old = await cursor.fetchone()
            if not old:
                return False
            events = []
            if name is not None and name != old["name"]:
                events.append(("renamed", name))
            if (description is not None and description != old["description"]) or (
                descriptions is not None and descriptions != old["descriptions"]
            ):
                events.append(("described", None))
            if public is not None and public != old["public"]:
                events.append(("public" if public else "private", None))
            etag = hashlib.sha256(avatar[0]).hexdigest()[:16] if avatar else None
            if avatar and etag != old["etag"]:
                events.append(("avatar_set", None))
            elif remove_avatar and old["etag"]:
                events.append(("avatar_removed", None))
            changed = False
            if modules is not None or add or remove:
                cursor = await conn.execute(
                    "select i.module_id from collection_items i join modules m on i.module_id = m.id "
                    "where i.collection_id = %s and not m.removed order by i.position",
                    (cid,),
                )
                current = [row["module_id"] for row in await cursor.fetchall()]
                ordered = list(dict.fromkeys(modules if modules is not None else current))
                if add and add not in ordered:
                    ordered.append(add)
                if remove and remove in ordered:
                    ordered.remove(remove)
                changed = ordered != current
                if not ordered or len(ordered) > 200:
                    raise InvalidCollectionModules
            if not events and not changed:
                return True
            await consume_collection(conn, self.settings, old["uid"])
            if changed and not await self._items(conn, cid, ordered):
                raise InvalidCollectionModules
            if avatar and etag != old["etag"]:
                await conn.execute(
                    "insert into collection_avatars (collection_id, data, mime, etag) values (%s, %s, %s, %s) "
                    "on conflict (collection_id) do update set data = excluded.data, mime = excluded.mime, "
                    "etag = excluded.etag, updated_at = now()",
                    (cid, *avatar, etag),
                )
            elif remove_avatar and old["etag"]:
                await conn.execute("delete from collection_avatars where collection_id = %s", (cid,))
            for kind, detail in events:
                await conn.execute(
                    "insert into collection_events (collection_id, kind, detail) values (%s, %s, %s)",
                    (cid, kind, detail),
                )
            await conn.execute(
                "update collections set name = coalesce(%s, name), description = coalesce(%s, description), "
                "descriptions = coalesce(%s, descriptions), public = coalesce(%s, public), updated_at = now() "
                "where id = %s",
                (name, description, None if descriptions is None else Jsonb(descriptions), public, cid),
            )
            is_public = old["public"] if public is None else public
            if is_public:
                await self._announce(conn, cid)
            elif old["public"]:
                await self._retract(conn, cid)
            return True

    async def delete_collection(self, cid: str) -> bool:
        async with self.db.tx() as conn:
            cursor = await conn.execute("delete from collections where id = %s", (cid,))
            if cursor.rowcount:
                await self._retract(conn, cid)
                return True
            return False

    async def avatar(self, cid: str, etag: str, mime: str) -> dict[str, Any] | None:
        return await self.db.fetchrow(
            "select data, mime, etag from collection_avatars where collection_id = %s and etag = %s and mime = %s",
            cid,
            etag,
            mime,
        )

    async def encode_avatar(self, data: bytes) -> tuple[bytes, str] | None:
        return await asyncio.to_thread(_avatar, data, self.settings)

    async def vote_collection(self, cid: str, uid: bytes, value: int) -> dict[str, int]:
        async with self.db.tx() as conn:
            await conn.execute("select id from collections where id = %s for update", (cid,))
            cursor = await conn.execute(
                "select value from collection_votes where collection_id = %s and uid = %s",
                (cid, uid),
            )
            previous = ((await cursor.fetchone()) or {}).get("value", 0)
            if value:
                await conn.execute(
                    "insert into collection_votes (collection_id, uid, value) values (%s, %s, %s) "
                    "on conflict (collection_id, uid) do update set value = excluded.value, at = now()",
                    (cid, uid, value),
                )
            else:
                await conn.execute(
                    "delete from collection_votes where collection_id = %s and uid = %s",
                    (cid, uid),
                )
            cursor = await conn.execute(
                "update collections set likes = likes + %s, dislikes = dislikes + %s where id = %s "
                "returning likes, dislikes",
                ((value == 1) - (previous == 1), (value == -1) - (previous == -1), cid),
            )
            return await cursor.fetchone()

    async def view(self, mid: str) -> None:
        await self.db.execute(
            "insert into module_views (module_id, day, views) values (%s, current_date, 1) "
            "on conflict (module_id, day) do update set views = module_views.views + 1",
            mid,
            durable=False,
        )

    async def developer(self, repo: str) -> dict[str, Any]:
        modules = await self.db.fetch(
            "select m.*, "
            "(select count(distinct uid) from installs i where i.module_id = m.id and i.status = 'installed' "
            "and i.created_at > now() - interval '30 days') installs "
            "from modules m where not m.removed and lower(m.repo) = lower(%s) order by m.likes desc, m.name",
            repo,
        )
        reviews = await self.db.fetch(
            "select r.id, r.path, coalesce(r.name, m.name) as name, coalesce(r.author, m.author) as author, "
            "r.kind, r.status, r.reason, r.created_at, r.decided_at, r.decided_by from moderation r "
            "left join modules m on m.repo = r.repo and m.path = r.path "
            "where lower(r.repo) = lower(%s) and r.kind in ('new', 'update', 'remove') "
            "order by r.created_at desc limit 50",
            repo,
        )
        return {"modules": modules, "reviews": reviews}

    async def stats(self, repo: str, unit: str, count: int) -> dict[str, Any]:
        rows = await self.db.fetch(
            "with p as (select %s::text unit, ('1 ' || %s)::interval step, %s::int back, "
            "array(select id from modules where not removed and lower(repo) = lower(%s)) ids), "
            "b as (select generate_series(date_trunc(unit, now()) - back * step, date_trunc(unit, now()), step) start "
            "from p), "
            "f as (select min(start) since from b), "
            "i as (select date_trunc(unit, created_at) start, count(distinct uid) installs from installs, p, f "
            "where module_id = any(ids) and status = 'installed' and created_at >= since group by 1), "
            "v as (select date_trunc(unit, day) start, sum(views) views from module_views, p, f "
            "where module_id = any(ids) and day >= since group by 1), "
            "r as (select date_trunc(unit, at) start, count(*) filter (where value = 1) likes, "
            "count(*) filter (where value = -1) dislikes from votes, p, f "
            "where module_id = any(ids) and at >= since group by 1), "
            "c as (select date_trunc(unit, created_at) start, count(*) comments from comments, p, f "
            "where module_id = any(ids) and not deleted and created_at >= since group by 1) "
            "select b.start::date as day, coalesce(installs, 0) installs, coalesce(views, 0) views, "
            "coalesce(likes, 0) likes, coalesce(dislikes, 0) dislikes, coalesce(comments, 0) comments "
            "from b left join i using (start) left join v using (start) left join r using (start) "
            "left join c using (start) order by b.start",
            unit,
            unit,
            count - 1,
            repo,
        )
        return {"unit": unit, "current": rows}
