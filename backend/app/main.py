"""FastAPI entrypoint for the Agentic RAG platform.

On startup it creates tables, rebuilds the in-memory vector + BM25 indexes from the DB,
and seeds a sample engineering corpus + golden dataset on first run so the dashboard has
data immediately.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.core.config import settings
from app.db.models import SessionLocal, init_db
from app.retrieval.keyword import rebuild_keyword_index
from app.retrieval.vector_store import rebuild_memory_index_from_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        from app.seed import seed_if_empty

        seed_if_empty(db)
        v = rebuild_memory_index_from_db(db)
        k = rebuild_keyword_index(db)
        print(f"[startup] indexes ready — vectors={v}, bm25={k}, backend={settings.vector_backend}/{settings.llm_backend}")
    finally:
        db.close()
    yield


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)

origins = ["*"] if settings.cors_origins.strip() == "*" else [o.strip() for o in settings.cors_origins.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")


@app.get("/health")
def health():
    return {
        "status": "ok",
        "vector_backend": settings.vector_backend,
        "llm_backend": settings.llm_backend,
        "embedding_backend": settings.embedding_backend,
        "reranker_backend": settings.reranker_backend,
    }
