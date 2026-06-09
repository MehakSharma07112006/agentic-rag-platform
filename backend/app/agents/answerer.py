"""Grounded answer generation with citations and an abstain mode.

The answerer builds a numbered CONTEXT block from reranked chunks, instructs the model to
answer ONLY from that context and cite sources as [n], and abstains when retrieval support
is too weak. Returns the answer, citations, and token usage.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from app.agents.llm import llm
from app.core.config import settings

SYSTEM = (
    "You are a precise engineering assistant. Answer the QUESTION using ONLY the numbered "
    "CONTEXT passages. Cite every claim with the passage number in square brackets like [1]. "
    "If the context does not contain enough information, reply exactly with INSUFFICIENT_EVIDENCE. "
    "Do not use outside knowledge."
)


@dataclass
class AnswerResult:
    answer: str
    abstained: bool
    citations: List[dict] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model: str = ""
    backend: str = ""


def _build_context(chunks: List[dict]) -> tuple[str, List[dict]]:
    lines, citations = [], []
    for i, ch in enumerate(chunks, start=1):
        meta_bits = []
        if ch.get("title"):
            meta_bits.append(ch["title"])
        if ch.get("section"):
            meta_bits.append(f"§{ch['section']}")
        if ch.get("symbol"):
            meta_bits.append(f"symbol={ch['symbol']}")
        header = " | ".join(meta_bits) or ch.get("source_uri", "source")
        lines.append(f"[{i}] ({header})\n{ch.get('content','')}")
        citations.append({
            "n": i,
            "chunk_id": ch.get("chunk_id"),
            "title": ch.get("title", ""),
            "section": ch.get("section", ""),
            "symbol": ch.get("symbol", ""),
            "source_uri": ch.get("source_uri", ""),
            "domain": ch.get("domain", ""),
            "rerank_score": ch.get("rerank_score", 0.0),
            "snippet": (ch.get("content", "")[:240]),
        })
    return "\n\n".join(lines), citations


def _context_overlap(query: str, chunks: List[dict]) -> float:
    """Fraction of query terms covered by the retrieved context — a robust abstain signal."""
    import re

    q = {t for t in re.findall(r"[a-z0-9_]+", query.lower()) if len(t) > 2}
    if not q:
        return 1.0
    ctx = set()
    for c in chunks:
        ctx |= set(re.findall(r"[a-z0-9_]+", c.get("content", c.get("snippet", "")).lower()))
    return len(q & ctx) / len(q)


def generate_answer(query: str, reranked: List[dict]) -> AnswerResult:
    # Abstain when retrieval support is too weak. Combine two signals so neither the
    # rerank score scale nor incidental term matches can dominate:
    #   (a) top reranked score below threshold, OR
    #   (b) the context covers too few of the query's content terms.
    top_score = reranked[0].get("rerank_score", 0.0) if reranked else 0.0
    coverage = _context_overlap(query, reranked)
    if not reranked or top_score < settings.abstain_threshold or coverage < settings.min_context_coverage:
        return AnswerResult(
            answer="I don't have enough supporting evidence in the indexed sources to answer this confidently.",
            abstained=True,
            citations=[],
        )

    context, citations = _build_context(reranked)
    user = f"CONTEXT:\n{context}\n\nQUESTION: {query}\n\nGrounded answer with citations:"
    res = llm.complete(SYSTEM, user, temperature=0.1, max_tokens=700)

    text = res.text.strip()
    if "INSUFFICIENT_EVIDENCE" in text.upper():
        return AnswerResult(
            answer="The retrieved sources don't contain enough information to answer this confidently.",
            abstained=True,
            citations=citations,
            prompt_tokens=res.prompt_tokens,
            completion_tokens=res.completion_tokens,
            model=res.model,
            backend=res.backend,
        )

    return AnswerResult(
        answer=text,
        abstained=False,
        citations=citations,
        prompt_tokens=res.prompt_tokens,
        completion_tokens=res.completion_tokens,
        model=res.model,
        backend=res.backend,
    )
