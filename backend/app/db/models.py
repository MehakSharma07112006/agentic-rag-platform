"""SQLAlchemy models for documents, chunks, traces, runs, eval datasets, and metrics.

Works on SQLite (default) or Postgres (set DATABASE_URL). JSON columns store nested
structures (retrieved chunks, planner steps, scores) so a full trace lives in one row.
"""
from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
    sessionmaker,
)

from app.core.config import settings


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> dt.datetime:
    return dt.datetime.utcnow()


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    source_type: Mapped[str] = mapped_column(String(32))  # markdown|pdf|web|code|text
    source_uri: Mapped[str] = mapped_column(Text)         # path/url/repo
    title: Mapped[str] = mapped_column(Text, default="")
    domain: Mapped[str] = mapped_column(String(32), default="docs")  # docs|code|migration|runbook
    language: Mapped[str] = mapped_column(String(32), default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    chunks: Mapped[list["Chunk"]] = relationship(back_populates="document", cascade="all, delete-orphan")


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"))
    ordinal: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[str] = mapped_column(Text)
    # Rich metadata used by the router + citations
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    embedding: Mapped[list] = mapped_column(JSON, default=list)  # stored when vector_backend=memory

    document: Mapped["Document"] = relationship(back_populates="chunks")


class Trace(Base):
    """One full request lifecycle: query -> router -> planner -> retrieve -> rerank -> answer -> eval."""
    __tablename__ = "traces"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    query: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text, default="")
    abstained: Mapped[int] = mapped_column(Integer, default=0)  # 0/1
    routed_domain: Mapped[str] = mapped_column(String(32), default="")
    # Full structured trace (planner steps, candidates, reranked, citations, model calls)
    steps: Mapped[list] = mapped_column(JSON, default=list)
    citations: Mapped[list] = mapped_column(JSON, default=list)
    # Latency breakdown (ms)
    latency: Mapped[dict] = mapped_column(JSON, default=dict)
    # Token + cost breakdown
    tokens: Mapped[dict] = mapped_column(JSON, default=dict)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    # Eval scores (groundedness, answer/context relevance, retrieval metrics)
    eval_scores: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


class EvalDataset(Base):
    __tablename__ = "eval_datasets"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)

    items: Mapped[list["EvalItem"]] = relationship(back_populates="dataset", cascade="all, delete-orphan")


class EvalItem(Base):
    __tablename__ = "eval_items"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("eval_datasets.id"))
    question: Mapped[str] = mapped_column(Text)
    expected_answer: Mapped[str] = mapped_column(Text, default="")
    # ground-truth relevant chunk/document hints (substrings or doc titles) for retrieval metrics
    relevant_refs: Mapped[list] = mapped_column(JSON, default=list)

    dataset: Mapped["EvalDataset"] = relationship(back_populates="items")


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("eval_datasets.id"))
    label: Mapped[str] = mapped_column(String(128), default="")
    # Aggregate metrics across all items
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    # Per-item detail
    results: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


# --- engine / session ---
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def init_db() -> None:
    Base.metadata.create_all(engine)


def get_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
