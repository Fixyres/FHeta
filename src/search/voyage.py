import asyncio
import logging
import time
from collections import OrderedDict, deque

import httpx
import numpy as np

from src.config import Settings

log = logging.getLogger(__name__)


class _Lru[K, V]:
    def __init__(self, size: int) -> None:
        self.size = size
        self.items: OrderedDict[K, V] = OrderedDict()

    def get(self, key: K) -> V | None:
        value = self.items.get(key)
        if value is not None:
            self.items.move_to_end(key)
        return value

    def put(self, key: K, value: V) -> None:
        self.items[key] = value
        if len(self.items) > self.size:
            self.items.popitem(last=False)


class Voyage:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.url = settings.voyage_base_url.rstrip("/")
        self.embed_model = settings.voyage_embed_model
        self.dim = settings.voyage_embed_dim
        self.rerank_model = settings.voyage_rerank_model
        self.rpm = settings.voyage_rpm
        self.tpm = settings.voyage_tpm
        self._http = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.voyage_timeout, connect=settings.voyage_connect_timeout),
            headers={"Authorization": f"Bearer {settings.voyage_key.get_secret_value()}"},
        )
        self._calls: deque[list[float]] = deque()
        self._lock = asyncio.Lock()
        self._paused_until = 0.0
        self._queries: _Lru[str, np.ndarray] = _Lru(settings.voyage_query_cache)
        self._reranks: _Lru[tuple, list[tuple[int, float]]] = _Lru(settings.voyage_rerank_cache)

    @property
    def available(self) -> bool:
        return time.monotonic() >= self._paused_until

    async def close(self) -> None:
        await self._http.aclose()

    def _pause(self, seconds: float, reason: str) -> None:
        self._paused_until = time.monotonic() + seconds
        log.warning("voyage paused for %ss: %s", seconds, reason)

    async def _reserve(self, tokens: int) -> list[float] | None:
        async with self._lock:
            now = time.monotonic()
            while self._calls and now - self._calls[0][0] >= 60:
                self._calls.popleft()
            used = sum(entry[1] for entry in self._calls)
            if len(self._calls) >= self.rpm or used + tokens > self.tpm:
                return None
            entry = [now, float(tokens)]
            self._calls.append(entry)
            return entry

    async def _post(self, url: str, payload: dict) -> dict | None:
        try:
            response = await self._http.post(url, json=payload)
        except httpx.HTTPError as exc:
            self._pause(self.settings.voyage_error_pause, repr(exc))
            return None
        if response.status_code == 429:
            self._pause(self.settings.voyage_error_pause, "rate limited")
            return None
        if response.status_code != 200:
            self._pause(self.settings.voyage_failure_pause, f"HTTP {response.status_code}")
            return None
        return response.json()

    async def embed_query(self, query: str) -> np.ndarray | None:
        cached = self._queries.get(query)
        if cached is not None:
            return cached
        if not self.available:
            return None
        data = await self._post(
            f"{self.url}/embeddings",
            {
                "input": [query],
                "model": self.embed_model,
                "input_type": "query",
                "output_dimension": self.dim,
                "truncation": True,
            },
        )
        if not data or not data.get("data"):
            return None
        vector = _normalize(np.asarray(data["data"][0]["embedding"], dtype=np.float32))
        self._queries.put(query, vector)
        return vector

    async def embed_documents(self, texts: list[str]) -> np.ndarray | None:
        out: list[np.ndarray] = []
        for batch in _batches(texts, self.settings.voyage_batch_size, self.settings.voyage_batch_tokens):
            data = await self._post(
                f"{self.url}/embeddings",
                {
                    "input": batch,
                    "model": self.embed_model,
                    "input_type": "document",
                    "output_dimension": self.dim,
                    "truncation": True,
                },
            )
            if not data or len(data.get("data", [])) != len(batch):
                return None
            rows = sorted(data["data"], key=lambda r: r["index"])
            out.append(np.asarray([r["embedding"] for r in rows], dtype=np.float32))
        if not out:
            return np.zeros((0, self.dim), dtype=np.float32)
        matrix = np.vstack(out)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1
        return (matrix / norms).astype(np.float32)

    async def rerank(self, query: str, documents: list[str]) -> list[tuple[int, float]] | None:
        if not documents:
            return None
        key = (query, tuple(documents))
        cached = self._reranks.get(key)
        if cached is not None:
            return cached
        if not self.available:
            return None
        estimate = int((len(query) / 3.3 + 1) * len(documents) + sum(len(d) for d in documents) / 3.3) + 1
        entry = await self._reserve(estimate)
        if entry is None:
            return None
        data = await self._post(
            f"{self.url}/rerank",
            {"query": query, "documents": documents, "model": self.rerank_model, "truncation": True},
        )
        if not data or "data" not in data:
            return None
        used = (data.get("usage") or {}).get("total_tokens")
        if isinstance(used, int):
            entry[1] = float(used)
        results = sorted(
            ((int(r["index"]), float(r["relevance_score"])) for r in data["data"]), key=lambda x: x[1], reverse=True
        )
        self._reranks.put(key, results)
        return results


def _normalize(vector: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(vector)
    return vector / norm if norm > 0 else vector


def _batches(texts: list[str], size: int, budget: int) -> list[list[str]]:
    batches: list[list[str]] = []
    current: list[str] = []
    tokens = 0
    for text in texts:
        cost = min(int(len(text) / 2.5) + 1, budget)
        if current and (len(current) >= size or tokens + cost > budget):
            batches.append(current)
            current, tokens = [], 0
        current.append(text)
        tokens += cost
    if current:
        batches.append(current)
    return batches
