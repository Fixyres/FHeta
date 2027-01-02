import asyncio
import base64
import binascii
import hashlib
import json
import re
import time
from typing import Any

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from src.api.renderer import Renderer
from src.catalog.models import module_id
from src.catalog.package import Artifact, read_artifact, restore
from src.catalog.parser import parse_module
from src.catalog.service import Catalog, InvalidModule
from src.config import Settings
from src.db import Database
from src.hosts import (
    api_url,
    file_url,
    full_name,
    is_gitea,
    normalize_repo,
    parse_file_url,
    raw_url,
    request_options,
)
from src.security import Vault
from src.social import Social
from src.users.bindings import BindError, Bindings, person
from src.users.service import Users


class AdminError(Exception):
    def __init__(self, code: str, status: int = 409) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


def fingerprint(public_key: str) -> str:
    digest = base64.b32encode(hashlib.sha256(base64.urlsafe_b64decode(public_key + "=")).digest()).decode()
    return "-".join(digest[i : i + 4] for i in range(0, 16, 4))


def signed_bytes(payload: str) -> bytes:
    return b"FHeta-sign-v1\n" + payload.encode()


def _key(value: str) -> bytes | None:
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", value or ""):
        return None
    try:
        raw = base64.urlsafe_b64decode(value + "=")
    except (binascii.Error, ValueError):
        return None
    return raw if len(raw) == 32 else None


def valid_signature(public_key: str, payload: str, signature: str) -> bool:
    raw = _key(public_key)
    if raw is None or not re.fullmatch(r"[A-Za-z0-9_-]{86}", signature or ""):
        return False
    try:
        Ed25519PublicKey.from_public_bytes(raw).verify(
            base64.urlsafe_b64decode(signature + "=="), signed_bytes(payload)
        )
    except (InvalidSignature, ValueError, binascii.Error):
        return False
    return True


