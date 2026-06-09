"""Hybrid retrieval: vector + BM25, fused with Reciprocal Rank Fusion, then reranked.

RRF is a robust, score-scale-agnostic way to merge two ranked lists. The merged top-k
is handed to the reranker for final ordering. Returns rich candidate dicts carrying
content, metadata and per-stage scores for the trace viewer.
"""
from __future__ import annotations

import time
from typing import List, Optional

from app.core.config import settings
from app.retrieval.embeddings import embedder
from app.retrieval.keyword import get_keyword_index
from app.retrieval.reranker import reranker
from app.retrieval.vector_store import get_vector_store


def _rrf(rank: int, k: int = 60) -> float:
    return 1.0 / (k + rank)


def _domain_filter(items: List[dict], domain: Optional[str]) -> List[dict]:
    if not domain or domain == "any":
        return items
    keep = [i for i in items if i.get("domain") == domain]
    # If filtering removes everything, fall back to unfiltered (router may have erred).
    return keep or items


def hybrid_search(
    query: str,
    domain: Optional[str] = None,
    top_k_final: Optional[int] = None,
) -> dict:
    top_k_final = top_k_final or settings.top_k_final
    timings: dict[str, float] = {}

    t0 = time.perf_counter()
    qvec = embedder.embed_one(query)
    vector_hits = get_vector_store().search(qvec, settings.top_k_vector)
    timings["vector_ms"] = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    keyword_hits = get_keyword_index().search(query, settings.top_k_keyword)
    timings["keyword_ms"] = (time.perf_counter() - t1) * 1000

    vector_hits = _domain_filter(vector_hits, domain)
    keyword_hits = _domain_filter(keyword_hits, domain)

    # --- Reciprocal Rank Fusion ---
    fused: dict[str, dict] = {}
    for rank, hit in enumerate(vector_hits):
        cid = hit["chunk_id"]
        entry = fused.setdefault(cid, {**hit, "vector_score": hit.get("score", 0.0), "keyword_score": 0.0, "fused_score": 0.0})
        entry["fused_score"] += _rrf(rank)
        entry["vector_score"] = hit.get("score", 0.0)
    for rank, hit in enumerate(keyword_hits):
        cid = hit["chunk_id"]
        entry = fused.setdefault(cid, {**hit, "vector_score": 0.0, "keyword_score": hit.get("score", 0.0), "fused_score": 0.0})
        entry["fused_score"] += _rrf(rank)
        entry["keyword_score"] = hit.get("score", 0.0)

    merged = sorted(fused.values(), key=lambda c: c["fused_score"], reverse=True)
    merged_top = merged[: max(settings.top_k_vector, settings.top_k_keyword)]

    t2 = time.perf_counter()
    reranked = reranker.rerank(query, [dict(c) for c in merged_top], top_k_final)
    timings["rerank_ms"] = (time.perf_counter() - t2) * 1000

    return {
        "query": query,
        "domain": domain,
        "vector_candidates": vector_hits,
        "keyword_candidates": keyword_hits,
        "merged": merged_top,
        "reranked": reranked,
        "timings": timings,
    }
