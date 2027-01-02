import asyncio
import time
from collections import OrderedDict
from dataclasses import dataclass, field

from src.admin import Admin
from src.api.renderer import Renderer
from src.api.shared import Limiter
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


class AuthCache:
    def __init__(self, users: Users, ttl: float, size: int) -> None:
        self.users = users
        self.ttl = ttl
        self.size = size
        self._entries: OrderedDict[bytes, tuple[float, dict | None]] = OrderedDict()

    async def user(self, token: str) -> dict | None:
        key = self.users.keys.token(token)
        hit = self._entries.get(key)
        now = time.monotonic()
        if hit and now - hit[0] < self.ttl:
            return hit[1]
        user = await self.users.authenticate(token)
        self._entries.pop(key, None)
        self._entries[key] = (now, user)
        while len(self._entries) > self.size:
            self._entries.popitem(last=False)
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
    limiter: Limiter
    writes: Limiter
    views: Limiter
    renders: Limiter
    renderer: Renderer
    quota: Quota
    social: Social
    hub: Hub
    bindings: Bindings
    github: GitHub
    profiles: Profiles
    admin: Admin
    tasks: list[asyncio.Task] = field(default_factory=list)
