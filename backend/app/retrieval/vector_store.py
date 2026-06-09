"""Vector store abstraction: in-memory (default, zero infra) or Qdrant (production).

Both expose upsert() and search(). The memory store rebuilds itself from the DB on
startup so restarts don't lose the index.
"""
from __future__ import annotations

from functools import lru_cache
from typing import List, Tuple

from app.core.config import settings
from app.retrieval.embeddings import cosine

# (chunk_id, embedding, payload)
Record = Tuple[str, List[float], dict]


class MemoryVectorStore:
    def __init__(self) -> None:
        self._records: dict[str, Record] = {}

    def upsert(self, records: List[Record]) -> None:
        for cid, emb, payload in records:
            self._records[cid] = (cid, emb, payload)

    def search(self, query_vec: List[float], top_k: int) -> List[dict]:
        scored = []
        for cid, emb, payload in self._records.values():
            scored.append((cosine(query_vec, emb), cid, payload))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            {"chunk_id": cid, "score": float(score), **payload}
            for score, cid, payload in scored[:top_k]
        ]

    def count(self) -> int:
        return len(self._records)

    def clear(self) -> None:
        self._records.clear()


class QdrantVectorStore:  # pragma: no cover - exercised only when qdrant is configured
    def __init__(self) -> None:
        from qdrant_client import QdrantClient
        from qdrant_client.http import models as qm

        self._qm = qm
        self.client = QdrantClient(url=settings.qdrant_url)
        self.collection = settings.qdrant_collection
        existing = {c.name for c in self.client.get_collections().collections}
        if self.collection not in existing:
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=qm.VectorParams(size=settings.embedding_dim, distance=qm.Distance.COSINE),
            )

    def upsert(self, records: List[Record]) -> None:
        points = [
            self._qm.PointStruct(id=cid, vector=emb, payload=payload)
            for cid, emb, payload in records
        ]
        if points:
            self.client.upsert(collection_name=self.collection, points=points)

    def search(self, query_vec: List[float], top_k: int) -> List[dict]:
        hits = self.client.search(
            collection_name=self.collection, query_vector=query_vec, limit=top_k
        )
        return [{"chunk_id": str(h.id), "score": float(h.score), **(h.payload or {})} for h in hits]

    def count(self) -> int:
        return self.client.count(collection_name=self.collection).count

    def clear(self) -> None:
        self.client.delete_collection(self.collection)


@lru_cache
def get_vector_store():
    if settings.vector_backend == "qdrant":
        try:
            return QdrantVectorStore()
        except Exception:
            pass  # graceful fallback to memory
    return MemoryVectorStore()


def rebuild_memory_index_from_db(session) -> int:
    """Repopulate the in-memory store from persisted chunk embeddings (call on startup)."""
    store = get_vector_store()
    if not isinstance(store, MemoryVectorStore):
        return store.count()
    from app.db.models import Chunk

    chunks = session.query(Chunk).all()
    store.upsert([(c.id, c.embedding, {**c.meta, "content": c.content}) for c in chunks])
    return store.count()
