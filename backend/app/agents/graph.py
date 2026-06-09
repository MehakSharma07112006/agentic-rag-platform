"""Agentic RAG orchestration.

Implemented as a LangGraph StateGraph when langgraph is installed, with an identical
pure-Python fallback so the platform always runs. The flow mirrors common agentic-RAG
designs:

    query -> router -> planner -> (retrieve+rerank per sub-query) -> answer -> evaluate

Every node appends a structured step to the trace and records latency, so the trace
viewer can show the full lifecycle.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List

from app.agents import router as router_mod
from app.agents.answerer import generate_answer
from app.agents.planner import plan as plan_query
from app.core.config import settings
from app.eval.evaluator import evaluate_run
from app.observability.cost import compute_cost
from app.retrieval.hybrid import hybrid_search


def _now_ms() -> float:
    return time.perf_counter() * 1000


def run_pipeline(query: str) -> Dict[str, Any]:
    """Execute the full agentic RAG pipeline and return a complete trace dict."""
    steps: List[dict] = []
    latency: Dict[str, float] = {}
    t_start = _now_ms()

    # --- 1. Router ---
    t = _now_ms()
    decision = router_mod.route(query)
    latency["router_ms"] = _now_ms() - t
    steps.append({
        "node": "router",
        "domain": decision.domain,
        "confidence": decision.confidence,
        "rationale": decision.rationale,
        "method": decision.method,
        "latency_ms": round(latency["router_ms"], 2),
    })

    # --- 2. Planner ---
    t = _now_ms()
    p = plan_query(query)
    latency["planner_ms"] = _now_ms() - t
    steps.append({
        "node": "planner",
        "is_complex": p.is_complex,
        "subqueries": p.subqueries,
        "rationale": p.rationale,
        "method": p.method,
        "latency_ms": round(latency["planner_ms"], 2),
    })

    # --- 3. Retrieve + rerank per sub-query, then fuse evidence ---
    t = _now_ms()
    all_reranked: List[dict] = []
    retrieval_steps: List[dict] = []
    seen_chunk_ids = set()
    for sq in p.subqueries:
        res = hybrid_search(sq, domain=decision.domain if decision.domain != "web" else None)
        retrieval_steps.append({
            "subquery": sq,
            "vector_candidates": _slim(res["vector_candidates"]),
            "keyword_candidates": _slim(res["keyword_candidates"]),
            "reranked": _slim(res["reranked"]),
            "timings": {k: round(v, 2) for k, v in res["timings"].items()},
        })
        for c in res["reranked"]:
            if c["chunk_id"] not in seen_chunk_ids:
                seen_chunk_ids.add(c["chunk_id"])
                all_reranked.append(c)
    # Keep best evidence across sub-queries.
    all_reranked.sort(key=lambda c: c.get("rerank_score", 0.0), reverse=True)
    final_context = all_reranked[: settings.top_k_final]
    latency["retrieval_ms"] = _now_ms() - t
    steps.append({
        "node": "retrieve_rerank",
        "subquery_count": len(p.subqueries),
        "candidates_considered": len(all_reranked),
        "final_context_size": len(final_context),
        "per_subquery": retrieval_steps,
        "latency_ms": round(latency["retrieval_ms"], 2),
    })

    # --- 4. Grounded answer generation ---
    t = _now_ms()
    ans = generate_answer(query, final_context)
    latency["generation_ms"] = _now_ms() - t
    steps.append({
        "node": "answer",
        "abstained": ans.abstained,
        "model": ans.model,
        "backend": ans.backend,
        "citation_count": len(ans.citations),
        "latency_ms": round(latency["generation_ms"], 2),
    })

    latency["total_ms"] = _now_ms() - t_start

    # --- 5. Tokens + cost ---
    embed_tokens = sum(len(sq) // 4 for sq in p.subqueries)
    tokens = {
        "prompt": ans.prompt_tokens,
        "completion": ans.completion_tokens,
        "embedding": embed_tokens,
        "total": ans.prompt_tokens + ans.completion_tokens + embed_tokens,
    }
    cost = compute_cost(tokens, rerank_units=len(all_reranked))

    trace = {
        "query": query,
        "answer": ans.answer,
        "abstained": ans.abstained,
        "routed_domain": decision.domain,
        "steps": steps,
        "citations": ans.citations,
        "latency": {k: round(v, 2) for k, v in latency.items()},
        "tokens": tokens,
        "cost_usd": round(cost, 6),
        "final_context": _slim(final_context),
    }

    # --- 6. Evaluate (reference-free RAG triad + retrieval signal) ---
    trace["eval_scores"] = evaluate_run(query, ans.answer, final_context, abstained=ans.abstained)
    return trace


def _slim(chunks: List[dict]) -> List[dict]:
    """Trim chunk dicts to the fields the trace viewer needs."""
    out = []
    for c in chunks:
        out.append({
            "chunk_id": c.get("chunk_id"),
            "title": c.get("title", ""),
            "section": c.get("section", ""),
            "symbol": c.get("symbol", ""),
            "domain": c.get("domain", ""),
            "source_uri": c.get("source_uri", ""),
            "score": round(c.get("score", 0.0), 4),
            "vector_score": round(c.get("vector_score", 0.0), 4),
            "keyword_score": round(c.get("keyword_score", 0.0), 4),
            "fused_score": round(c.get("fused_score", 0.0), 4),
            "rerank_score": round(c.get("rerank_score", 0.0), 4),
            "snippet": (c.get("content", "")[:220]),
        })
    return out


# --- Optional LangGraph wrapper (used when installed; falls back transparently) ---
def build_langgraph_app():  # pragma: no cover - optional dependency
    try:
        from langgraph.graph import END, START, StateGraph
    except Exception:
        return None

    from typing import TypedDict

    class GraphState(TypedDict, total=False):
        query: str
        trace: dict

    def _node_run(state: GraphState) -> GraphState:
        return {"trace": run_pipeline(state["query"])}

    g = StateGraph(GraphState)
    g.add_node("agentic_rag", _node_run)
    g.add_edge(START, "agentic_rag")
    g.add_edge("agentic_rag", END)
    return g.compile()
