import asyncio
import contextlib
import json
import logging
import os
import resource
import signal
import struct
import sys
import time
from collections import OrderedDict

import zstandard

from src.config import Settings

log = logging.getLogger(__name__)

SIZE = struct.Struct("=I")
MEMORY = 512 * 1024 * 1024
OFF_LOOP = 64 * 1024


class RenderBusy(Exception):
    pass


class RenderLimited(Exception):
    pass


class Renderer:
    """Highlighting and diffs run in a separate process without secrets. A stuck one is killed, the api never waits."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.cache: OrderedDict[tuple[str, ...], bytes] = OrderedDict()
        self.size = 0
        self.flights: dict[tuple[str, ...], asyncio.Task[bytes]] = {}
        self.refused: dict[tuple[str, ...], float] = {}
        self.turn = asyncio.Lock()
        self.process: asyncio.subprocess.Process | None = None

    def known(self, key: tuple[str, ...]) -> bool:
        return key in self.cache or key in self.flights

    async def render(self, key: tuple[str, ...], *texts: str) -> bytes:
        """The key names the job and the hashes of its texts, so a stored result never goes stale."""
        packed = self.cache.get(key)
        if packed is None:
            packed = await asyncio.shield(self._flight(key, texts))
        else:
            self.cache.move_to_end(key)
        if len(packed) > OFF_LOOP:
            return await asyncio.to_thread(zstandard.decompress, packed)
        return zstandard.decompress(packed)

    def _flight(self, key: tuple[str, ...], texts: tuple[str, ...]) -> asyncio.Task[bytes]:
        task = self.flights.get(key)
        if task is None:
            now = time.monotonic()
            if self.refused.get(key, 0) > now or len(self.flights) >= self.settings.render_queue:
                raise RenderBusy
            self.refused = {k: until for k, until in self.refused.items() if until > now}
            task = asyncio.create_task(self._run(key, texts))
            self.flights[key] = task
            task.add_done_callback(lambda done: (self.flights.pop(key, None), done.cancelled() or done.exception()))
        return task

    async def _run(self, key: tuple[str, ...], texts: tuple[str, ...]) -> bytes:
        job = await asyncio.to_thread(lambda: json.dumps([key[0], *texts], ensure_ascii=False).encode())
        async with self.turn:
            try:
                async with asyncio.timeout(self.settings.render_timeout):
                    packed = await self._ask(job)
            except (TimeoutError, OSError, EOFError) as exc:
                log.warning("render %s failed: %s", key, type(exc).__name__)
                self.refused[key] = time.monotonic() + self.settings.render_refusal
                await self._kill()
                raise RenderBusy from None
            except BaseException:
                await self._kill()
                raise
        self.cache[key] = packed
        self.size += len(packed)
        while self.size > self.settings.render_cache_bytes:
            self.size -= len(self.cache.popitem(last=False)[1])
        return packed

    async def _ask(self, job: bytes) -> bytes:
        if self.process is None or self.process.returncode is not None:
            self.process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-m",
                "src.api.renderer",
                str(int(self.settings.render_timeout) + 5),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                env={k: os.environ[k] for k in ("PATH", "PYTHONPATH", "LANG") if k in os.environ},
            )
        self.process.stdin.write(SIZE.pack(len(job)) + job)
        await self.process.stdin.drain()
        size = SIZE.unpack(await self.process.stdout.readexactly(SIZE.size))[0]
        return await self.process.stdout.readexactly(size)

    async def _kill(self) -> None:
        process, self.process = self.process, None
        if process is not None and process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                process.kill()
            await process.wait()

    async def close(self) -> None:
        tasks = list(self.flights.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self._kill()


def work(kind: str, *texts: str) -> bytes:
    from src.api.render import diff_view, highlighted, raw_diff

    match kind:
        case "highlight":
            result = highlighted(*texts)
        case "diff":
            result = diff_view(*texts)
        case "raw":
            return raw_diff(*texts).encode()
        case _:
            raise ValueError(kind)
    return json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode()


def main() -> None:
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    with contextlib.suppress(OSError, ValueError):
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    with contextlib.suppress(OSError):
        os.nice(10)
    with contextlib.suppress(OSError), open("/proc/self/oom_score_adj", "w") as score:
        score.write("1000")  # when memory runs out this process goes first, not the api
    limit = int(sys.argv[1])
    source, target = sys.stdin.buffer, sys.stdout.buffer
    packer = zstandard.ZstdCompressor(level=3)
    while head := source.read(SIZE.size):
        job = json.loads(source.read(SIZE.unpack(head)[0]))
        signal.alarm(limit)
        packed = packer.compress(work(*job))
        signal.alarm(0)
        target.write(SIZE.pack(len(packed)) + packed)
        target.flush()


if __name__ == "__main__":
    main()
