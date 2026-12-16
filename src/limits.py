import hashlib
import math
import unicodedata
from datetime import datetime, timedelta
from typing import Any

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb


class RateLimited(Exception):
    def __init__(self, action: str, remaining: timedelta) -> None:
        self.action = action
        self.seconds = max(1, math.ceil(remaining.total_seconds()))
        super().__init__(action, self.seconds)


def check_bind(now: datetime, recent: list[datetime], hourly: int, daily: int) -> None:
    if not recent:
        return
    until = recent[0] + timedelta(minutes=30 * 2 ** min(len(recent) - 1, 4))
    if len(recent) >= hourly:
        until = max(until, recent[hourly - 1] + timedelta(hours=1))
    if len(recent) >= daily:
        until = max(until, recent[daily - 1] + timedelta(days=1))
    if until > now:
        raise RateLimited("bind", until - now)


COMMENT_PENALTIES = (15, 30, 60, 300, 900, 1800, 3600)
REFILL = timedelta(seconds=10)


async def _lock(conn: AsyncConnection, uid: bytes, action: str) -> dict[str, Any]:
    await conn.execute("insert into write_limits (uid, action) values (%s, %s) on conflict do nothing", (uid, action))
    cursor = await conn.execute(
        "select *, clock_timestamp() as at from write_limits where uid = %s and action = %s for update",
        (uid, action),
    )
    row = await cursor.fetchone()
    if row["available_at"] and row["available_at"] > row["at"]:
        raise RateLimited(action, row["available_at"] - row["at"])
    return row


async def consume_collection(conn: AsyncConnection, uid: bytes) -> None:
    row = await _lock(conn, uid, "collection")
    await conn.execute(
        "update write_limits set available_at = %s where uid = %s and action = 'collection'",
        (row["at"] + timedelta(minutes=30), uid),
    )


def _fingerprint(body: str) -> str:
    text = unicodedata.normalize("NFKC", body).casefold()
    visible = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return hashlib.sha256(" ".join(visible.split()).encode()).hexdigest()


def _penalty(row: dict[str, Any]) -> tuple[int, timedelta]:
    strikes = row["strikes"]
    if row["available_at"]:
        strikes = max(0, strikes - (row["at"] - row["available_at"]) // timedelta(minutes=30))
    level = min(strikes + 1, len(COMMENT_PENALTIES))
    return level, timedelta(seconds=COMMENT_PENALTIES[level - 1])


async def reserve_comment(
    conn: AsyncConnection,
    uid: bytes,
    body: str,
    target: str,
    *,
    dialogue: bool = False,
    free_edit: bool = False,
) -> RateLimited | None:
    row = await _lock(conn, uid, "comment")
    now = row["at"]
    stamp = now.timestamp()
    recent = [item for item in row["comment_history"] if item["at"] > stamp - 60]
    fingerprint = _fingerprint(body)
    duplicate = any(item["hash"] == fingerprint for item in recent)
    targets = {item["target"] for item in recent}
    spread = target not in targets and len(targets) >= 5
    regular = max(now, row["regular_full_at"] or now)
    total = max(now, row["total_full_at"] or now)
    if not free_edit:
        total += REFILL
        if not dialogue:
            regular += REFILL
    if duplicate or spread or total > now + 10 * REFILL or regular > now + 6 * REFILL:
        level, pause = _penalty(row)
        await conn.execute(
            "update write_limits set available_at = %s, strikes = %s where uid = %s and action = 'comment'",
            (now + pause, level, uid),
        )
        return RateLimited("comment", pause)
    recent.append({"at": stamp, "hash": fingerprint, "target": target})
    await conn.execute(
        "update write_limits set regular_full_at = %s, total_full_at = %s, comment_history = %s "
        "where uid = %s and action = 'comment'",
        (regular, total, Jsonb(recent), uid),
    )
    return None
