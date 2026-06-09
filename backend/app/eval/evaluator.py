"""Evaluation: the RAG triad (context relevance, groundedness, answer relevance) plus
retrieval ranking metrics (Hit@K, MRR, MAP, NDCG).

Reference-free signals are computed for every live query so the dashboard always has
data. When a golden dataset provides relevant_refs, full ranking metrics are computed.
All scorers are lexical/heuristic so they run with no API key; swap in Ragas/DeepEval
by re-implementing these functions.
"""
from __future__ import annotations

import math
import re
from typing import List

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _tok(text: str) -> set:
    return set(_TOKEN_RE.findall((text or "").lower()))


def _overlap_ratio(a: str, b: str) -> float:
    ta, tb = _tok(a), _tok(b)
    if not ta:
        return 0.0
    return len(ta & tb) / len(ta)


# ---------- reference-free triad ----------
def context_relevance(query: str, contexts: List[dict]) -> float:
    """How well retrieved chunks cover the query terms (avg over chunks)."""
    if not contexts:
        return 0.0
    scores = [_overlap_ratio(query, c.get("content", c.get("snippet", ""))) for c in contexts]
    return round(sum(scores) / len(scores), 3)


def groundedness(answer: str, contexts: List[dict]) -> float:
    """Fraction of answer content terms supported by the retrieved context."""
    ctx_terms = set()
    for c in contexts:
        ctx_terms |= _tok(c.get("content", c.get("snippet", "")))
    ans_terms = _tok(answer)
    # ignore boilerplate/stopwords-ish short tokens
    ans_terms = {t for t in ans_terms if len(t) > 2}
    if not ans_terms:
        return 0.0
    supported = len(ans_terms & ctx_terms)
    return round(supported / len(ans_terms), 3)


def answer_relevance(query: str, answer: str) -> float:
    """How well the answer addresses the query terms."""
    return round(_overlap_ratio(query, answer), 3)


def evaluate_run(query: str, answer: str, contexts: List[dict], abstained: bool) -> dict:
    if abstained:
        return {
            "context_relevance": context_relevance(query, contexts),
            "groundedness": 1.0,            # abstaining is trivially grounded
            "answer_relevance": 0.0,
            "abstained": True,
        }
    return {
        "context_relevance": context_relevance(query, contexts),
        "groundedness": groundedness(answer, contexts),
        "answer_relevance": answer_relevance(query, answer),
        "abstained": False,
    }


# ---------- retrieval ranking metrics (need ground truth) ----------
def _is_relevant(chunk: dict, refs: List[str]) -> bool:
    hay = f"{chunk.get('title','')} {chunk.get('section','')} {chunk.get('snippet', chunk.get('content',''))}".lower()
    return any(ref.lower() in hay for ref in refs)


def hit_at_k(ranked: List[dict], refs: List[str], k: int) -> float:
    return 1.0 if any(_is_relevant(c, refs) for c in ranked[:k]) else 0.0


def mrr(ranked: List[dict], refs: List[str]) -> float:
    for i, c in enumerate(ranked, start=1):
        if _is_relevant(c, refs):
            return 1.0 / i
    return 0.0


def average_precision(ranked: List[dict], refs: List[str]) -> float:
    hits, score = 0, 0.0
    for i, c in enumerate(ranked, start=1):
        if _is_relevant(c, refs):
            hits += 1
            score += hits / i
    return score / hits if hits else 0.0


def ndcg(ranked: List[dict], refs: List[str], k: int) -> float:
    dcg = 0.0
    for i, c in enumerate(ranked[:k], start=1):
        rel = 1.0 if _is_relevant(c, refs) else 0.0
        dcg += rel / math.log2(i + 1)
    ideal_hits = min(len(refs), k)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1)) or 1.0
    return dcg / idcg


def retrieval_metrics(ranked: List[dict], refs: List[str], k: int = 5) -> dict:
    if not refs:
        return {}
    return {
        f"hit@{k}": round(hit_at_k(ranked, refs, k), 3),
        "mrr": round(mrr(ranked, refs), 3),
        "map": round(average_precision(ranked, refs), 3),
        f"ndcg@{k}": round(ndcg(ranked, refs, k), 3),
    }