class Admin:
    def __init__(
        self,
        db: Database,
        settings: Settings,
        catalog: Catalog,
        users: Users,
        vault: Vault,
        bindings: Bindings,
        social: Social,
        renderer: Renderer,
    ) -> None:
        self.renderer = renderer
        self.db = db
        self.settings = settings
        self.catalog = catalog
        self.users = users
        self.vault = vault
        self.bindings = bindings
        self.social = social

    def is_admin(self, tg_id: int) -> bool:
        return tg_id in self.settings.admin_ids

    def needed(self) -> int:
        return self.settings.sign_threshold

    def blocking(self) -> int:
        return max(1, len(self.settings.admin_ids) - self.needed() + 1)

    async def who(self, tg_id: int | None) -> dict[str, Any] | None:
        if tg_id is None:
            return None
        user = await self.users.get(tg_id)
        return {
            "id": tg_id,
            "name": user["name"] if user else None,
            "username": user["username"] if user else None,
            "photo": user["photo"] if user else None,
        }

    async def log(
        self,
        actor: int | None,
        action: str,
        target: str | None = None,
        details: dict[str, Any] | None = None,
        conn: AsyncConnection | None = None,
    ) -> None:
        query = "insert into admin_log (actor, action, target, details) values (%s, %s, %s, %s)"
        values = (actor, action, target, Jsonb(details or {}))
        if conn is not None:
            await conn.execute(query, values)
        else:
            await self.db.execute(query, *values)

    async def feed(self, before: int | None, limit: int, actor: int | None, action: str | None) -> list[dict[str, Any]]:
        rows = await self.db.fetch(
            "select * from admin_log where (%s::bigint is null or id < %s) and (%s::bigint is null or actor = %s) "
            "and (%s::text is null or action = %s) order by id desc limit %s",
            before,
            before,
            actor,
            actor,
            action,
            action,
            limit,
        )
        subjects = [
            subject
            for row in rows
            for key in ("user", "owner")
            if isinstance(subject := row["details"].get(key), dict) and isinstance(subject.get("id"), int)
        ]
        ids = {row["actor"] for row in rows if row["actor"]} | {subject["id"] for subject in subjects}
        by_uid = {self.users.keys.user(tg): tg for tg in ids}
        people = {tg: {"id": tg, "name": None, "username": None, "photo": None} for tg in ids}
        if by_uid:
            profiles = await self.db.fetch(
                "select uid, name, username, photo from users where uid = any(%s)", list(by_uid)
            )
            for profile in profiles:
                people[by_uid[profile.pop("uid")]].update(profile)
        for subject in subjects:
            subject["photo"] = people[subject["id"]]["photo"]
        return [
            {
                "id": row["id"],
                "at": row["at"],
                "action": row["action"],
                "target": row["target"],
                "details": row["details"],
                "actor": people.get(row["actor"]) if row["actor"] else None,
            }
            for row in rows
        ]

    async def keys(self) -> dict[int, dict[str, Any]]:
        rows = await self.db.fetch("select * from admin_keys where revoked_at is null")
        return {row["admin_id"]: row for row in rows if row["admin_id"] in self.settings.admin_ids}

    async def team(self) -> list[dict[str, Any]]:
        keys = await self.keys()
        return [
            (await self.who(tg))
            | {
                "key": keys[tg]["public_key"] if tg in keys else None,
                "fingerprint": fingerprint(keys[tg]["public_key"]) if tg in keys else None,
                "key_at": keys[tg]["created_at"] if tg in keys else None,
            }
            for tg in self.settings.admin_ids
        ]

    async def summary(self) -> dict[str, Any]:
        row = await self.db.fetchrow(
            "select (select count(*) from modules where not removed) modules, "
            "(select count(*) from users where banned_at is not null) banned, "
            "(select count(*) from repos where enabled) repos, "
            "(select count(*) from votes) votes, "
            "(select count(*) from comments where not deleted) comments, "
            "(select count(*) from collections) collections"
        )
        return row | {"team": await self.team()}

    async def register_key(self, admin_id: int, public_key: str) -> dict[str, Any]:
        if _key(public_key) is None:
            raise AdminError("invalid_key", 422)
        async with self.db.tx() as conn:
            cursor = await conn.execute(
                "select * from admin_keys where admin_id = %s and revoked_at is null for update", (admin_id,)
            )
            current = await cursor.fetchone()
            if current:
                if current["public_key"] == public_key:
                    return current
                raise AdminError("key_exists")
            cursor = await conn.execute(
                "insert into admin_keys (admin_id, public_key) values (%s, %s) on conflict do nothing returning *",
                (admin_id, public_key),
            )
            row = await cursor.fetchone()
            if not row:
                raise AdminError("key_taken")
            await self.log(
                admin_id, "key_registered", fingerprint(public_key), {"fingerprint": fingerprint(public_key)}, conn
            )
            return row

    async def reset_key(self, admin_id: int) -> bool:
        async with self.db.tx() as conn:
            cursor = await conn.execute(
                "update admin_keys set revoked_at = now() where admin_id = %s and revoked_at is null returning *",
                (admin_id,),
            )
            row = await cursor.fetchone()
            if not row:
                return False
            await self.log(
                admin_id,
                "key_revoked",
                fingerprint(row["public_key"]),
                {"fingerprint": fingerprint(row["public_key"])},
                conn,
            )
            return True

    def _artifact(self, item: dict[str, Any]) -> Artifact | None:
        if item["source"] is None:
            return None
        return restore(self.vault.open(item["source"], f"mod:{item['repo']}/{item['path']}:{item['sha256']}"))

    async def link(self, item: dict[str, Any]) -> str:
        if item.get("url"):
            return item["url"]
        branch = await self.db.fetchval("select branch from repos where name = %s", item["repo"])
        return file_url(item["repo"], branch or "HEAD", item["path"])

    async def owners(self, item: dict[str, Any]) -> set[int]:
        uids = {item["submitter"]} if item.get("submitter") else set()
        rows = await self.db.fetch(
            "select uid from repo_binds where status in ('approved', 'shared') and lower(repo) = lower(%s)",
            item["repo"],
        )
        uids.update(row["uid"] for row in rows)
        return {tg for tg in self.settings.admin_ids if self.users.keys.user(tg) in uids}

    async def _votes(self, ids: list[int]) -> dict[int, list[dict[str, Any]]]:
        rows = await self.db.fetch(
            "select review_id, admin_id, verdict, reason, at from signatures where review_id = any(%s) order by at",
            ids,
        )
        result: dict[int, list[dict[str, Any]]] = {}
        for row in rows:
            result.setdefault(row["review_id"], []).append(row)
        return result

    async def verdicts(self, reviews: list[dict[str, Any]]) -> list[dict[str, Any]]:
        votes = await self._votes([review["id"] for review in reviews])
        people: dict[int, dict[str, Any]] = {}
        for tg in {v["admin_id"] for items in votes.values() for v in items} | {
            review["decided_by"] for review in reviews if review["decided_by"]
        }:
            people[tg] = await self.bindings.voter(tg)
        result = []
        for review in reviews:
            items = votes.get(review["id"], [])
            result.append(
                {key: value for key, value in review.items() if key != "decided_by"}
                | {
                    "signed": review["kind"] != "remove",
                    "needed": self.needed(),
                    "blocking": self.blocking(),
                    "accepts": sum(1 for v in items if v["verdict"] == "accept"),
                    "rejects": sum(1 for v in items if v["verdict"] == "reject"),
                    "decided_by": people.get(review["decided_by"]) if not items else None,
                    "votes": [
                        {"admin": people[v["admin_id"]], "verdict": v["verdict"], "reason": v["reason"], "at": v["at"]}
                        for v in items
                    ],
                }
            )
        return result

    async def _review(self, item: dict[str, Any], votes: list[dict[str, Any]], me: int) -> dict[str, Any]:
        mid = module_id(item["repo"], item["path"])
        current = await self.catalog.get(mid, include_removed=True)
        voters = {tg: await self.who(tg) for tg in {v["admin_id"] for v in votes} | {item["decided_by"]} if tg}
        return {
            "id": item["id"],
            "kind": item["kind"],
            "status": item["status"],
            "module_id": mid,
            "repo": item["repo"],
            "path": item["path"],
            "name": item["name"] or (current or {}).get("name") or item["path"].rsplit("/", 1)[-1],
            "author": item["author"] or (current or {}).get("author"),
            "sha256": item["sha256"],
            "url": await self.link(item),
            "official": item["official"],
            "reason": item["reason"],
            "current": current["revision"] if current and not current["removed"] else None,
            "created_at": item["created_at"],
            "decided_at": item["decided_at"],
            "decided_by": voters.get(item["decided_by"]),
            "signed": item["kind"] != "remove",
            "needed": self.needed(),
            "blocking": self.blocking(),
            "accepts": sum(1 for v in votes if v["verdict"] == "accept"),
            "rejects": sum(1 for v in votes if v["verdict"] == "reject"),
            "mine": next((v["verdict"] for v in votes if v["admin_id"] == me), None),
            "own": me in await self.owners(item),
            "votes": [
                {"admin": voters.get(v["admin_id"]), "verdict": v["verdict"], "reason": v["reason"], "at": v["at"]}
                for v in votes
            ],
        }

    async def reviews(self, status: str, me: int, limit: int, offset: int) -> list[dict[str, Any]]:
        rows = await self.db.fetch(
            "select * from moderation where kind <> 'submission' and "
            "(case when %s = 'pending' then status in ('pending', 'deciding') else status in ('accepted', 'rejected') "
            "end) order by case when %s = 'pending' then created_at end, decided_at desc nulls last, id desc "
            "limit %s offset %s",
            status,
            status,
            limit,
            offset,
        )
        votes = await self._votes([row["id"] for row in rows])
        reviews = [await self._review(row, votes.get(row["id"], []), me) for row in rows]
        return await self.bindings.attach(reviews, include_handles=True)

    async def item(self, review_id: int) -> dict[str, Any]:
        item = await self.db.fetchrow("select * from moderation where id = %s", review_id)
        if not item:
            raise AdminError("review_not_found", 404)
        return item

    async def review(self, review_id: int, me: int) -> dict[str, Any]:
        item = await self.item(review_id)
        votes = await self._votes([review_id])
        review = await self._review(item, votes.get(review_id, []), me)
        return (await self.bindings.attach([review], include_handles=True))[0]

    async def candidate(self, review_id: int) -> tuple[dict[str, Any], Artifact]:
        item = await self.item(review_id)
        artifact = self._artifact(item)
        if artifact is None:
            raise AdminError("no_source", 404)
        return item, artifact

    async def _rendered(self, key: tuple[str, ...], *texts: str) -> list[Any]:
        return await asyncio.to_thread(json.loads, await self.renderer.render(key, *texts))

    async def diff(self, review_id: int, *, full: bool = False) -> dict[str, Any]:
        item = await self.item(review_id)
        mid = module_id(item["repo"], item["path"])
        name = item["path"].rsplit("/", 1)[-1]
        if item["kind"] == "remove":
            current = await self.db.fetchrow(
                "select r.* from revisions r join modules m on m.id = r.module_id and m.revision = r.sha256 "
                "where m.id = %s",
                mid,
            )
            target = None
        elif item["status"] in ("pending", "deciding"):
            current = await self.catalog.source(mid)
            artifact = self._artifact(item)
            target = {"sha256": item["sha256"], "source": artifact.source} if artifact else None
        else:
            target = await self.catalog.source(mid, item["sha256"]) if item["status"] == "accepted" else None
            current = await self.catalog.previous_revision(mid, item["sha256"]) if target else None
        if item["kind"] != "remove" and target is None:
            return {"available": False, "name": name}
        if current and target:
            return {
                "available": True,
                "name": name,
                "from_revision": current["sha256"],
                "to_revision": target["sha256"],
                "hunks": await self._rendered(
                    ("diff", current["sha256"], target["sha256"]), current["source"], target["source"]
                ),
                "text": (
                    await self.renderer.render(
                        ("raw", current["sha256"], target["sha256"], name),
                        current["source"],
                        target["source"],
                        f"a/{name}@{current['sha256'][:10]}",
                        f"b/{name}@{target['sha256'][:10]}",
                    )
                ).decode()
                if full
                else None,
            }
        shown = target or current
        return {
            "available": True,
            "name": name,
            "revision": shown["sha256"],
            "lines": await self._rendered(("highlight", shown["sha256"]), shown["source"]),
            "text": shown["source"] if full else None,
        }

    async def request_sign(self, review_id: int, admin_id: int) -> None:
        item = await self.item(review_id)
        if item["kind"] == "remove" or item["status"] != "pending":
            raise AdminError("not_signable")
        if admin_id in await self.owners(item):
            raise AdminError("own_module", 403)
        if admin_id not in await self.keys():
            raise AdminError("no_key")
        await self.db.execute(
            "insert into sign_requests (review_id, admin_id) values (%s, %s) on conflict (review_id, admin_id) "
            "do update set requested_at = now(), delivered_at = null",
            review_id,
            admin_id,
        )

    async def sign_inbox(self, admin_id: int) -> list[dict[str, Any]]:
        rows = await self.db.fetch(
            "update sign_requests r set delivered_at = now() from moderation m where r.admin_id = %s "
            "and r.delivered_at is null and r.requested_at > now() - interval '15 minutes' and m.id = r.review_id "
            "and m.status = 'pending' and m.kind <> 'remove' returning m.*",
            admin_id,
        )
        votes = await self._votes([row["id"] for row in rows])
        return [await self._card(row, votes.get(row["id"], []), admin_id) for row in rows]

    async def _card(self, item: dict[str, Any], votes: list[dict[str, Any]], me: int) -> dict[str, Any]:
        review = await self._review(item, votes, me)
        artifact = self._artifact(item)
        parsed = await asyncio.to_thread(parse_module, artifact.source, item["path"]) if artifact else None
        current = await self.catalog.get(review["module_id"], include_removed=True)
        bind = await self.db.fetchrow(
            "select uid from repo_binds where status = 'approved' and lower(repo) = lower(%s)", item["repo"]
        )
        return review | {
            "version": parsed.version if parsed else None,
            "previous": current["version"] if current and not current["removed"] else None,
            "platform": parsed.platform if parsed else (current or {}).get("platform"),
            "description": parsed.description if parsed else {},
            "banner": (parsed.banner if parsed else None) or (current or {}).get("banner"),
            "developer": person(await self.users.by_uid(bind["uid"])) if bind else None,
        }

    def _payload(self, item: dict[str, Any], payload: str) -> dict[str, Any]:
        try:
            data = json.loads(payload)
        except ValueError:
            raise AdminError("invalid_payload", 422) from None
        if (
            not isinstance(data, dict)
            or set(data) != {"v", "review", "module", "sha256", "verdict", "at"}
            or data["v"] != 1
            or data["review"] != item["id"]
            or data["module"] != module_id(item["repo"], item["path"])
            or data["sha256"] != item["sha256"]
            or data["verdict"] not in ("accept", "reject")
            or not isinstance(data["at"], int)
            or abs(time.time() - data["at"]) > 900
        ):
            raise AdminError("invalid_payload", 422)
        return data

    async def sign(self, review_id: int, admin_id: int, payload: str, signature: str, reason: str | None) -> dict:
        keys = await self.keys()
        key = keys.get(admin_id)
        if not key:
            raise AdminError("no_key")
        item = await self.item(review_id)
        if item["kind"] == "remove" or item["source"] is None:
            raise AdminError("not_signable")
        if admin_id in await self.owners(item):
            raise AdminError("own_module", 403)
        data = self._payload(item, payload)
        if not valid_signature(key["public_key"], payload, signature):
            raise AdminError("bad_signature", 422)
        reason = (reason or "").strip()[:500] or None
        if data["verdict"] == "reject" and not reason:
            raise AdminError("reason_required", 422)
        async with self.db.tx() as conn:
            cursor = await conn.execute("select status from moderation where id = %s for update", (review_id,))
            if (await cursor.fetchone())["status"] != "pending":
                raise AdminError("already_decided")
            cursor = await conn.execute(
                "insert into signatures (review_id, admin_id, key_id, module_id, sha256, verdict, reason, payload, "
                "signature) values (%s, %s, %s, %s, %s, %s, %s, %s, %s) on conflict (review_id, admin_id) do nothing "
                "returning id",
                (
                    review_id,
                    admin_id,
                    key["id"],
                    data["module"],
                    data["sha256"],
                    data["verdict"],
                    reason,
                    payload,
                    signature,
                ),
            )
            if not await cursor.fetchone():
                raise AdminError("already_signed")
            await self.log(
                admin_id,
                "review_signed" if data["verdict"] == "accept" else "review_voted_reject",
                item["name"] or item["path"],
                {"review": review_id, "module": data["module"], "repo": item["repo"], "reason": reason},
                conn,
            )
        await self.settle(review_id)
        return await self.review(review_id, admin_id)

    async def settle(self, review_id: int) -> None:
        keys = await self.keys()
        rows = await self.db.fetch("select admin_id, key_id, verdict from signatures where review_id = %s", review_id)
        item = await self.item(review_id)
        own = await self.owners(item)
        live = [
            r
            for r in rows
            if r["admin_id"] in keys and keys[r["admin_id"]]["id"] == r["key_id"] and r["admin_id"] not in own
        ]
        accepts = sum(1 for r in live if r["verdict"] == "accept")
        rejects = sum(1 for r in live if r["verdict"] == "reject")
        if accepts < self.needed() and rejects < self.blocking():
            return
        item = await self.db.fetchrow(
            "update moderation set status = 'deciding' where id = %s and status = 'pending' returning *", review_id
        )
        if not item:
            return
        status = "rejected"
        artifact = self._artifact(item)
        if accepts >= self.needed() and artifact:
            try:
                await self.catalog.apply_revision(
                    item["repo"], item["path"], artifact.content, official=item["official"], expected=item["sha256"]
                )
                status = "accepted"
            except InvalidModule:
                status = "rejected"
        reasons = await self.db.fetch(
            "select reason from signatures where review_id = %s and verdict = 'reject' and reason is not null "
            "order by at",
            review_id,
        )
        await self._close(item, status, None, "; ".join(r["reason"] for r in reasons) or None)

    async def _close(self, item: dict[str, Any], status: str, admin_id: int | None, reason: str | None) -> None:
        await self.db.execute(
            "update moderation set status = %s, decided_by = %s, decided_at = now(), reason = %s, source = null "
            "where id = %s",
            status,
            admin_id,
            reason,
            item["id"],
        )
        if status == "rejected":
            await self.db.execute("insert into rejected (sha256) values (%s) on conflict do nothing", item["sha256"])
        if item["kind"] != "remove":
            await self.db.execute(
                "insert into notifications (uid, kind, review_id) select uid, %s, %s from repo_binds "
                "where lower(repo) = lower(%s) and status in ('approved', 'shared')",
                f"module_{status}",
                item["id"],
                item["repo"],
            )
        await self.log(
            admin_id,
            f"{'remove' if item['kind'] == 'remove' else 'review'}_{status}",
            item["name"] or item["path"],
            {
                "review": item["id"],
                "module": module_id(item["repo"], item["path"]),
                "repo": item["repo"],
                "kind": item["kind"],
                "reason": reason,
            },
        )

    async def decide_remove(self, review_id: int, admin_id: int, accept: bool, reason: str | None) -> dict:
        if admin_id in await self.owners(await self.item(review_id)):
            raise AdminError("own_module", 403)
        item = await self.db.fetchrow(
            "update moderation set status = 'deciding' where id = %s and status = 'pending' and kind = 'remove' "
            "returning *",
            review_id,
        )
        if not item:
            raise AdminError("already_decided")
        status = "rejected"
        if accept:
            await self.catalog.remove(module_id(item["repo"], item["path"]))
            status = "accepted"
        await self._close(item, status, admin_id, (reason or "").strip()[:500] or None)
        return await self.review(review_id, admin_id)

    async def queue_module(self, admin_id: int, url: str) -> dict[str, Any]:
        found = parse_file_url(url)
        if not found:
            raise AdminError("invalid_link", 422)
        repo, branch, path = found
        if repo.lower() in {name.lower() for name in self.settings.ignored_repos}:
            raise AdminError("repo_ignored", 422)
        async with httpx.AsyncClient(
            timeout=self.settings.github_timeout, follow_redirects=not is_gitea(repo)
        ) as client:
            response = await client.get(raw_url(repo, branch, path))
        if response.status_code != 200 or len(response.content) > self.settings.module_max_bytes:
            raise AdminError("not_found", 404)
        artifact = read_artifact(response.content)
        parsed = await asyncio.to_thread(parse_module, artifact.source, path) if artifact else None
        if artifact is None or parsed is None:
            raise AdminError("not_a_module", 422)
        sha = artifact.sha256
        mid = module_id(repo, path)
        current = await self.catalog.get(mid)
        if current and current["revision"] == sha:
            raise AdminError("already_current")
        official = bool(await self.db.fetchval("select official from repos where name = %s", repo))
        row = await self.db.fetchrow(
            "insert into moderation (kind, repo, path, sha256, source, official, url, name, author) "
            "values (%s, %s, %s, %s, %s, %s, %s, %s, %s) on conflict do nothing returning *",
            "update" if current else "new",
            repo,
            path,
            sha,
            self.vault.seal(artifact.stored(), f"mod:{repo}/{path}:{sha}"),
            official,
            file_url(repo, branch, path),
            parsed.name,
            parsed.author,
        )
        if not row:
            raise AdminError("already_queued")
        await self.db.execute("delete from rejected where sha256 = %s", sha)
        await self.log(admin_id, "module_queued", parsed.name, {"review": row["id"], "module": mid, "repo": repo})
        return await self.review(row["id"], admin_id)

    async def delete_module(self, admin_id: int, mid: str) -> None:
        module = await self.catalog.get(mid)
        if not module or not await self.catalog.remove(mid):
            raise AdminError("module_not_found", 404)
        await self.log(admin_id, "module_deleted", module["name"], {"module": mid, "repo": module["repo"]})

    async def delete_collection(self, admin_id: int, cid: str) -> None:
        found = await self.db.fetchrow("select name, uid from collections where id = %s", cid)
        if not found or not await self.social.delete_collection(cid):
            raise AdminError("collection_not_found", 404)
        owner = person(await self.users.by_uid(found["uid"]))
        await self.log(admin_id, "collection_deleted", found["name"], {"collection": cid, "owner": self._brief(owner)})
        if found["uid"] != self.users.keys.user(admin_id):
            await self._notify(found["uid"], "collection_deleted", {"name": found["name"]})

    async def _notify(self, uid: bytes, kind: str, details: dict[str, Any]) -> None:
        await self.db.execute(
            "insert into notifications (uid, kind, details) values (%s, %s, %s)", uid, kind, Jsonb(details)
        )

    @staticmethod
    def _brief(user: dict[str, Any] | None) -> dict[str, Any] | None:
        return {k: user[k] for k in ("id", "name", "username")} if user else None

    async def comment_deleted(self, admin_id: int, comment_id: int, owner: bytes) -> None:
        row = await self.db.fetchrow(
            "select c.module_id, c.collection_id, c.body, coalesce(m.name, k.name) as place from comments c "
            "left join modules m on m.id = c.module_id left join collections k on k.id = c.collection_id "
            "where c.id = %s",
            comment_id,
        )
        await self.log(
            admin_id,
            "comment_deleted",
            str(comment_id),
            {
                "comment": comment_id,
                "module": row["module_id"] if row else None,
                "collection": row["collection_id"] if row else None,
                "body": (row["body"] if row else "")[:300],
                "owner": self._brief(person(await self.users.by_uid(owner))),
            },
        )
        if row:
            target = f"module_{row['module_id']}" if row["module_id"] else f"collection_{row['collection_id']}"
            await self._notify(
                owner, "comment_deleted", {"target": target, "name": row["place"], "body": row["body"][:300]}
            )

    async def user(self, tg_id: int) -> dict[str, Any]:
        user = await self.users.get(tg_id)
        if not user:
            return {"id": tg_id, "known": False, "banned": False}
        binding = await self.bindings.binding(user["uid"])
        counts = await self.db.fetchrow(
            "select (select count(*) from comments where uid = %s and not deleted) comments, "
            "(select count(*) from collections where uid = %s) collections, "
            "(select count(*) from votes where uid = %s) votes",
            user["uid"],
            user["uid"],
            user["uid"],
        )
        return (
            person(user)
            | counts
            | {
                "banned_by": (await self._banned_by([tg_id])).get(tg_id) if user["banned"] else None,
                "known": True,
                "key": user["uid"].hex(),
                "repo": binding["repo"] if binding else None,
                "admin": self.is_admin(tg_id),
            }
        )

    async def find_user(self, query: str) -> dict[str, Any]:
        value = query.strip().removeprefix("@")
        if value.isdigit():
            return await self.user(int(value))
        if re.fullmatch(r"[0-9a-f]{64}", value):
            row = await self.db.fetchrow("select * from users where uid = %s", bytes.fromhex(value))
        else:
            row = await self.db.fetchrow(
                "select u.* from repo_binds b join users u on u.uid = b.uid "
                "where b.status = 'approved' and lower(b.repo) = lower(%s) limit 1"
                if "/" in value
                else "select * from users where lower(username) = lower(%s) limit 1",
                value,
            )
        if not row:
            raise AdminError("user_not_found", 404)
        return await self.user(self.users.decode(row)["tg_id"])

    async def bans(self, limit: int, offset: int) -> list[dict[str, Any]]:
        rows = await self.db.fetch(
            "select * from users where banned_at is not null order by banned_at desc limit %s offset %s", limit, offset
        )
        found = [person(self.users.decode(row)) for row in rows]
        by = await self._banned_by([user["id"] for user in found])
        return [user | {"banned_by": by.get(user["id"])} for user in found]

    async def _banned_by(self, ids: list[int]) -> dict[int, dict[str, Any] | None]:
        rows = await self.db.fetch(
            "select distinct on (details->'user'->>'id') details->'user'->>'id' target, actor from admin_log "
            "where action = 'user_banned' and details->'user'->>'id' = any(%s) "
            "order by details->'user'->>'id', admin_log.id desc",
            [str(tg_id) for tg_id in ids],
        )
        actors = dict.fromkeys(ids, self.settings.admin_ids[0]) | {int(row["target"]): row["actor"] for row in rows}
        admins = {actor: await self.who(actor) for actor in set(actors.values())}
        return {tg_id: admins[actor] for tg_id, actor in actors.items()}

    async def ban(self, admin_id: int, tg_id: int, reason: str | None, purge: bool) -> dict[str, Any]:
        if tg_id == admin_id or self.is_admin(tg_id):
            raise AdminError("cannot_ban_admin")
        reason = (reason or "").strip()[:500] or None
        if not await self.users.ban(tg_id, reason, purge=purge):
            raise AdminError("already_banned")
        target = await self.user(tg_id)
        await self.log(
            admin_id,
            "user_banned",
            target.get("name") or target.get("username") or str(tg_id),
            {"user": self._brief(target) | {"id": tg_id}, "reason": reason, "purge": purge},
        )
        return target | {"banned_by": await self.who(admin_id)}

    async def unban(self, admin_id: int, tg_id: int) -> dict[str, Any]:
        if not await self.users.unban(tg_id):
            raise AdminError("not_banned")
        target = await self.user(tg_id)
        await self.log(
            admin_id,
            "user_unbanned",
            target.get("name") or target.get("username") or str(tg_id),
            {"user": self._brief(target) | {"id": tg_id}},
        )
        return target

    async def repos(self) -> list[dict[str, Any]]:
        return await self.db.fetch(
            "select r.name, r.enabled, r.official, r.branch, r.files, r.crawled_at, "
            "(select count(*) from modules m where m.repo = r.name and not m.removed) modules, "
            "exists (select 1 from repo_binds b where b.status = 'approved' and lower(b.repo) = lower(r.name)) bound "
            "from repos r order by r.enabled desc, lower(r.name)"
        )

    async def add_repo(self, admin_id: int, value: str) -> None:
        repo = normalize_repo(value)
        if not repo:
            raise AdminError("invalid_repo", 422)
        async with httpx.AsyncClient(timeout=self.settings.github_timeout) as client:
            response = await client.get(api_url(repo), **request_options(repo))
        if response.status_code != 200:
            raise AdminError("repo_not_found", 404)
        repo = full_name(repo, response.json()) or repo
        if repo.lower() in {name.lower() for name in self.settings.ignored_repos}:
            raise AdminError("repo_ignored", 422)
        added = await self.db.execute(
            "insert into repos (name) values (%s) on conflict (name) do update set enabled = true "
            "where not repos.enabled",
            repo,
        )
        if not added:
            raise AdminError("repo_exists")
        await self.log(admin_id, "repo_added", repo, {"repo": repo})

    async def disable_repo(self, admin_id: int, repo: str) -> None:
        if not await self.db.execute("update repos set enabled = false where name = %s and enabled", repo):
            raise AdminError("repo_not_found", 404)
        await self.log(admin_id, "repo_disabled", repo, {"repo": repo})

    async def unlink_repo(self, admin_id: int, repo: str) -> None:
        owner = await self.db.fetchrow(
            "select uid from repo_binds where status = 'approved' and lower(repo) = lower(%s)", repo
        )
        if not owner or not await self.bindings.unlink(repo):
            raise AdminError("not_bound", 404)
        await self.log(
            admin_id,
            "repo_unlinked",
            repo,
            {"repo": repo, "owner": self._brief(person(await self.users.by_uid(owner["uid"])))},
        )

    async def binds(self, status: str, me: int, limit: int, offset: int) -> list[dict[str, Any]]:
        if status == "pending":
            rows = await self.db.fetch(
                "select id, null as reason from repo_binds where status = 'pending' order by created_at "
                "limit %s offset %s",
                limit,
                offset,
            )
        else:
            rows = await self.db.fetch(
                "select b.id, decision.reason from repo_binds b join ("
                "select distinct on (details->>'bind') details->>'bind' as bind_id, details->>'reason' as reason "
                "from admin_log where action in ('bind_approved', 'bind_rejected') order by details->>'bind', id desc"
                ") decision on decision.bind_id = b.id::text where b.status <> 'pending' "
                "order by coalesce(b.decided_at, b.ended_at, b.created_at) desc limit %s offset %s",
                limit,
                offset,
            )
        result = []
        for row in rows:
            review = await self.bindings.review(row["id"])
            if review:
                review["own"] = bool(review["user"]) and review["user"]["id"] == me
                review["reason"] = row["reason"]
                result.append(review)
        return result

    async def decide_bind(
        self,
        admin_id: int,
        bind_id: int,
        approve: bool,
        reason: str | None,
        *,
        coauthor: bool = False,
        owner_id: int | None = None,
    ) -> dict[str, Any]:
        owner = await self.db.fetchval("select uid from repo_binds where id = %s", bind_id)
        if owner == self.users.keys.user(admin_id):
            raise AdminError("own_bind", 403)
        try:
            decided = await self.bindings.decide(bind_id, approve, admin_id, coauthor=coauthor, owner_id=owner_id)
        except BindError as exc:
            raise AdminError(exc.code, 409) from None
        if not decided:
            raise AdminError("already_decided")
        review = await self.bindings.review(bind_id)
        review["reason"] = (reason or "").strip()[:500] or None
        await self.log(
            admin_id,
            "bind_approved" if approve else "bind_rejected",
            review["repo"],
            {
                "bind": bind_id,
                "coauthor": decided["status"] == "shared",
                "repo": review["repo"],
                "user": self._brief(review["user"]),
                "reason": review["reason"],
            },
        )
        return review

    async def drop_own_module(self, uid: bytes, tg_id: int, mid: str) -> None:
        binding = await self.bindings.binding(uid)
        module = await self.catalog.get(mid)
        if not binding or not module or module["repo"].lower() != binding["repo"].lower():
            raise AdminError("module_not_found", 404)
        if not await self.catalog.remove(mid):
            raise AdminError("module_not_found", 404)
        await self.db.execute("insert into rejected (sha256) values (%s) on conflict do nothing", module["revision"])
        await self.log(
            tg_id, "own_module_deleted", module["name"], {"module": mid, "repo": module["repo"], "developer": True}
        )

    async def drop_own_repo(self, uid: bytes, tg_id: int) -> None:
        binding = await self.bindings.binding(uid)
        if not binding or not await self.bindings.unlink(binding["repo"], owner_uid=uid):
            raise AdminError("not_bound", 404)
        await self.log(tg_id, "own_repo_unlinked", binding["repo"], {"repo": binding["repo"], "developer": True})

    async def revision_signatures(self, mid: str, sha: str) -> list[dict[str, Any]]:
        rows = await self.db.fetch(
            "select k.public_key, s.payload, s.signature from signatures s "
            "join moderation m on m.id = s.review_id and m.status = 'accepted' "
            "join admin_keys k on k.id = s.key_id and k.revoked_at is null "
            "where s.module_id = %s and s.sha256 = %s and s.verdict = 'accept' "
            "union all select k.public_key, r.payload, r.signature from revision_signatures r "
            "join admin_keys k on k.id = r.key_id and k.revoked_at is null "
            "where r.module_id = %s and r.sha256 = %s",
            mid,
            sha,
            mid,
            sha,
        )
        return [{"key": r["public_key"], "payload": r["payload"], "signature": r["signature"]} for r in rows]

    async def unsigned_revisions(self, admin_id: int, limit: int) -> list[dict[str, Any]]:
        key = (await self.keys()).get(admin_id)
        if not key:
            raise AdminError("no_key")
        return await self.db.fetch(
            "select r.module_id, r.sha256 from revisions r where not exists (select 1 from revision_signatures s "
            "where s.key_id = %s and s.module_id = r.module_id and s.sha256 = r.sha256) "
            "order by r.module_id, r.sha256 limit %s",
            key["id"],
            limit,
        )

    async def sign_revisions(self, admin_id: int, items: list[dict[str, str]]) -> int:
        key = (await self.keys()).get(admin_id)
        if not key:
            raise AdminError("no_key")
        checked = []
        for item in items:
            try:
                data = json.loads(item["payload"])
            except ValueError:
                raise AdminError("invalid_payload", 422) from None
            if (
                not isinstance(data, dict)
                or set(data) != {"v", "review", "module", "sha256", "verdict", "at"}
                or data["v"] != 1
                or data["review"] != 0
                or data["verdict"] != "accept"
                or not isinstance(data["module"], str)
                or not isinstance(data["sha256"], str)
                or not isinstance(data["at"], int)
                or abs(time.time() - data["at"]) > 900
            ):
                raise AdminError("invalid_payload", 422)
            if not valid_signature(key["public_key"], item["payload"], item["signature"]):
                raise AdminError("bad_signature", 422)
            checked.append((data["module"], data["sha256"], item["payload"], item["signature"]))
        known = {
            (r["module_id"], r["sha256"])
            for r in await self.db.fetch(
                "select module_id, sha256 from revisions where (module_id, sha256) in "
                "(select * from unnest(%s::text[], %s::text[]))",
                [c[0] for c in checked],
                [c[1] for c in checked],
            )
        }
        done = 0
        async with self.db.tx() as conn:
            for module, sha, payload, signature in checked:
                if (module, sha) not in known:
                    continue
                cursor = await conn.execute(
                    "insert into revision_signatures (key_id, admin_id, module_id, sha256, payload, signature) "
                    "values (%s, %s, %s, %s, %s, %s) on conflict do nothing returning key_id",
                    (key["id"], admin_id, module, sha, payload, signature),
                )
                done += bool(await cursor.fetchone())
        return done

    async def signed_all(self, admin_id: int, count: int) -> None:
        await self.log(admin_id, "revisions_signed", str(count), {"count": count})
