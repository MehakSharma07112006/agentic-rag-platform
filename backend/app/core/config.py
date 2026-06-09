"""Central configuration. Everything heavy is optional so the platform runs out of the box.

Configure via environment variables or a .env file in the backend directory.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App ---
    app_name: str = "Agentic RAG Platform"
    environment: str = "development"
    cors_origins: str = "*"  # comma separated list, or "*"

    # --- Database (traces, runs, metrics, datasets, chunks) ---
    # Defaults to local SQLite so it works with zero infra. Point at Postgres for production:
    #   DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/ragdb
    database_url: str = "sqlite:///./rag_platform.db"

    # --- Vector store ---
    # "memory" (default, zero infra) | "qdrant"
    vector_backend: Literal["memory", "qdrant"] = "memory"
    qdrant_url: str = "http://localhost:6333"
    qdrant_collection: str = "rag_chunks"

    # --- Embeddings ---
    # "hash" (default, deterministic local, zero key) | "openai"
    embedding_backend: Literal["hash", "openai"] = "hash"
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 384  # used by the local hash embedder + index

    # --- LLM (answer generation) ---
    # "stub" (grounded extractive, no key) | "openai"
    llm_backend: Literal["stub", "openai"] = "stub"
    llm_model: str = "gpt-4o-mini"
    openai_api_key: str | None = None
    openai_base_url: str | None = None  # override for Azure / OpenRouter / local servers

    # --- Reranking ---
    # "cross_encoder_lite" (default, local heuristic) | "cohere"
    reranker_backend: Literal["cross_encoder_lite", "cohere"] = "cross_encoder_lite"
    cohere_api_key: str | None = None

    # --- Retrieval defaults ---
    top_k_vector: int = 8
    top_k_keyword: int = 8
    top_k_final: int = 5
    chunk_size: int = 900      # characters
    chunk_overlap: int = 150   # characters

    # --- Generation / abstention ---
    abstain_threshold: float = 0.12       # min top reranked score required to answer
    min_context_coverage: float = 0.25    # min fraction of query terms covered by context

    # --- Cost model (USD per 1K tokens) for the cost estimator ---
    cost_prompt_per_1k: float = 0.00015
    cost_completion_per_1k: float = 0.0006
    cost_embedding_per_1k: float = 0.00002
    cost_rerank_per_1k: float = 0.00010


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
