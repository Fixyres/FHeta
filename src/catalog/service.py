import asyncio
from datetime import UTC, datetime
from typing import Any, Literal

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from src.catalog.models import module_id
from src.catalog.package import read_artifact, read_text
from src.catalog.parser import parse_module
from src.db import Database

EventKind = Literal["added", "updated", "removed"]


class InvalidModule(ValueError):
    pass


class Catalog:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def get(self, mid: str, *, include_removed: bool = False) -> dict[str, Any] | None:
        if include_removed:
            return await self.db.fetchrow("select * from modules where id = %s", mid)
        return await self.db.fetchrow("select * from modules where id = %s and not removed", mid)

    async def source(self, mid: str, revision: str | None = None) -> dict[str, Any] | None:
        if revision is None:
            return await self.db.fetchrow(
                "select r.* from revisions r join modules m on m.id = r.module_id and m.revision = r.sha256 "
                "where m.id = %s and not m.removed",
                mid,
            )
        return await self.db.fetchrow("select * from revisions where module_id = %s and sha256 = %s", mid, revision)

    async def revisions(self, mid: str, limit: int = 50) -> list[dict[str, Any]]:
        return await self.db.fetch(
            "select * from revision_history where module_id = %s order by is_current desc, created_at desc limit %s",
            mid,
            limit,
        )

    async def previous_revision(self, mid: str, revision: str) -> dict[str, Any] | None:
        return await self.db.fetchrow(
            "select p.* from revision_history h join revisions p on p.module_id = h.module_id "
            "and p.sha256 = h.previous where h.module_id = %s and h.sha256 = %s",
            mid,
            revision,
        )

    async def apply_revision(
        self,
        repo: str,
        path: str,
        content: str | bytes,
        *,
        official: bool,
        hint: str | None = None,
        at: datetime | None = None,
        announce: bool = True,
        expected: str | None = None,
    ) -> dict[str, Any]:
        artifact = read_text(content) if isinstance(content, str) else read_artifact(content)
        parsed = await asyncio.to_thread(parse_module, artifact.source, path) if artifact else None
        if artifact is None or parsed is None:
            raise InvalidModule(f"{repo}/{path} is not a userbot module")
        now = at or datetime.now(UTC)
        mid = module_id(repo, path)
        sha = artifact.sha256
        if expected is not None and sha != expected:
            raise InvalidModule(f"{repo}/{path} does not match the signed revision")
        fields = parsed.model_dump()
        async with self.db.tx() as conn:
            await conn.execute("select pg_advisory_xact_lock(hashtext(%s))", (mid,))
            cursor = await conn.execute("select revision, removed from modules where id = %s for update", (mid,))
            previous = await cursor.fetchone()
            cursor = await conn.execute(
                "insert into modules (id, repo, path, name, author, version, description, commands, placeholders, "
                "icon, banner, tags, platform, official, revision, hint, removed, created_at, updated_at) "
                "values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, false, %s, %s) "
                "on conflict (id) do update set repo = excluded.repo, path = excluded.path, name = excluded.name, "
                "author = excluded.author, version = excluded.version, description = excluded.description, "
                "commands = excluded.commands, placeholders = excluded.placeholders, icon = excluded.icon, "
                "banner = excluded.banner, "
                "banner_width = case when modules.banner is distinct from excluded.banner then null "
                "else modules.banner_width end, "
                "banner_height = case when modules.banner is distinct from excluded.banner then null "
                "else modules.banner_height end, "
                "banner_checked_at = case when modules.banner is distinct from excluded.banner then null "
                "else modules.banner_checked_at end, "
                "tags = excluded.tags, platform = excluded.platform, "
                "official = excluded.official, revision = excluded.revision, "
                "hint = coalesce(excluded.hint, modules.hint), removed = false, updated_at = excluded.updated_at "
                "returning *",
                (
                    mid,
                    repo,
                    path,
                    fields["name"],
                    fields["author"],
                    fields["version"],
                    Jsonb(fields["description"]),
                    Jsonb(fields["commands"]),
                    Jsonb(fields["placeholders"]),
                    fields["icon"],
                    fields["banner"],
                    fields["tags"],
                    fields["platform"],
                    official,
                    sha,
                    hint,
                    now,
                    now,
                ),
            )
            module = await cursor.fetchone()
            await conn.execute(
                "insert into revisions (module_id, sha256, source, package, created_at) "
                "values (%s, %s, %s, %s, %s) on conflict do nothing",
                (mid, sha, artifact.source, artifact.package, now),
            )
            if previous is None or previous["removed"]:
                kind: EventKind = "added"
            elif previous["revision"] != sha:
                kind = "updated"
            else:
                return module
            await self._emit(conn, kind, mid, sha, previous["revision"] if kind == "updated" else None, announce)
            await self.db.bump_catalog(conn)
        return module

    async def remove(self, mid: str, *, announce: bool = True) -> bool:
        async with self.db.tx() as conn:
            cursor = await conn.execute(
                "update modules set removed = true, updated_at = now() "
                "where id = %s and not removed returning revision",
                (mid,),
            )
            module = await cursor.fetchone()
            if not module:
                return False
            if announce:
                await self._emit(conn, "removed", mid, module["revision"], None)
                await conn.execute(
                    "insert into notifications (uid, kind, module_id) select b.uid, 'module_deleted', m.id "
                    "from modules m join repo_binds b on lower(b.repo) = lower(m.repo) "
                    "where m.id = %s and b.status in ('approved', 'shared')",
                    (mid,),
                )
            await self.db.bump_catalog(conn)
        return True

    @staticmethod
    async def _emit(
        conn: AsyncConnection, kind: EventKind, mid: str, revision: str, previous: str | None, announce: bool = True
    ) -> None:
        await conn.execute(
            "insert into events (kind, module_id, revision, previous, done) values (%s, %s, %s, %s, %s)",
            (kind, mid, revision, previous, not announce),
        )
