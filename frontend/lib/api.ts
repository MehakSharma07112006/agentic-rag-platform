// Typed API client for the Agentic RAG backend. Same-origin /api (proxied by next.config.js).

export interface Citation {
  n: number;
  chunk_id: string;
  title: string;
  section: string;
  symbol: string;
  source_uri: string;
  domain: string;
  rerank_score: number;
  snippet: string;
}

export interface SlimChunk {
  chunk_id: string;
  title: string;
  section: string;
  symbol: string;
  domain: string;
  source_uri: string;
  score: number;
  vector_score: number;
  keyword_score: number;
  fused_score: number;
  rerank_score: number;
  snippet: string;
}

export interface TraceStep {
  node: string;
  [k: string]: any;
}

export interface EvalScores {
  context_relevance: number;
  groundedness: number;
  answer_relevance: number;
  abstained: boolean;
}

export interface Trace {
  trace_id?: string;
  query: string;
  answer: string;
  abstained: boolean;
  routed_domain: string;
  steps: TraceStep[];
  citations: Citation[];
  latency: Record<string, number>;
  tokens: Record<string, number>;
  cost_usd: number;
  eval_scores: EvalScores;
  final_context?: SlimChunk[];
  created_at?: string;
}

export interface TraceSummary {
  trace_id: string;
  query: string;
  routed_domain: string;
  abstained: boolean;
  latency_ms: number;
  cost_usd: number;
  tokens: number;
  eval_scores: EvalScores;
  created_at: string;
}

export interface DocItem {
  id: string;
  title: string;
  domain: string;
  source_type: string;
  source_uri: string;
  language: string;
  chunks: number;
  created_at: string;
}

export interface Stats {
  documents: number;
  chunks: number;
  queries: number;
  vector_count: number;
  keyword_count: number;
  avg_latency_ms: number;
  total_cost_usd: number;
  recent_abstention_rate: number;
}

export interface Dataset {
  id: string;
  name: string;
  items: number;
  runs: number;
  created_at: string;
}

export interface EvalRunSummary {
  run_id: string;
  label: string;
  metrics: Record<string, number>;
  created_at: string;
}

async function req<T>(path: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json();
}

export const api = {
  stats: () => req<Stats>("/stats"),
  query: (query: string) => req<Trace>("/query", { method: "POST", body: JSON.stringify({ query }) }),
  traces: () => req<TraceSummary[]>("/traces"),
  trace: (id: string) => req<Trace>(`/traces/${id}`),
  documents: () => req<DocItem[]>("/documents"),
  deleteDoc: (id: string) => req(`/documents/${id}`, { method: "DELETE" }),
  ingestText: (body: { text: string; title: string; source_type: string; domain?: string }) =>
    req("/ingest/text", { method: "POST", body: JSON.stringify(body) }),
  ingestWeb: (body: { url: string; domain?: string }) =>
    req("/ingest/web", { method: "POST", body: JSON.stringify(body) }),
  datasets: () => req<Dataset[]>("/datasets"),
  runDataset: (id: string, label?: string) =>
    req<{ run_id: string; metrics: Record<string, number>; results: any[] }>(`/datasets/${id}/run`, {
      method: "POST",
      body: JSON.stringify({ label }),
    }),
  runs: (datasetId: string) => req<EvalRunSummary[]>(`/datasets/${datasetId}/runs`),
};
