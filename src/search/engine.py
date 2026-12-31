import asyncio
import math
import re
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np

from src.catalog.models import Platform
from src.catalog.text import rerank_text
from src.config import Settings
from src.db import Database
from src.search.index import CatalogIndex, Entry, Snapshot, query_author_keys
from src.search.voyage import Voyage

Mode = Literal["author", "semantic", "text"]


@dataclass(frozen=True, slots=True)
class Thresholds:
    floor: float
    min_score: float
    margin_hi: float
    margin_lo: float
    desc_weight: float


@dataclass(slots=True)
class Candidate:
    entry: Entry
    sim: float
    likes: int = 0
    dislikes: int = 0

    @property
    def popularity(self) -> float:
        total = self.likes + self.dislikes
        if total == 0:
            return 0.0
        return (self.likes - self.dislikes) / total * min(math.log1p(total) / math.log1p(200), 1.0)

    @property
    def rank(self) -> int:
        return self.likes * 5 - self.dislikes * 3


@dataclass(slots=True)
class SearchResult:
    mode: Mode
    items: list[Candidate]


def query_terms(query: str) -> list[str]:
    return [t for t in re.findall(r"[a-zа-я0-9]+", query.lower().replace("ё", "е")) if len(t) >= 2]


def lexical_hits(terms: list[str], entry: Entry) -> tuple[float, float, float]:
    if not terms:
        return 0.0, 0.0, 0.0
    n = len(terms)
    name = sum(t in entry.name for t in terms) / n
    commands = sum(t in entry.commands for t in terms) / n
    desc = sum(bool(re.search(r"(?<![a-zа-я0-9])" + re.escape(t), entry.description)) for t in terms) / n
    return name, commands, desc


