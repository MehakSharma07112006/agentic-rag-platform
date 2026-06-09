# Architecture

## Request lifecycle

```
User query
   │
   ▼
FastAPI  POST /api/query
   │
   ▼
┌─────────────────────────────────────────────────────────────┐
│ Agentic orchestrator  (app/agents/graph.py)                  │
│                                                              │
│  1. Router      → classify domain (code/docs/migration/      │
│                   runbook/web) + confidence + rationale       │
│  2. Planner     → simple? one sub-query : decompose into 2-4  │
│  3. Retrieve    → for each sub-query:                         │
│       • vector search  (embeddings + cosine / Qdrant)         │
│       • BM25 keyword search                                   │
│       • Reciprocal Rank Fusion merge                          │
│       • rerank (lite cross-encoder / Cohere)                  │
│     → fuse evidence across sub-queries, keep top-k            │
│  4. Answer      → grounded generation from context only,      │
│                   numbered [n] citations, abstain if weak     │
│  5. Evaluate    → RAG triad (context relevance, groundedness, │
│                   answer relevance), reference-free           │
└─────────────────────────────────────────────────────────────┘
   │
   ▼
Trace store (Postgres / SQLite)  ← full lifecycle: steps, candidates,
   │                                reranked, citations, latency, tokens, cost, eval
   ▼
Next.js dashboard  (Overview / Query / Traces / Evaluation / Corpus)
```

## Where RAG sits vs. where "agentic" starts

- **RAG core** = ingestion → embed/index → **retrieve** → **augment** the prompt with retrieved
  context → **generate** a grounded answer with citations. (`ingestion/`, `retrieval/`, `agents/answerer.py`)
- **Agentic layer** = the orchestration *around* the RAG core: the **router** picks the source,
  the **planner** decides whether to split the query, retrieval may run **multiple times**, and the
  **evaluator** scores every run. (`agents/router.py`, `agents/planner.py`, `agents/graph.py`)

A plain RAG app is `query → retrieve → answer`. This platform is
`query → router → planner → retrieve×N → rerank → answer → evaluate`, with the full trace recorded.

## Modules (backend/app)

| Module           | Responsibility                                                              |
| ---------------- | --------------------------------------------------------------------------- |
| `ingestion/`     | Loaders (md/pdf/web/code/text) + structure-aware chunking + metadata        |
| `retrieval/`     | Embeddings, vector store, BM25, RRF hybrid merge, reranker                  |
| `agents/`        | LLM client, router, planner, grounded answerer, LangGraph orchestrator      |
| `eval/`          | RAG triad + ranking metrics (Hit@K, MRR, MAP, NDCG); golden-dataset runner  |
| `observability/` | Per-request cost model; latency captured per node in the graph              |
| `db/`            | SQLAlchemy models (documents, chunks, traces, datasets, runs)               |
| `api/`           | FastAPI routes + Pydantic schemas                                           |

## Pluggable backends (graceful fallback)

Every heavy dependency is optional and degrades gracefully, so the platform runs with zero infra
and scales to the production stack by flipping env vars.

| Concern    | Default (no key/infra)        | Production option            | Env var            |
| ---------- | ----------------------------- | ---------------------------- | ------------------ |
| Database   | SQLite                        | Postgres                     | `DATABASE_URL`     |
| Vectors    | in-memory cosine              | Qdrant                       | `VECTOR_BACKEND`   |
| Embeddings | deterministic hashing trick   | OpenAI embeddings            | `EMBEDDING_BACKEND`|
| LLM        | grounded extractive stub      | OpenAI chat completion       | `LLM_BACKEND`      |
| Reranker   | lite cross-encoder heuristic  | Cohere reranker              | `RERANKER_BACKEND` |
| Graph      | pure-Python orchestrator      | LangGraph wrapper            | (auto if installed)|

## Metrics

- **RAG triad** (reference-free, computed on every live query): context relevance, groundedness,
  answer relevance.
- **Retrieval ranking** (needs golden `relevant_refs`): Hit@K, MRR, MAP, NDCG@K.
- **Operational**: latency per node (router/planner/retrieval/generation/total), prompt/completion/
  embedding tokens, per-request USD cost, abstention rate.
