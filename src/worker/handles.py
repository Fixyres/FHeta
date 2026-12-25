import asyncio
import hashlib
import html
import logging
import re
import time
import unicodedata
from typing import Any

import httpx

from src.config import Settings
from src.db import Database

log = logging.getLogger(__name__)


def _text(fragment: str) -> str:
    fragment = re.sub(r'<i class="[^"]*-icon"[^>]*>.*?</i>', " ", fragment, flags=re.DOTALL)
    text = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    kept = (c for c in text if c == "\u200d" or "\U000e0020" <= c <= "\U000e007f" or unicodedata.category(c) != "Cf")
    return " ".join("".join(kept).split())


def classify(username: str, page: str) -> dict[str, Any]:
    title = re.search(r'<div class="tgme_page_title"[^>]*>(.*?)</div>', page, re.DOTALL)
    name = title and _text(title.group(1))[:128]
    if not name:
        return {"kind": "none", "name": None, "photo": None}
    extras = [_text(m).lower() for m in re.findall(r'<div class="tgme_page_extra"[^>]*>(.*?)</div>', page, re.DOTALL)]
    photo = re.search(r'<img class="tgme_page_photo_image"[^>]*\ssrc="(https://[^"\s]{1,1000})"', page)
    if any(extra.startswith("@") for extra in extras):
        bot = username.endswith("bot") or re.search(r'class="tgme_action_button_new[^"]*"[^>]*>\s*Start Bot\s*<', page)
        kind = "bot" if bot else "user"
    elif any("subscriber" in extra for extra in extras) or 'class="tgme_page_context_link"' in page:
        kind = "channel"
    elif any("member" in extra for extra in extras):
        kind = "group"
    else:
        kind = "none"
    return {"kind": kind, "name": name, "photo": photo and html.unescape(photo.group(1))}


class Handles:
    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.paused = 0.0
        self.http = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.handles_timeout, connect=settings.handles_connect_timeout),
            headers={"User-Agent": settings.handles_user_agent, "Accept-Language": "en"},
        )

    async def close(self) -> None:
        await self.http.aclose()

    async def resolve(self, username: str) -> dict[str, Any] | None:
        try:
            response = await self.http.get(f"{self.settings.telegram_url}/{username}")
        except httpx.HTTPError as exc:
            log.info("handle %s: %r", username, exc)
            return None
        if response.status_code != 200:
            log.info("handle %s: HTTP %s", username, response.status_code)
            return None
        return classify(username, response.text)

    async def keep(self, username: str, url: str) -> str:
        try:
            response = await self.http.get(url)
        except httpx.HTTPError as exc:
            log.info("handle photo %s: %r", username, exc)
            return url
        data = response.content
        if response.status_code != 200 or not data or len(data) > self.settings.avatar_max_bytes:
            return url
        etag = hashlib.sha256(data).hexdigest()[:16]
        await self.db.execute(
            "insert into handle_photos (username, etag, data) values (%s, %s, %s) "
            "on conflict (username) do update set etag = excluded.etag, data = excluded.data",
            username,
            etag,
            data,
        )
        return f"{self.settings.public_url}/v1/photos/{etag}.jpg"

    async def run_once(self) -> None:
        if time.monotonic() < self.paused:
            return
        rows = await self.db.fetch(
            "select h.username from (select author_handles(author) username from modules where not removed "
            "union select author_handles(author) from moderation where status = 'pending') h "
            "left join telegram_handles t using (username) "
            "where t.username is null or (t.tried_at < now() - make_interval(secs => %s) "
            "and (t.kind is null or t.checked_at < now() - make_interval(secs => %s))) "
            "order by t.tried_at nulls first, h.username limit %s",
            self.settings.handles_retry,
            self.settings.handles_recheck,
            self.settings.handles_batch,
        )
        done = 0
        for row in rows:
            if done:
                await asyncio.sleep(self.settings.handles_gap)
            done += 1
            found = await self.resolve(row["username"])
            if found is None:
                await self.db.execute(
                    "insert into telegram_handles (username) values (%s) "
                    "on conflict (username) do update set tried_at = now()",
                    row["username"],
                )
                self.paused = time.monotonic() + self.settings.handles_pause
                break
            if found["photo"]:
                found["photo"] = await self.keep(row["username"], found["photo"])
            await self.db.execute(
                "insert into telegram_handles (username, kind, name, photo, checked_at) "
                "values (%s, %s, %s, %s, now()) on conflict (username) do update set kind = excluded.kind, "
                "name = excluded.name, photo = excluded.photo, checked_at = now(), tried_at = now()",
                row["username"],
                found["kind"],
                found["name"],
                found["photo"],
            )
        if done:
            log.info("handles: %s checked", done)
