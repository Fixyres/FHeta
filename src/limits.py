import math
from datetime import datetime, timedelta
from typing import Literal

from psycopg import AsyncConnection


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


async def consume(conn: AsyncConnection, uid: bytes, action: Literal["comment", "collection"]) -> None:
    await conn.execute("insert into write_limits (uid, action) values (%s, %s) on conflict do nothing", (uid, action))
    cursor = await conn.execute(
        "select available_at, recent, strikes, clock_timestamp() as at from write_limits "
        "where uid = %s and action = %s for update",
        (uid, action),
    )
    row = await cursor.fetchone()
    now, until = row["at"], row["available_at"]
    if until and until > now:
        raise RateLimited(action, until - now)
    recent = []
    strikes = 0
    if action == "collection":
        until = now + timedelta(minutes=30)
    else:
        if until and now < until + timedelta(hours=1):
            strikes = row["strikes"]
        recent = [t for t in row["recent"] if now - t < timedelta(seconds=30)]
        recent.append(now)
        if len(recent) >= 3:
            until = now + timedelta(seconds=min(30 * 2**strikes, 1800))
            strikes = min(strikes + 1, 6)
            recent = []
    await conn.execute(
        "update write_limits set available_at = %s, recent = %s, strikes = %s where uid = %s and action = %s",
        (until, recent, strikes, uid, action),
    )
