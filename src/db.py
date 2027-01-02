import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from functools import partial
from typing import Any

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg.types.json import set_json_dumps
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from src.config import Settings

READS = ("select", "show")


class ReadTimeout(Exception):
    pass


class Database:
    def __init__(self, pool: AsyncConnectionPool, read_timeout: float | None = None) -> None:
        self.pool = pool
        self.read_timeout = read_timeout
        # a commit waits for the standby, so writers may never take the whole pool away from readers
        self.writers = asyncio.Semaphore(max(1, pool.max_size * 3 // 5))

    @asynccontextmanager
    async def _writer(self) -> AsyncIterator[AsyncConnection]:
        try:
            await asyncio.wait_for(self.writers.acquire(), self.pool.timeout)
        except TimeoutError:
            raise PoolTimeout(f"no free writer after {self.pool.timeout:.2f} sec") from None
        try:
            async with self.pool.connection() as conn:
                yield conn
        finally:
            self.writers.release()

    @asynccontextmanager
    async def _reader(self) -> AsyncIterator[AsyncConnection]:
        async with self.pool.connection() as conn:
            try:
                async with asyncio.timeout(self.read_timeout):
                    yield conn
            except TimeoutError:
                raise ReadTimeout from None

    def _session(self, query: str, durable: bool) -> AbstractAsyncContextManager[AsyncConnection]:
        if query.lstrip().lower().startswith(READS):
            return self._reader()
        return self._writer() if durable else self.tx(durable=False)

    @asynccontextmanager
    async def tx(self, *, durable: bool = True) -> AsyncIterator[AsyncConnection]:
        """durable=False commits without waiting for the standby: only for data that is fine to lose on failover."""
        if durable:
            async with self._writer() as conn, conn.transaction():
                yield conn
            return
        async with self.pool.connection() as conn, conn.transaction():
            await conn.execute("set local synchronous_commit = local")
            yield conn

    async def fetch(self, query: str, *args: Any, durable: bool = True) -> list[dict[str, Any]]:
        async with self._session(query, durable) as conn:
            cursor = await conn.execute(query, args or None)
            return await cursor.fetchall()

    async def fetchrow(self, query: str, *args: Any, durable: bool = True) -> dict[str, Any] | None:
        async with self._session(query, durable) as conn:
            cursor = await conn.execute(query, args or None)
            return await cursor.fetchone()

    async def fetchval(self, query: str, *args: Any, durable: bool = True) -> Any:
        row = await self.fetchrow(query, *args, durable=durable)
        return next(iter(row.values())) if row else None

    async def execute(self, query: str, *args: Any, durable: bool = True) -> int:
        async with self._session(query, durable) as conn:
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


async def connect(
    settings: Settings,
    app_name: str,
    *,
    size: int | None = None,
    timeout: float = 30,
    read_timeout: float | None = None,
) -> Database:
    set_json_dumps(partial(json.dumps, ensure_ascii=False, separators=(",", ":")))
    pool = AsyncConnectionPool(
        settings.pg_dsn.get_secret_value(),
        min_size=settings.pg_pool_min,
        max_size=size or settings.pg_pool,
        timeout=timeout,
        kwargs={"row_factory": dict_row, "autocommit": True, "application_name": app_name},
        open=False,
    )
    await pool.open(wait=True, timeout=settings.pg_connect_timeout)
    return Database(pool, read_timeout)
