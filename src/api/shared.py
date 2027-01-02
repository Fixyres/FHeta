import hashlib
import mmap
import os
import struct
import time

HEAD = 4096
PROBES = 8
RECORD = struct.Struct("=Qd")
MOMENT = struct.Struct("=d")


class Board:
    """Memory shared by the api processes: rate limits and heartbeats live here, so a limit is one for all of them."""

    def __init__(self, fd: int | None = None, slots: int = 1 << 18) -> None:
        self.slots = slots
        self.fd = os.memfd_create("fheta-board") if fd is None else fd
        size = HEAD + slots * RECORD.size
        if fd is None:
            os.ftruncate(self.fd, size)
        self.memory = mmap.mmap(self.fd, size)
        if fd is None:
            self.memory[:16] = os.urandom(16)
        self.salt = bytes(self.memory[:16])

    def beat(self, worker: int) -> None:
        MOMENT.pack_into(self.memory, 16 + worker * MOMENT.size, time.monotonic())

    def forget(self, worker: int) -> None:
        MOMENT.pack_into(self.memory, 16 + worker * MOMENT.size, 0.0)

    def beaten(self, worker: int) -> float:
        return MOMENT.unpack_from(self.memory, 16 + worker * MOMENT.size)[0]

    def take(self, key: str, burst: int, interval: float) -> bool:
        """GCRA: a burst at once, then one more every interval seconds. Constant time and memory for any flood."""
        now = time.monotonic()
        digest = int.from_bytes(hashlib.blake2b(key.encode(), digest_size=8, key=self.salt).digest()) or 1
        start = digest % self.slots
        place, until = None, now
        oldest = float("inf")
        for step in range(PROBES):
            offset = HEAD + (start + step) % self.slots * RECORD.size
            found, at = RECORD.unpack_from(self.memory, offset)
            if found == digest:
                place, until = offset, max(at, now)
                break
            if at < oldest:
                place, oldest = offset, at
        if until - now > (burst - 1) * interval:
            return False
        RECORD.pack_into(self.memory, place, digest, until + interval)
        return True


class Limiter:
    def __init__(self, board: Board, name: str, per_minute: int) -> None:
        self.board = board
        self.name = name
        self.burst = per_minute
        self.interval = 60 / per_minute

    def allow(self, key: str) -> bool:
        return self.board.take(f"{self.name}:{key}", self.burst, self.interval)
