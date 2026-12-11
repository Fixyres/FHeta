import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import partial
from typing import Any

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg.types.json import set_json_dumps
from psycopg_pool import AsyncConnectionPool

from src.config import Settings


class Database:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self.pool = pool

    @asynccontextmanager
    async def tx(self) -> AsyncIterator[AsyncConnection]:
        async with self.pool.connection() as conn, conn.transaction():
            yield conn

    async def fetch(self, query: str, *args: Any) -> list[dict[str, Any]]:
        async with self.pool.connection() as conn:
            cursor = await conn.execute(query, args or None)
            return await cursor.fetchall()

    async def fetchrow(self, query: str, *args: Any) -> dict[str, Any] | None:
        async with self.pool.connection() as conn:
            cursor = await conn.execute(query, args or None)
            return await cursor.fetchone()

    async def fetchval(self, query: str, *args: Any) -> Any:
        row = await self.fetchrow(query, *args)
        return next(iter(row.values())) if row else None

    async def execute(self, query: str, *args: Any) -> int:
        async with self.pool.connection() as conn:
            cursor = await conn.execute(query, args or None)
            return cursor.rowcount

    async def catalog_version(self) -> int:
        return await self.fetchval("select value from meta where key = 'catalog'") or 0

    async def bump_catalog(self, conn: AsyncConnection | None = None) -> None:
        query = "update meta set value = value + 1 where key = 'catalog'"
        if conn is not None:
            await conn.execute(query)
        else:
            await self.execute(query)

    async def close(self) -> None:
        await self.pool.close()


async def connect(settings: Settings, app_name: str) -> Database:
    set_json_dumps(partial(json.dumps, ensure_ascii=False, separators=(",", ":")))
    pool = AsyncConnectionPool(
        settings.pg_dsn.get_secret_value(),
        min_size=settings.pg_pool_min,
        max_size=settings.pg_pool,
        kwargs={"row_factory": dict_row, "autocommit": True, "application_name": app_name},
        open=False,
    )
    await pool.open(wait=True, timeout=settings.pg_connect_timeout)
    return Database(pool)
