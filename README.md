# Agentic RAG — Evaluation & Observability Platform

A full-stack platform for engineering docs and codebases that ingests multiple sources, **routes**
queries to the right knowledge domain, **plans** multi-step retrieval when needed, performs **hybrid
retrieval** (vector + BM25) with **reranking**, generates **grounded answers with citations** (and
abstains when evidence is weak), and exposes **traces** plus **evaluation dashboards** for retrieval
quality, groundedness, latency and cost.

> This is an **AI systems platform**, not a chatbot wrapper. The agentic layer (routing, planning,
> multi-step retrieval, observable execution, automated evaluation) is what makes it production-shaped.

**Stack:** Next.js + TypeScript + Tailwind (frontend) · FastAPI + Python (backend) · LangGraph-style
orchestration · vector store (in-memory / Qdrant) + BM25 · SQLite / Postgres · pluggable LLM
(stub / OpenAI).

---

## Quick start (zero setup — runs with no API key or external services)

The platform ships with sensible defaults: **SQLite + in-memory vectors + a grounded extractive
stub LLM**. It seeds a sample engineering corpus and a golden eval dataset on first run.

### Option A — Docker (one command)

```bash
docker compose up --build
# Frontend → http://localhost:3000     API docs → http://localhost:8000/docs
```

### Option B — local dev

```bash
./run_dev.sh
# or run the two services manually:

# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# frontend (new terminal)
cd frontend
npm install
NEXT_PUBLIC_API_BASE=http://localhost:8000 npm run dev
```

Open **http://localhost:3000**. Try the seeded example:
> *"What breaks if we migrate from API v1 to v2 and which files need changes?"*
and watch routing → planning → retrieval → reranking → citations → eval in the trace.

---

## Use a real LLM

```bash
# backend/.env
LLM_BACKEND=openai
OPENAI_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini
# optional: real embeddings
EMBEDDING_BACKEND=openai
```

The router, planner and answerer automatically use the LLM when configured, and fall back to the
local engines if a call fails — so the app never breaks.

## Scale to the production stack

Uncomment the `postgres` and `qdrant` services in `docker-compose.yml` and set:

```bash
DATABASE_URL=postgresql+psycopg://rag:rag@postgres:5432/ragdb
VECTOR_BACKEND=qdrant
QDRANT_URL=http://qdrant:6333
RERANKER_BACKEND=cohere     # + COHERE_API_KEY
```

Install the optional deps (uncomment them in `backend/requirements.txt`). No code changes needed.

---

## Features

- **Ingestion** — markdown / PDF / web / code / raw text; structure-aware chunking (headings, code
  symbols); rich metadata (source, section, symbol, domain, language).
- **Hybrid retrieval** — dense vector + BM25 keyword, fused with Reciprocal Rank Fusion, then reranked.
- **Router** — classifies queries into `docs / code / migration / runbook / web` with confidence + rationale.
- **Planner** — decomposes complex questions into 2–4 sub-queries; simple questions stay single-step.
- **Grounded answers** — answers only from retrieved context, numbered `[n]` citations, **abstains**
  when the top reranked score is below threshold.
- **Observability** — every query stores a full trace: router decision, planner steps, retrieval
  candidates with per-stage scores (vector/BM25/fused/rerank), final context, citations, latency
  breakdown, token usage and USD cost.
- **Evaluation** — RAG triad (context relevance, groundedness, answer relevance) per query;
  golden-dataset runner computing Hit@K, MRR, MAP, NDCG plus abstention/latency/cost, with
  **run-to-run comparison** to catch regressions.

## Dashboard pages

| Page          | What it shows                                                                 |
| ------------- | ----------------------------------------------------------------------------- |
| **Overview**  | Corpus/index stats, recent traces, headline latency & cost                    |
| **Query**     | Ask a question; see answer + citations + the full trace inline                |
| **Traces**    | Table of every query; click into a complete lifecycle trace                   |
| **Evaluation**| Run golden datasets; RAG triad + ranking metrics; compare runs                |
| **Corpus**    | Ingest text/code/markdown/URLs; browse & delete documents                     |

## API (selected)

| Method | Path                          | Description                          |
| ------ | ----------------------------- | ------------------------------------ |
| POST   | `/api/query`                  | Run the full agentic pipeline        |
| POST   | `/api/ingest/text`            | Ingest pasted text/code/markdown     |
| POST   | `/api/ingest/web`             | Fetch + ingest a URL                 |
| POST   | `/api/ingest/file`            | Upload a file (md/pdf/code/text)     |
| GET    | `/api/traces` · `/api/traces/{id}` | List / inspect traces           |
| GET    | `/api/documents`              | List corpus documents                |
| POST   | `/api/datasets` · `/api/datasets/{id}/run` | Create / run eval datasets |
| GET    | `/api/stats`                  | Dashboard headline stats             |

Interactive API docs at `http://localhost:8000/docs`.

## Project structure

```
agentic-rag-platform/
  backend/
    app/
      api/            FastAPI routes + schemas
      ingestion/      loaders, structure-aware chunker, pipeline
      retrieval/      embeddings, vector store, BM25, RRF hybrid, reranker
      agents/         llm client, router, planner, answerer, graph orchestrator
      eval/           RAG triad + ranking metrics, golden-dataset runner
      observability/  per-request cost model
      db/             SQLAlchemy models + session
      seed.py         sample corpus + golden dataset
      main.py         FastAPI app (startup: init db, rebuild indexes, seed)
  frontend/           Next.js + TS + Tailwind dashboard (5 pages)
  datasets/           golden eval dataset (JSON)
  docs/               architecture.md
  docker-compose.yml  one-command full stack
  run_dev.sh          local dev launcher
```

See [`docs/architecture.md`](docs/architecture.md) for the full design and where RAG ends and the
agentic layer begins.

## Resume bullet

> Built an agentic RAG platform for engineering docs and codebases with hybrid retrieval (vector +
> BM25 + reranking), query routing, multi-step planning, grounded answer generation with citations,
> trace-based observability, and automated evaluation of retrieval quality (Hit@K/MRR/MAP/NDCG),
> faithfulness, latency and token cost — FastAPI + LangGraph backend, Next.js dashboard, pluggable
> Qdrant/Postgres/OpenAI backends with graceful local fallbacks.
