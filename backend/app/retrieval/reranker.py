"""Reranking after hybrid merge.

Default: a lightweight local cross-encoder-style scorer combining lexical overlap,
token coverage and phrase proximity — good enough to reorder top-k meaningfully with
no model or key. Optional Cohere reranker for production quality.
"""
from __future__ import annotations

import re
from typing import List

from app.core.config import settings

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def _tok(text: str) -> List[str]:
    return _TOKEN_RE.findall(text.lower())


def _lite_score(query: str, content: str) -> float:
    q = _tok(query)
    d = _tok(content)
    if not q or not d:
        return 0.0
    qset, dset = set(q), set(d)
    overlap = len(qset & dset)
    coverage = overlap / len(qset)            # how many query terms are present
    dcontent = " ".join(d)
    # phrase proximity bonus: reward consecutive query bigrams appearing in the doc
    proximity = 0.0
    for i in range(len(q) - 1):
        if f"{q[i]} {q[i+1]}" in dcontent:
            proximity += 0.15
    # density: overlap relative to doc length (favor focused chunks)
    density = overlap / (len(dset) ** 0.5)
    return coverage + 0.1 * density + proximity


class Reranker:
    def __init__(self) -> None:
        self.backend = settings.reranker_backend
        self._client = None
        if self.backend == "cohere":
            try:
                import cohere

                self._client = cohere.Client(settings.cohere_api_key)
            except Exception:
                self.backend = "cross_encoder_lite"

    def rerank(self, query: str, candidates: List[dict], top_k: int) -> List[dict]:
        if not candidates:
            return []
        if self.backend == "cohere" and self._client is not None:
            try:
                docs = [c.get("content", "") for c in candidates]
                res = self._client.rerank(query=query, documents=docs, top_n=min(top_k, len(docs)))
                out = []
                for r in res.results:
                    c = dict(candidates[r.index])
                    c["rerank_score"] = float(r.relevance_score)
                    out.append(c)
                return out
            except Exception:
                pass
        # local lite reranker
        for c in candidates:
            c["rerank_score"] = _lite_score(query, c.get("content", ""))
        ranked = sorted(candidates, key=lambda c: c["rerank_score"], reverse=True)
        return ranked[:top_k]


reranker = Reranker()
