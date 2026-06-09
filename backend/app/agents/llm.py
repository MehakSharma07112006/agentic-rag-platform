"""LLM client wrapper with a grounded extractive stub fallback and token accounting.

- backend="openai": real chat completion (set OPENAI_API_KEY, LLM_BACKEND=openai).
- backend="stub": grounded extractive synthesis from retrieved context (no key).
Both report token usage so the cost/latency dashboards work in either mode.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional


def estimate_tokens(text: str) -> int:
    # ~4 chars/token heuristic, good enough for cost dashboards without a tokenizer dep.
    return max(1, len(text) // 4)


@dataclass
class LLMResult:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model: str = ""
    backend: str = ""
    raw: dict = field(default_factory=dict)


class LLMClient:
    def __init__(self) -> None:
        from app.core.config import settings

        self.settings = settings
        self.backend = settings.llm_backend
        self._client = None
        if self.backend == "openai":
            try:
                from openai import OpenAI

                self._client = OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
            except Exception:
                self.backend = "stub"

    def complete(self, system: str, user: str, temperature: float = 0.1, max_tokens: int = 700) -> LLMResult:
        if self.backend == "openai" and self._client is not None:
            try:
                resp = self._client.chat.completions.create(
                    model=self.settings.llm_model,
                    messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                usage = resp.usage
                return LLMResult(
                    text=resp.choices[0].message.content or "",
                    prompt_tokens=getattr(usage, "prompt_tokens", estimate_tokens(system + user)),
                    completion_tokens=getattr(usage, "completion_tokens", 0),
                    model=self.settings.llm_model,
                    backend="openai",
                )
            except Exception as e:  # graceful fallback
                return self._stub(system, user, error=str(e))
        return self._stub(system, user)

    # --- grounded extractive stub ---
    def _stub(self, system: str, user: str, error: Optional[str] = None) -> LLMResult:
        # Extract the CONTEXT block and the QUESTION from the prompt the answerer builds.
        ctx_match = re.search(r"CONTEXT:\n(.*?)\n\nQUESTION:", user, re.DOTALL)
        q_match = re.search(r"QUESTION:\s*(.*)", user, re.DOTALL)
        context = ctx_match.group(1).strip() if ctx_match else user
        question = q_match.group(1).strip() if q_match else ""

        # Pick the most relevant sentences from context by query-term overlap.
        q_terms = set(re.findall(r"[a-z0-9_]+", question.lower()))
        sentences = re.split(r"(?<=[.!?])\s+|\n+", context)
        scored = []
        for s in sentences:
            s_clean = s.strip()
            if len(s_clean) < 15:
                continue
            terms = set(re.findall(r"[a-z0-9_]+", s_clean.lower()))
            overlap = len(q_terms & terms)
            if overlap:
                scored.append((overlap, s_clean))
        scored.sort(key=lambda x: x[0], reverse=True)
        top = [s for _, s in scored[:4]]
        if top:
            body = " ".join(top)
            answer = (
                f"Based on the retrieved context: {body}\n\n"
                "(Grounded extractive answer — set LLM_BACKEND=openai with an API key for fully synthesized responses.)"
            )
        else:
            answer = "INSUFFICIENT_EVIDENCE"
        return LLMResult(
            text=answer,
            prompt_tokens=estimate_tokens(system + user),
            completion_tokens=estimate_tokens(answer),
            model="stub-extractive",
            backend="stub",
            raw={"error": error} if error else {},
        )


llm = LLMClient()
