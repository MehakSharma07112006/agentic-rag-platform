"""Offline evaluation runner: execute a golden dataset and aggregate metrics.

For each item it runs the full pipeline, computes the reference-free triad plus
ranking metrics against the item's relevant_refs, and stores a reproducible EvalRun
with per-item detail (enables version comparison in the dashboard).
"""
from __future__ import annotations

import datetime as dt
from statistics import mean
from typing import List

from sqlalchemy.orm import Session

from app.agents.graph import run_pipeline
from app.db.models import EvalDataset, EvalItem, EvalRun
from app.eval.evaluator import retrieval_metrics


def run_dataset(db: Session, dataset_id: str, label: str | None = None) -> dict:
    dataset = db.get(EvalDataset, dataset_id)
    if not dataset:
        raise ValueError("dataset not found")
    items: List[EvalItem] = db.query(EvalItem).filter(EvalItem.dataset_id == dataset_id).all()

    results = []
    for item in items:
        trace = run_pipeline(item.question)
        ranked = trace.get("final_context", [])
        ret = retrieval_metrics(ranked, item.relevant_refs or [], k=5)
        results.append({
            "question": item.question,
            "answer": trace["answer"],
            "abstained": trace["abstained"],
            "routed_domain": trace["routed_domain"],
            "eval_scores": trace["eval_scores"],
            "retrieval_metrics": ret,
            "latency_ms": trace["latency"].get("total_ms", 0),
            "cost_usd": trace["cost_usd"],
            "tokens": trace["tokens"]["total"],
        })

    def _avg(key_path):
        vals = []
        for r in results:
            d = r
            for k in key_path:
                d = d.get(k, {}) if isinstance(d, dict) else {}
            if isinstance(d, (int, float)):
                vals.append(d)
        return round(mean(vals), 3) if vals else 0.0

    metrics = {
        "items": len(results),
        "abstention_rate": round(sum(1 for r in results if r["abstained"]) / len(results), 3) if results else 0.0,
        "avg_context_relevance": _avg(["eval_scores", "context_relevance"]),
        "avg_groundedness": _avg(["eval_scores", "groundedness"]),
        "avg_answer_relevance": _avg(["eval_scores", "answer_relevance"]),
        "avg_hit@5": _avg(["retrieval_metrics", "hit@5"]),
        "avg_mrr": _avg(["retrieval_metrics", "mrr"]),
        "avg_map": _avg(["retrieval_metrics", "map"]),
        "avg_ndcg@5": _avg(["retrieval_metrics", "ndcg@5"]),
        "avg_latency_ms": round(mean(r["latency_ms"] for r in results), 2) if results else 0.0,
        "avg_cost_usd": round(mean(r["cost_usd"] for r in results), 6) if results else 0.0,
        "total_cost_usd": round(sum(r["cost_usd"] for r in results), 6),
    }

    run = EvalRun(
        dataset_id=dataset_id,
        label=label or f"run-{dt.datetime.utcnow().strftime('%Y%m%d-%H%M%S')}",
        metrics=metrics,
        results=results,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return {"run_id": run.id, "label": run.label, "metrics": metrics, "results": results}
