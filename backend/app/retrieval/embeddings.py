"""Embeddings with a zero-dependency local fallback and optional OpenAI backend.

The local "hash" embedder is deterministic and needs no API key, so vector retrieval
works immediately. Switch to real embeddings with EMBEDDING_BACKEND=openai.
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import List

from app.core.config import settings

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def _tokenize(text: str) -> List[str]:
    return _TOKEN_RE.findall(text.lower())


def _hash_embed(text: str, dim: int) -> List[float]:
    """Hashing trick: project token hashes into a fixed-dim vector, then L2-normalize.

    Captures lexical overlap well enough to make semantic-ish retrieval demonstrable
    without any model download or API key.
    """
    vec = [0.0] * dim
    tokens = _tokenize(text)
    if not tokens:
        return vec
    for tok in tokens:
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if (h >> 8) % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class Embedder:
    def __init__(self) -> None:
        self.backend = settings.embedding_backend
        self.dim = settings.embedding_dim
        self._client = None
        if self.backend == "openai":
            try:
                from openai import OpenAI

                self._client = OpenAI(
                    api_key=settings.openai_api_key,
                    base_url=settings.openai_base_url,
                )
            except Exception:  # pragma: no cover - fall back gracefully
                self.backend = "hash"

    def embed(self, texts: List[str]) -> List[List[float]]:
        if self.backend == "openai" and self._client is not None:
            try:
                resp = self._client.embeddings.create(
                    model=settings.embedding_model, input=texts
                )
                return [d.embedding for d in resp.data]
            except Exception:
                pass  # fall through to local
        return [_hash_embed(t, self.dim) for t in texts]

    def embed_one(self, text: str) -> List[float]:
        return self.embed([text])[0]


def cosine(a: List[float], b: List[float]) -> float:
    if not a or not b:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


embedder = Embedder()