def local_scores(terms: list[str], candidates: list[Candidate]) -> list[tuple[float, float, Candidate]]:
    scored = []
    for c in candidates:
        name, commands, desc = lexical_hits(terms, c.entry)
        score = c.sim + 0.12 * name + 0.05 * commands + 0.04 * desc + 0.015 * c.popularity
        scored.append((score, name, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    return scored


def local_rerank(terms: list[str], candidates: list[Candidate]) -> list[Candidate]:
    if not candidates:
        return []
    scored = local_scores(terms, candidates)
    cutoff = scored[0][0] - 0.10
    top_sim = max(c.sim for c in candidates)
    kept = [
        c
        for score, name, c in scored
        if (score >= cutoff or (name >= 1.0 and c.sim >= top_sim - 0.15)) and c.sim >= 0.32
    ][:30]
    return kept or [scored[0][2]]


def filter_reranked(
    terms: list[str], ranked: list[tuple[Candidate, float]], thresholds: Thresholds, hints: bool
) -> list[Candidate]:
    if not ranked:
        return []
    best = ranked[0][1]
    if best < thresholds.floor:
        return []
    if best < thresholds.min_score:
        keep = [c for c, s in ranked if s >= best - 0.08][:3]
        return keep or [ranked[0][0]]
    margin = thresholds.margin_hi if best >= 0.65 else thresholds.margin_lo
    cutoff = max(thresholds.min_score, min(best - margin, 0.66))
    kept = [(c, s) for c, s in ranked if s >= cutoff][:30]
    if hints and len(kept) < 5:
        floor = max(0.5, best - 0.25)
        chosen = {id(c) for c, _ in kept}
        for c, s in ranked:
            if len(kept) >= 5 or s < floor:
                break
            if id(c) not in chosen:
                kept.append((c, s))
    kept.sort(
        key=lambda x: x[1] + 0.03 * x[0].popularity + thresholds.desc_weight * lexical_hits(terms, x[0].entry)[2],
        reverse=True,
    )
    return [c for c, _ in kept]


class SearchEngine:
    def __init__(self, index: CatalogIndex, voyage: Voyage, db: Database, settings: Settings) -> None:
        self.index = index
        self.voyage = voyage
        self.db = db
        self.max_docs = settings.voyage_max_docs
        self.limit = settings.search_limit
        self.candidates = settings.semantic_candidates

    async def search(
        self, query: str, userbots: tuple[Platform, ...], official_only: bool, semantic: bool
    ) -> SearchResult:
        snap = self.index.snapshot
        view = snap.view(userbots, official_only)
        authors = self._authors(snap, view, query)
        if authors:
            items = await self._with_votes(authors)
            items.sort(key=lambda c: c.rank, reverse=True)
            return SearchResult("author", items[: self.limit])
        if semantic:
            found = await self._semantic(snap, view, query)
            if found is not None:
                return SearchResult("semantic", found)
        return SearchResult("text", await self._text(snap, view, query))

    def _authors(self, snap: Snapshot, view: list[int], query: str) -> list[Candidate]:
        allowed = set(view)
        hits: set[int] = set()
        for variant in (query, query.lower()):
            for key in query_author_keys(variant):
                hits.update(i for i in snap.authors.get(key, ()) if i in allowed)
        return [Candidate(snap.entries[i], 1.0) for i in sorted(hits)]

    async def _text(self, snap: Snapshot, view: list[int], query: str) -> list[Candidate]:
        needle = query.lower()
        items = await self._with_votes(
            [Candidate(snap.entries[i], 0.0) for i in view if needle in snap.entries[i].haystack]
        )
        items.sort(key=lambda c: c.rank, reverse=True)
        return items[: self.limit]

    async def _semantic(self, snap: Snapshot, view: list[int], query: str) -> list[Candidate] | None:
        rows = [i for i in view if snap.entries[i].row is not None]
        if not rows:
            return None
        vector = await self.voyage.embed_query(query)
        if vector is None or vector.shape[0] != snap.matrix.shape[1]:
            return None
        terms = query_terms(query)
        picked = await asyncio.to_thread(self._nearest, snap, rows, vector, terms, self.candidates)
        candidates = await self._with_votes(picked)
        return await self._rerank(query, terms, candidates, snap.has_hints)

    @staticmethod
    def _nearest(
        snap: Snapshot, rows: list[int], vector: np.ndarray, terms: list[str], candidates: int
    ) -> list[Candidate]:
        matrix_rows = np.fromiter((snap.entries[i].row for i in rows), dtype=np.int64, count=len(rows))
        sims = snap.matrix[matrix_rows] @ vector
        k = min(candidates, len(rows))
        top = np.argpartition(sims, -k)[-k:]
        top = top[np.argsort(sims[top])[::-1]]
        chosen = [int(t) for t in top]
        if terms:
            seen = set(chosen)
            chosen.extend(
                j for j, i in enumerate(rows) if j not in seen and all(t in snap.entries[i].name for t in terms)
            )
        return [Candidate(snap.entries[rows[j]], float(sims[j])) for j in chosen]

    async def _rerank(self, query: str, terms: list[str], candidates: list[Candidate], hints: bool) -> list[Candidate]:
        if not candidates:
            return []
        if len(query.strip()) < 3:
            return local_rerank(terms, candidates)
        pool = candidates
        if len(pool) > self.max_docs:
            pool = [c for _, _, c in local_scores(terms, candidates)[: self.max_docs]]
        scores = await self.voyage.rerank(query, [rerank_text(c.entry.module) for c in pool])
        if not scores:
            return local_rerank(terms, candidates)
        ranked = [(pool[i], s) for i, s in scores if i < len(pool)]
        thresholds = Thresholds(0.60, 0.60, 0.22, 0.08, 0.05) if hints else Thresholds(0.45, 0.50, 0.18, 0.12, 0.03)
        return filter_reranked(terms, ranked, thresholds, hints)

    async def _with_votes(self, candidates: list[Candidate]) -> list[Candidate]:
        if not candidates:
            return candidates
        ids = [c.entry.module["id"] for c in candidates]
        counts: dict[str, dict[str, Any]] = {
            d["id"]: d for d in await self.db.fetch("select id, likes, dislikes from modules where id = any(%s)", ids)
        }
        for c in candidates:
            doc = counts.get(c.entry.module["id"], {})
            c.likes = doc.get("likes", 0)
            c.dislikes = doc.get("dislikes", 0)
        return candidates
