import asyncio
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field

from src.admin import Admin
from src.catalog.service import Catalog
from src.config import Settings
from src.db import Database
from src.installs import Hub
from src.search.engine import SearchEngine
from src.search.index import CatalogIndex
from src.search.voyage import Voyage
from src.social import Social
from src.users.bindings import Bindings, GitHub
from src.users.profiles import Profiles
from src.users.service import Quota, Users


class IpLimiter:
    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: defaultdict[str, deque[float]] = defaultdict(deque)
        self._last_sweep = time.monotonic()

    def allow(self, ip: str) -> bool:
        now = time.monotonic()
        if now - self._last_sweep > 300:
            self.hits = defaultdict(deque, {k: v for k, v in self.hits.items() if v and now - v[-1] < 60})
            self._last_sweep = now
        window = self.hits[ip]
        while window and now - window[0] >= 60:
            window.popleft()
        if len(window) >= self.per_minute:
            return False
        window.append(now)
        return True


class AuthCache:
    def __init__(self, users: Users, ttl: float, size: int) -> None:
        self.users = users
        self.ttl = ttl
        self.size = size
        self._entries: dict[bytes, tuple[float, dict | None]] = {}
        self._lock = asyncio.Lock()

    async def user(self, token: str) -> dict | None:
        key = self.users.keys.token(token)
        hit = self._entries.get(key)
        now = time.monotonic()
        if hit and now - hit[0] < self.ttl:
            return hit[1]
        user = await self.users.authenticate(token)
        async with self._lock:
            if len(self._entries) > self.size:
                self._entries.clear()
            self._entries[key] = (now, user)
        return user


@dataclass
class Services:
    settings: Settings
    db: Database
    catalog: Catalog
    users: Users
    index: CatalogIndex
    voyage: Voyage
    engine: SearchEngine
    auth: AuthCache
    limiter: IpLimiter
    writes: IpLimiter
    views: IpLimiter
    quota: Quota
    social: Social
    hub: Hub
    bindings: Bindings
    github: GitHub
    profiles: Profiles
    admin: Admin
    tasks: list[asyncio.Task] = field(default_factory=list)
