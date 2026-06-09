"""Ingestion orchestration: load -> chunk -> embed -> persist (+ index in vector store)."""
from __future__ import annotations

from typing import List

from sqlalchemy.orm import Session

from app.db.models import Chunk, Document
from app.ingestion import loaders
from app.ingestion.chunker import chunk
from app.ingestion.loaders import LoadedSource
from app.retrieval.embeddings import embedder
from app.retrieval.vector_store import get_vector_store


def ingest_source(db: Session, src: LoadedSource, source_uri: str, domain_override: str | None = None) -> dict:
    domain = domain_override or loaders.infer_domain(src)
    doc = Document(
        source_type=src.source_type,
        source_uri=source_uri,
        title=src.title,
        domain=domain,
        language=src.language,
    )
    db.add(doc)
    db.flush()  # get doc.id

    base_meta = {
        "document_id": doc.id,
        "title": src.title,
        "source_type": src.source_type,
        "source_uri": source_uri,
        "domain": domain,
        "language": src.language,
    }
    drafts = chunk(src.content, src.source_type, base_meta)
    embeddings = embedder.embed([d.content for d in drafts]) if drafts else []

    chunks: List[Chunk] = []
    for i, (d, emb) in enumerate(zip(drafts, embeddings)):
        meta = {**d.meta, "ordinal": i}
        c = Chunk(document_id=doc.id, ordinal=i, content=d.content, meta=meta, embedding=emb)
        chunks.append(c)
    db.add_all(chunks)
    db.flush()

    store = get_vector_store()
    store.upsert([(c.id, c.embedding, {**c.meta, "content": c.content}) for c in chunks])

    db.commit()
    return {"document_id": doc.id, "title": src.title, "domain": domain, "chunks": len(chunks)}


def ingest_text(db: Session, text: str, title: str, source_type: str = "text", domain: str | None = None) -> dict:
    src = LoadedSource(content=text, source_type=source_type, title=title)
    return ingest_source(db, src, source_uri=title, domain_override=domain)


def ingest_file(db: Session, path: str, domain: str | None = None) -> dict:
    src = loaders.load_file(path)
    return ingest_source(db, src, source_uri=path, domain_override=domain)


def ingest_web(db: Session, url: str, domain: str | None = None) -> dict:
    src = loaders.load_web(url)
    return ingest_source(db, src, source_uri=url, domain_override=domain)
