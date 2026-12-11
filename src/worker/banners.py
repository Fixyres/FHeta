import asyncio
import ipaddress
import logging

import httpx

from src.config import Settings
from src.db import Database

log = logging.getLogger(__name__)


def image_size(head: bytes) -> tuple[int, int] | None:
    if head.startswith(b"\x89PNG\r\n\x1a\n") and len(head) >= 24 and head[12:16] == b"IHDR":
        return int.from_bytes(head[16:20]), int.from_bytes(head[20:24])
    if head[:6] in (b"GIF87a", b"GIF89a") and len(head) >= 10:
        return int.from_bytes(head[6:8], "little"), int.from_bytes(head[8:10], "little")
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP" and len(head) >= 30:
        if head[12:16] == b"VP8 ":
            return int.from_bytes(head[26:28], "little") & 0x3FFF, int.from_bytes(head[28:30], "little") & 0x3FFF
        if head[12:16] == b"VP8L":
            bits = int.from_bytes(head[21:25], "little")
            return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1
        if head[12:16] == b"VP8X":
            return int.from_bytes(head[24:27], "little") + 1, int.from_bytes(head[27:30], "little") + 1
    if head[:2] == b"\xff\xd8":
        index = 2
        while index + 9 <= len(head) and head[index] == 0xFF:
            marker = head[index + 1]
            if marker == 0xFF:
                index += 1
            elif marker in (0x01, 0xD8) or 0xD0 <= marker <= 0xD7:
                index += 2
            elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return int.from_bytes(head[index + 7 : index + 9]), int.from_bytes(head[index + 5 : index + 7])
            else:
                index += 2 + int.from_bytes(head[index + 2 : index + 4])
    return None


class Banners:
    def __init__(self, db: Database, http: httpx.AsyncClient, settings: Settings) -> None:
        self.db = db
        self.http = http
        self.settings = settings

    @staticmethod
    async def _public(url: httpx.URL) -> bool:
        if url.scheme not in ("http", "https") or not url.host:
            return False
        try:
            infos = await asyncio.get_running_loop().getaddrinfo(url.host, url.port or url.scheme)
            return bool(infos) and all(ipaddress.ip_address(info[4][0]).is_global for info in infos)
        except (OSError, ValueError):
            return False

    async def measure(self, url: str) -> tuple[int, int] | bool | None:
        target = httpx.URL(url)
        for _ in range(self.settings.banners_redirects):
            if not await self._public(target):
                return False
            request = self.http.build_request(
                "GET",
                target,
                headers={"Accept": "image/*", "Range": f"bytes=0-{self.settings.banners_max_bytes - 1}"},
                timeout=httpx.Timeout(self.settings.banners_timeout, connect=self.settings.banners_connect_timeout),
            )
            request.headers.pop("Authorization", None)
            response = await self.http.send(request, stream=True, follow_redirects=False)
            try:
                if response.next_request is not None:
                    target = response.next_request.url
                    continue
                if response.status_code not in (200, 206):
                    return False if 400 <= response.status_code < 500 and response.status_code != 429 else None
                head = bytearray()
                async for chunk in response.aiter_bytes():
                    head.extend(chunk)
                    size = image_size(head)
                    if size:
                        return size if min(size) > 0 and max(size) <= self.settings.banners_max_side else None
                    if len(head) >= 16 and not head.startswith((b"\x89PNG", b"GIF8", b"RIFF", b"\xff\xd8")):
                        return False
                    if len(head) > self.settings.banners_max_bytes:
                        return None
                return False if len(head) < 16 else None
            finally:
                await response.aclose()
        return None

    async def _try(self, url: str) -> tuple[int, int] | bool | None:
        try:
            async with asyncio.timeout(self.settings.banners_deadline):
                return await self.measure(url)
        except (httpx.HTTPError, httpx.InvalidURL, TimeoutError) as exc:
            log.info("banner %s: %r", url, exc)
            return None

    async def run_once(self) -> None:
        rows = await self.db.fetch(
            "select id, banner from modules where not removed and banner is not null and banner_width is null "
            "and (banner_checked_at is null or banner_checked_at < now() - make_interval(secs => %s)) "
            "order by updated_at desc limit %s",
            self.settings.banners_recheck,
            self.settings.banners_batch,
        )
        if not rows:
            return
        sizes = await asyncio.gather(*(self._try(row["banner"]) for row in rows))
        async with self.db.tx() as conn:
            for row, size in zip(rows, sizes, strict=True):
                if size is False:
                    await conn.execute(
                        "update modules set banner = null, banner_checked_at = now() where id = %s and banner = %s",
                        (row["id"], row["banner"]),
                    )
                    continue
                await conn.execute(
                    "update modules set banner_width = %s, banner_height = %s, banner_checked_at = now() "
                    "where id = %s and banner = %s",
                    (size and size[0], size and size[1], row["id"], row["banner"]),
                )
            if any(size is not None for size in sizes):
                await self.db.bump_catalog(conn)
        log.info(
            "banners: %s of %s measured, %s dead",
            sum(1 for size in sizes if size),
            len(rows),
            sum(1 for size in sizes if size is False),
        )
