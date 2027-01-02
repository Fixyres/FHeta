import asyncio
import hashlib
import logging
import time
from typing import Any

import httpx

from src.config import Settings
from src.db import Database
from src.security import Keyring, Vault

log = logging.getLogger(__name__)


class Profiles:
    def __init__(self, db: Database, vault: Vault, settings: Settings) -> None:
        self.db = db
        self.vault = vault
        self.settings = settings
        self.paused = 0.0
        self.active: dict[bytes, asyncio.Task[dict[str, Any] | None]] = {}
        self.base = f"{settings.telegram_api_url}/bot{settings.bot_token.get_secret_value()}"
        self.files = f"{settings.telegram_api_url}/file/bot{settings.bot_token.get_secret_value()}"
        self.http = httpx.AsyncClient(timeout=httpx.Timeout(settings.profiles_timeout))

    async def close(self) -> None:
        tasks = list(self.active.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self.http.aclose()

    async def _call(self, method: str, **params: Any) -> dict[str, Any] | None:
        if time.monotonic() < self.paused:
            return None
        try:
            response = await self.http.post(f"{self.base}/{method}", json=params)
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            log.info("profiles %s: %s", method, type(exc).__name__)
            return None
        if data.get("error_code") == 429:
            self.paused = time.monotonic() + (data.get("parameters") or {}).get("retry_after", 30)
        return data.get("result") if data.get("ok") else None

    async def _download(self, file_id: str) -> bytes | None:
        found = await self._call("getFile", file_id=file_id)
        if not found or not found.get("file_path") or found.get("file_size", 0) > self.settings.avatar_max_bytes:
            return None
        try:
            response = await self.http.get(f"{self.files}/{found['file_path']}")
        except httpx.HTTPError as exc:
            log.info("profiles download: %s", type(exc).__name__)
            return None
        if response.status_code != 200 or len(response.content) > self.settings.avatar_max_bytes:
            return None
        return response.content

    async def refresh(self, uid: bytes, tg_id: int, photo: str | None, photo_id: str | None) -> dict[str, Any] | None:
        chat = await self._call("getChat", chat_id=tg_id)
        if chat is None:
            await self.db.execute("update users set profile_tried_at = now() where uid = %s", uid, durable=False)
            return None
        name = " ".join(filter(None, (chat.get("first_name"), chat.get("last_name")))) or None
        picture = chat.get("photo") or {}
        unique = picture.get("small_file_unique_id")
        etag = data = None
        gone = not unique and (photo_id or photo) is not None
        if gone:
            photo = None
        elif unique != photo_id:
            data = await self._download(picture["small_file_id"])
            if data is None:
                unique = photo_id
            else:
                etag = hashlib.sha256(data).hexdigest()[:16]
                photo = f"{self.settings.public_url}/v1/photos/{etag}.jpg"
        async with self.db.tx(durable=False) as conn:
            await conn.execute(
                "update users set name = coalesce(%s, name), username = %s, photo = %s, photo_id = %s, "
                "profile_at = now(), profile_tried_at = now() where uid = %s",
                (name, chat.get("username"), photo, unique, uid),
            )
            if etag:
                await conn.execute(
                    "insert into user_photos (uid, etag, data) values (%s, %s, %s) "
                    "on conflict (uid) do update set etag = excluded.etag, data = excluded.data",
                    (uid, etag, data),
                )
            if gone:
                await conn.execute("delete from user_photos where uid = %s", (uid,))
        return {"name": name, "username": chat.get("username"), "photo": photo}

    async def _quiet(self, uid: bytes, tg_id: int, photo: str | None, photo_id: str | None) -> dict[str, Any] | None:
        try:
            return await self.refresh(uid, tg_id, photo, photo_id)
        except Exception:
            log.exception("profile refresh failed")
            return None

    async def touch(self, uid: bytes, tg_id: int, photo: str | None, photo_id: str | None) -> dict[str, Any] | None:
        """Refreshes in the background, so a slow Telegram holds the caller for profiles_wait seconds at most."""
        task = self.active.get(uid)
        if task is None:
            if len(self.active) >= self.settings.profiles_parallel:
                return None
            task = asyncio.create_task(self._quiet(uid, tg_id, photo, photo_id))
            self.active[uid] = task
            task.add_done_callback(lambda _: self.active.pop(uid, None))
        done, _ = await asyncio.wait({task}, timeout=self.settings.profiles_wait)
        return task.result() if done and not task.cancelled() else None

    async def run_once(self) -> None:
        if time.monotonic() < self.paused:
            return
        rows = await self.db.fetch(
            "select uid, tg_id, photo, photo_id from users u where profile_tried_at is null "
            "or profile_tried_at < now() - make_interval(secs => %s) and ("
            "exists (select 1 from comments c where c.uid = u.uid) "
            "or exists (select 1 from collections c where c.uid = u.uid) "
            "or exists (select 1 from repo_binds b where b.uid = u.uid and b.status = 'approved') "
            "or exists (select 1 from votes v where v.uid = u.uid) or u.uid = any(%s)) "
            "order by profile_tried_at nulls first limit %s",
            self.settings.profiles_recheck,
            [Keyring(self.settings.token_pepper.get_secret_value()).user(tg) for tg in self.settings.admin_ids],
            self.settings.profiles_batch,
        )
        done = await asyncio.gather(
            *(
                self.refresh(
                    row["uid"],
                    int(self.vault.open(row["tg_id"], f"tg:{row['uid'].hex()}")),
                    row["photo"],
                    row["photo_id"],
                )
                for row in rows
            )
        )
        if rows:
            log.info("profiles: %s of %s refreshed", sum(found is not None for found in done), len(rows))
