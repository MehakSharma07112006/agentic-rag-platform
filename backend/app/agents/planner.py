"""Planning agent: decompose complex queries into sub-queries.

Query-planning agents break a hard prompt into step-by-step sub-problems whose evidence
is later combined. Simple questions skip planning (single sub-query). Complexity is
detected via conjunctions, multiple question marks, and length; an LLM planner is used
when available.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

from app.agents.llm import llm
from app.core.config import settings

_COMPLEX_MARKERS = [" and ", " then ", " also ", " as well as ", " plus ", " which ", " what breaks", " impact"]


@dataclass
class Plan:
    is_complex: bool
    subqueries: List[str] = field(default_factory=list)
    rationale: str = ""
    method: str = "heuristic"


def _looks_complex(query: str) -> bool:
    q = query.lower()
    if query.count("?") > 1:
        return True
    if len(query.split()) > 22:
        return True
    return sum(1 for m in _COMPLEX_MARKERS if m in q) >= 1 and len(query.split()) > 10


def _heuristic_plan(query: str) -> Plan:
    if not _looks_complex(query):
        return Plan(False, [query], "Single-step query.", "heuristic")
    # Split on conjunctions / clause boundaries into focused sub-queries.
    parts = re.split(r"\band\b|\bthen\b|\balso\b|,|;|\?", query, flags=re.IGNORECASE)
    subs = [p.strip(" .") for p in parts if len(p.strip()) > 8]
    subs = subs[:4] or [query]
    return Plan(True, subs, f"Decomposed into {len(subs)} sub-queries.", "heuristic")


def _llm_plan(query: str) -> Plan:
    if not _looks_complex(query):
        return Plan(False, [query], "Single-step query.", "llm")
    system = (
        "You decompose a complex engineering question into 2-4 focused sub-queries that can "
        "each be answered by retrieval. Output one sub-query per line, no numbering."
    )
    res = llm.complete(system, f"Question: {query}\nSub-queries:", temperature=0.1, max_tokens=200)
    subs = [line.strip("-• ").strip() for line in res.text.splitlines() if len(line.strip()) > 8]
    subs = subs[:4] or [query]
    return Plan(True, subs, f"LLM decomposed into {len(subs)} sub-queries.", "llm")


def plan(query: str) -> Plan:
    if settings.llm_backend == "openai":
        try:
            return _llm_plan(query)
        except Exception:
            pass
    return _heuristic_plan(query)
