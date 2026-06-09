"""Routing agent: classify a query into a knowledge domain.

Routing is a core agentic-RAG pattern — it decides which source/workflow handles a query.
Uses a fast keyword-signal classifier by default, with an optional LLM classifier when
LLM_BACKEND=openai. Always returns a domain plus a confidence and a rationale for the trace.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.agents.llm import llm
from app.core.config import settings

DOMAINS = ["code", "docs", "migration", "runbook", "web"]

_SIGNALS = {
    "code": ["function", "class", "method", "import", "variable", "implement", "bug", "stack trace",
             "exception", "compile", "syntax", "api call", "endpoint", "symbol", "def ", "return"],
    "migration": ["migrate", "migration", "upgrade", "breaking change", "v1", "v2", "deprecat",
                  "changelog", "backward", "compat", "version"],
    "runbook": ["runbook", "incident", "on-call", "oncall", "restart", "rollback", "alert",
                "outage", "deploy", "rotate", "playbook", "ops", "recover"],
    "docs": ["how to", "what is", "explain", "guide", "overview", "configure", "setup",
             "architecture", "concept", "usage", "tutorial"],
}


@dataclass
class RouteDecision:
    domain: str
    confidence: float
    rationale: str
    method: str


def _keyword_route(query: str) -> RouteDecision:
    q = query.lower()
    scores = {d: 0 for d in _SIGNALS}
    for domain, kws in _SIGNALS.items():
        for kw in kws:
            if kw in q:
                scores[domain] += 1
    best = max(scores, key=scores.get)
    total = sum(scores.values())
    if total == 0:
        return RouteDecision("docs", 0.4, "No strong signal; defaulting to docs.", "keyword")
    conf = scores[best] / total
    matched = [kw for kw in _SIGNALS[best] if kw in q]
    return RouteDecision(best, round(conf, 2), f"Matched {best} signals: {matched}", "keyword")


def _llm_route(query: str) -> RouteDecision:
    system = (
        "You are a routing classifier for an engineering knowledge base. "
        "Classify the user question into exactly one domain: code, docs, migration, runbook, web. "
        "Reply with only the domain word."
    )
    res = llm.complete(system, f"Question: {query}\nDomain:", temperature=0.0, max_tokens=5)
    word = re.findall(r"[a-z]+", res.text.lower())
    domain = next((w for w in word if w in DOMAINS), None)
    if domain:
        return RouteDecision(domain, 0.8, f"LLM classified as {domain}.", "llm")
    return _keyword_route(query)


def route(query: str) -> RouteDecision:
    if settings.llm_backend == "openai":
        try:
            return _llm_route(query)
        except Exception:
            pass
    return _keyword_route(query)
