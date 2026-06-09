"""All HTTP routes: query, ingestion, traces, datasets, eval runs, and stats."""
from __future__ import annotations

import os
import tempfile

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.agents.graph import run_pipeline
from app.api.schemas import (
    CreateDatasetRequest,
    IngestTextRequest,
    IngestWebRequest,
    QueryRequest,
    RunDatasetRequest,
)
from app.db.models import (
    Chunk,
    Document,
    EvalDataset,
    EvalItem,
    EvalRun,
    Trace,
    get_session,
)
from app.eval.runner import run_dataset
from app.ingestion import pipeline
from app.ingestion.loaders import load_file
from app.retrieval.keyword import get_keyword_index, rebuild_keyword_index
from app.retrieval.vector_store import get_vector_store

router = APIRouter()


# ---------------- Query ----------------
@router.post("/query")
def query(req: QueryRequest, db: Session = Depends(get_session)):
    if not req.query.strip():
        raise HTTPException(400, "query is required")
    trace_dict = run_pipeline(req.query)
    row = Trace(
        query=trace_dict["query"],
        answer=trace_dict["answer"],
        abstained=1 if trace_dict["abstained"] else 0,
        routed_domain=trace_dict["routed_domain"],
        steps=trace_dict["steps"],
        citations=trace_dict["citations"],
        latency=trace_dict["latency"],
        tokens=trace_dict["tokens"],
        cost_usd=trace_dict["cost_usd"],
        eval_scores=trace_dict["eval_scores"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    trace_dict["trace_id"] = row.id
    trace_dict["created_at"] = row.created_at.isoformat()
    return trace_dict


# ---------------- Ingestion ----------------
def _reindex(db: Session):
    rebuild_keyword_index(db)


@router.post("/ingest/text")
def ingest_text(req: IngestTextRequest, db: Session = Depends(get_session)):
    res = pipeline.ingest_text(db, req.text, req.title, req.source_type, req.domain)
    _reindex(db)
    return res


@router.post("/ingest/web")
def ingest_web(req: IngestWebRequest, db: Session = Depends(get_session)):
    res = pipeline.ingest_web(db, req.url, req.domain)
    _reindex(db)
    return res


@router.post("/ingest/file")
async def ingest_file(file: UploadFile = File(...), db: Session = Depends(get_session)):
    suffix = os.path.splitext(file.filename or "upload")[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name
    try:
        res = pipeline.ingest_file(db, tmp_path)
        # use original filename as title
        doc = db.get(Document, res["document_id"])
        if doc and file.filename:
            doc.title = file.filename
            db.commit()
        _reindex(db)
        return res
    finally:
        os.unlink(tmp_path)


# ---------------- Corpus ----------------
@router.get("/documents")
def list_documents(db: Session = Depends(get_session)):
    docs = db.query(Document).order_by(desc(Document.created_at)).all()
    return [
        {
            "id": d.id,
            "title": d.title,
            "domain": d.domain,
            "source_type": d.source_type,
            "source_uri": d.source_uri,
            "language": d.language,
            "chunks": len(d.chunks),
            "created_at": d.created_at.isoformat(),
        }
        for d in docs
    ]


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str, db: Session = Depends(get_session)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "not found")
    db.delete(doc)
    db.commit()
    # rebuild indexes (memory vector store + bm25) from remaining chunks
    from app.retrieval.vector_store import MemoryVectorStore, rebuild_memory_index_from_db

    store = get_vector_store()
    if isinstance(store, MemoryVectorStore):
        store.clear()
        rebuild_memory_index_from_db(db)
    rebuild_keyword_index(db)
    return {"ok": True}


# ---------------- Traces ----------------
@router.get("/traces")
def list_traces(limit: int = 50, db: Session = Depends(get_session)):
    rows = db.query(Trace).order_by(desc(Trace.created_at)).limit(limit).all()
    return [
        {
            "trace_id": t.id,
            "query": t.query,
            "routed_domain": t.routed_domain,
            "abstained": bool(t.abstained),
            "latency_ms": t.latency.get("total_ms", 0),
            "cost_usd": t.cost_usd,
            "tokens": t.tokens.get("total", 0),
            "eval_scores": t.eval_scores,
            "created_at": t.created_at.isoformat(),
        }
        for t in rows
    ]


@router.get("/traces/{trace_id}")
def get_trace(trace_id: str, db: Session = Depends(get_session)):
    t = db.get(Trace, trace_id)
    if not t:
        raise HTTPException(404, "not found")
    return {
        "trace_id": t.id,
        "query": t.query,
        "answer": t.answer,
        "abstained": bool(t.abstained),
        "routed_domain": t.routed_domain,
        "steps": t.steps,
        "citations": t.citations,
        "latency": t.latency,
        "tokens": t.tokens,
        "cost_usd": t.cost_usd,
        "eval_scores": t.eval_scores,
        "created_at": t.created_at.isoformat(),
    }


# ---------------- Datasets ----------------
@router.post("/datasets")
def create_dataset(req: CreateDatasetRequest, db: Session = Depends(get_session)):
    ds = EvalDataset(name=req.name)
    db.add(ds)
    db.flush()
    for it in req.items:
        db.add(EvalItem(
            dataset_id=ds.id,
            question=it.question,
            expected_answer=it.expected_answer,
            relevant_refs=it.relevant_refs,
        ))
    db.commit()
    db.refresh(ds)
    return {"dataset_id": ds.id, "name": ds.name, "items": len(req.items)}


@router.get("/datasets")
def list_datasets(db: Session = Depends(get_session)):
    out = []
    for ds in db.query(EvalDataset).order_by(desc(EvalDataset.created_at)).all():
        n = db.query(EvalItem).filter(EvalItem.dataset_id == ds.id).count()
        runs = db.query(EvalRun).filter(EvalRun.dataset_id == ds.id).count()
        out.append({"id": ds.id, "name": ds.name, "items": n, "runs": runs, "created_at": ds.created_at.isoformat()})
    return out


@router.post("/datasets/{dataset_id}/run")
def run_eval(dataset_id: str, req: RunDatasetRequest, db: Session = Depends(get_session)):
    try:
        return run_dataset(db, dataset_id, req.label)
    except ValueError as e:
        raise HTTPException(404, str(e))


@router.get("/datasets/{dataset_id}/runs")
def list_runs(dataset_id: str, db: Session = Depends(get_session)):
    runs = db.query(EvalRun).filter(EvalRun.dataset_id == dataset_id).order_by(desc(EvalRun.created_at)).all()
    return [
        {"run_id": r.id, "label": r.label, "metrics": r.metrics, "created_at": r.created_at.isoformat()}
        for r in runs
    ]


@router.get("/runs/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_session)):
    r = db.get(EvalRun, run_id)
    if not r:
        raise HTTPException(404, "not found")
    return {"run_id": r.id, "label": r.label, "metrics": r.metrics, "results": r.results, "created_at": r.created_at.isoformat()}


# ---------------- Stats (dashboard header) ----------------
@router.get("/stats")
def stats(db: Session = Depends(get_session)):
    n_docs = db.query(Document).count()
    n_chunks = db.query(Chunk).count()
    n_traces = db.query(Trace).count()
    recent = db.query(Trace).order_by(desc(Trace.created_at)).limit(50).all()
    avg_latency = round(sum(t.latency.get("total_ms", 0) for t in recent) / len(recent), 2) if recent else 0.0
    total_cost = round(sum(t.cost_usd for t in db.query(Trace).all()), 6)
    abstain = round(sum(1 for t in recent if t.abstained) / len(recent), 3) if recent else 0.0
    return {
        "documents": n_docs,
        "chunks": n_chunks,
        "queries": n_traces,
        "vector_count": get_vector_store().count(),
        "keyword_count": get_keyword_index().count(),
        "avg_latency_ms": avg_latency,
        "total_cost_usd": total_cost,
        "recent_abstention_rate": abstain,
    }
