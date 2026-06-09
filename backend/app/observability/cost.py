"""Cost estimation per request from token usage + rerank units.

Uses the per-1K-token rates in settings (override via env for your provider). Captures
prompt, completion, embedding and rerank cost so the dashboard can attribute spend.
"""
from __future__ import annotations

from app.core.config import settings


def compute_cost(tokens: dict, rerank_units: int = 0) -> float:
    prompt = tokens.get("prompt", 0)
    completion = tokens.get("completion", 0)
    embedding = tokens.get("embedding", 0)
    cost = (
        prompt / 1000 * settings.cost_prompt_per_1k
        + completion / 1000 * settings.cost_completion_per_1k
        + embedding / 1000 * settings.cost_embedding_per_1k
        + rerank_units / 1000 * settings.cost_rerank_per_1k
    )
    return cost
