import asyncio
import logging
import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import numpy as np

from src.catalog.models import Platform, platforms
from src.db import Database

log = logging.getLogger(__name__)


@lru_cache(maxsize=65536)
def norm_author(text: str) -> str:
    text = text.lower().replace("ё", "е")
    text = re.sub(r"https?://|t\.me/|telegram\.me/", " ", text)
    text = re.sub(r"^\s*(by|от|автор)\s+", "", text)
    return " ".join(re.sub(r"[^a-zа-я0-9]+", " ", text).split())


@lru_cache(maxsize=65536)
def author_keys(author: str) -> frozenset[str]:
    keys: set[str] = set()
    for raw in re.split(r"\s*(?:,|&|/|\||;|\+|\band\b|\bи\b)\s*", author, flags=re.IGNORECASE):
        norm = norm_author(raw)
        if norm:
            keys.update((norm, norm.replace(" ", "")))
    return frozenset(keys)


@lru_cache(maxsize=4096)
def query_author_keys(query: str) -> frozenset[str]:
    norm = norm_author(query)
    if not norm:
        return frozenset()
    keys = {norm, norm.replace(" ", "")}
    for handle in re.findall(r"@([A-Za-z0-9_]{3,})", query):
        keys.add(norm_author(handle).replace(" ", ""))
    return frozenset(keys)


def compact(text: str) -> str:
    return re.sub(r"[^a-zа-я0-9]+", "", text.lower().replace("ё", "е"))


def description_text(module: dict[str, Any]) -> str:
    desc = " ".join(str(v) for v in (module.get("description") or {}).values() if v)
    return f"{desc} {module.get('tags') or ''}".lower().replace("ё", "е")


@dataclass(slots=True)
class Entry:
    module: dict[str, Any]
    name: str
    commands: str
    description: str
    haystack: str
    row: int | None


@dataclass(slots=True)
class Snapshot:
    version: int = -1
    entries: list[Entry] = field(default_factory=list)
    matrix: np.ndarray = field(default_factory=lambda: np.zeros((0, 0), dtype=np.float32))
    authors: dict[str, list[int]] = field(default_factory=dict)
    has_hints: bool = False

    def view(self, userbot: Platform, official_only: bool) -> list[int]:
        allowed = set(platforms(userbot))
        return [
            i
            for i, e in enumerate(self.entries)
            if e.module["platform"] in allowed and (not official_only or e.module.get("official"))
        ]


def build_snapshot(version: int, modules: list[dict[str, Any]], vectors: dict[str, np.ndarray], dim: int) -> Snapshot:
    entries: list[Entry] = []
    rows: list[np.ndarray] = []
    authors: dict[str, list[int]] = {}
    for module in sorted(modules, key=lambda m: m["id"]):
        vector = vectors.get(module["id"])
        row = None
        if vector is not None and vector.shape == (dim,):
            row = len(rows)
            rows.append(vector)
        commands = " ".join(c["name"] for c in module.get("commands") or []).lower()
        desc_raw = " ".join(str(v) for v in (module.get("description") or {}).values())
        entry = Entry(
            module=module,
            name=compact(module["name"]),
            commands=commands,
            description=description_text(module),
            haystack=f"{module['name']} {module.get('author') or ''} {desc_raw} {commands}".lower(),
            row=row,
        )
        index = len(entries)
        entries.append(entry)
        for key in author_keys(module.get("author") or ""):
            authors.setdefault(key, []).append(index)
    matrix = np.vstack(rows).astype(np.float32) if rows else np.zeros((0, dim), dtype=np.float32)
    return Snapshot(
        version=version,
        entries=entries,
        matrix=matrix,
        authors=authors,
        has_hints=any(m.get("hint") for m in modules),
    )


class CatalogIndex:
    def __init__(self, db: Database, dim: int, hidden: str) -> None:
        self.db = db
        self.dim = dim
        self.hidden = hidden
        self.snapshot = Snapshot()
        self._lock = asyncio.Lock()

    async def refresh(self) -> bool:
        version = await self.db.catalog_version()
        if version == self.snapshot.version:
            return False
        async with self._lock:
            if version == self.snapshot.version:
                return False
            modules = await self.db.fetch(
                "select * from modules where not removed and lower(repo) <> lower(%s)", self.hidden
            )
            vectors = {
                row["module_id"]: np.frombuffer(row["vector"], dtype=np.float32)
                for row in await self.db.fetch("select module_id, vector from embeddings")
            }
            self.snapshot = await asyncio.to_thread(build_snapshot, version, modules, vectors, self.dim)
            log.info("catalog v%s: %s modules, %s vectors", version, len(modules), len(self.snapshot.matrix))
            return True

    async def follow(self, every: float) -> None:
        while True:
            try:
                await self.refresh()
            except Exception:
                log.exception("catalog refresh failed")
            await asyncio.sleep(every)
