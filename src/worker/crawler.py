import asyncio
import io
import logging
import re
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import httpx
from psycopg.errors import UniqueViolation
from psycopg.types.json import Jsonb

from src.catalog.package import Artifact, is_module_file, read_artifact
from src.catalog.parser import local_imports, parse_module
from src.config import Settings
from src.db import Database
from src.security import Vault

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class RepoFile:
    path: str
    artifact: Artifact


def _extract(blob: bytes, settings: Settings) -> list[RepoFile]:
    files: list[RepoFile] = []
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        for info in archive.infolist():
            if info.is_dir() or not is_module_file(info.filename) or info.file_size > settings.module_max_bytes:
                continue
            parts = info.filename.split("/", 1)
            if len(parts) != 2 or ".." in parts[1].split("/"):
                continue
            try:
                artifact = read_artifact(archive.read(info))
            except zipfile.BadZipFile:
                continue
            if artifact is None:
                continue
            files.append(RepoFile(parts[1], artifact))
            if len(files) >= settings.crawl_max_files:
                break
    return files


def _has_standalone(files: list[RepoFile], file: RepoFile, name: str) -> bool:
    paths = {f.path for f in files}
    if not local_imports(file.artifact.source, file.path, paths):
        return False
    return any(
        other.path != file.path
        and (parsed := parse_module(other.artifact.source, other.path)) is not None
        and parsed.name.lower() == name.lower()
        and not local_imports(other.artifact.source, other.path, paths)
        for other in files
    )


class Crawler:
    def __init__(self, db: Database, vault: Vault, settings: Settings) -> None:
        self.db = db
        self.vault = vault
        self.settings = settings
        self.http = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.crawl_timeout, connect=settings.crawl_connect_timeout),
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": settings.crawl_user_agent,
                "Authorization": f"Bearer {settings.github_token.get_secret_value()}",
            },
            follow_redirects=True,
        )

    async def close(self) -> None:
        await self.http.aclose()

    async def _branch(self, repo: str) -> tuple[str, str] | None:
        response = await self.http.get(f"{self.settings.github_api_url}/repos/{repo}")
        if response.status_code != 200:
            log.warning("%s: HTTP %s", repo, response.status_code)
            return None
        data = response.json()
        target = data.get("full_name") or repo
        if not data.get("default_branch") or not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}", target):
            return None
        return target, data["default_branch"]

    async def _download(self, repo: str, branch: str) -> bytes | None:
        url = f"{self.settings.github_codeload_url}/{repo}/zip/refs/heads/{quote(branch)}"
        async with self.http.stream("GET", url) as response:
            if response.status_code != 200:
                log.warning("%s: archive HTTP %s", repo, response.status_code)
                return None
            chunks = bytearray()
            async for chunk in response.aiter_bytes():
                chunks.extend(chunk)
                if len(chunks) > self.settings.crawl_archive_max_bytes:
                    log.warning("%s: archive too large", repo)
                    return None
        return bytes(chunks)

    async def _queue(self, item: dict[str, Any]) -> bool:
        artifact = item.get("artifact")
        sealed = (
            self.vault.seal(artifact.stored(), f"mod:{item['repo']}/{item['path']}:{item['sha256']}")
            if artifact is not None
            else None
        )
        try:
            return bool(
                await self.db.execute(
                    "insert into moderation (kind, repo, path, sha256, source, official, url, name, author) "
                    "select %s, %s, %s, %s, %s, %s, %s, %s, %s "
                    "where not exists (select 1 from rejected where sha256 = %s) "
                    "on conflict do nothing",
                    item["kind"],
                    item["repo"],
                    item["path"],
                    item["sha256"],
                    sealed,
                    item["official"],
                    item.get("url"),
                    item["name"],
                    item["author"],
                    item["sha256"],
                )
            )
        except UniqueViolation:
            return False

    async def crawl(self, repo: dict[str, Any]) -> int:
        name = repo["name"]
        if not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}", name):
            return 0
        found = await self._branch(name)
        if not found:
            return 0
        target, branch = found
        blob = await self._download(target, branch)
        if blob is None:
            return 0
        try:
            files = await asyncio.to_thread(_extract, blob, self.settings)
        except zipfile.BadZipFile:
            log.warning("%s: bad archive", name)
            return 0
        known = {
            m["path"]: m
            for m in await self.db.fetch(
                "select path, revision, removed, name, author from modules where repo = %s", name
            )
        }
        queued = 0
        ignored = {path.lower() for path in self.settings.ignored_files}
        seen: set[str] = set()
        for file in files:
            seen.add(file.path)
            if f"{name}/{file.path}".lower() in ignored:
                continue
            current = known.get(file.path)
            if current and not current.get("removed") and current["revision"] == file.artifact.sha256:
                continue
            parsed = parse_module(file.artifact.source, file.path)
            if parsed is None:
                continue
            kind = "update" if current and not current.get("removed") else "new"
            if kind == "new" and await asyncio.to_thread(_has_standalone, files, file, parsed.name):
                log.info("%s: %s skipped, a standalone file exists", name, file.path)
                continue
            queued += await self._queue(
                {
                    "kind": kind,
                    "repo": name,
                    "path": file.path,
                    "sha256": file.artifact.sha256,
                    "artifact": file.artifact,
                    "name": parsed.name,
                    "author": parsed.author,
                    "official": repo.get("official", False),
                    "url": f"{self.settings.github_url}/{name}/blob/{quote(branch)}/{quote(file.path)}",
                }
            )
        for dropped in await self.db.fetch(
            "delete from moderation where repo = %s and status = 'pending' and kind <> 'remove' "
            "and not (path = any(%s::text[])) returning path, name",
            name,
            list(seen),
        ):
            await self.db.execute(
                "insert into admin_log (action, target, details) values (%s, %s, %s)",
                "review_dropped",
                dropped["name"] or dropped["path"],
                Jsonb({"repo": name}),
            )
        for path, current in known.items():
            if path in seen or current.get("removed"):
                continue
            queued += await self._queue(
                {
                    "kind": "remove",
                    "repo": name,
                    "path": path,
                    "sha256": f"removed:{current['revision']}",
                    "name": current["name"],
                    "author": current["author"],
                    "official": repo.get("official", False),
                }
            )
        await self.db.execute(
            "update repos set crawled_at = %s, branch = %s, files = %s where name = %s",
            datetime.now(UTC),
            branch,
            len(files),
            name,
        )
        return queued

    async def run_once(self) -> None:
        ignored = [name.lower() for name in self.settings.ignored_repos]
        for repo in await self.db.fetch(
            "select * from repos where enabled and not lower(name) = any(%s) order by name", ignored
        ):
            try:
                queued = await self.crawl(repo)
            except httpx.HTTPError as exc:
                log.warning("%s: %r", repo["name"], exc)
                continue
            if queued:
                log.info("%s: %s changes queued", repo["name"], queued)
            await asyncio.sleep(self.settings.crawl_repo_pause)
