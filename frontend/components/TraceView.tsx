"use client";
import React from "react";
import { Badge, Card, MetricRow, domainTone } from "./ui";
import type { Trace, SlimChunk } from "@/lib/api";

function ChunkRow({ c, rank }: { c: SlimChunk; rank: number }) {
  return (
    <div className="border border-border rounded-lg p-3 bg-panel2">
      <div className="flex items-center justify-between gap-2 mb-1.5 flex-wrap">
        <div className="flex items-center gap-2 min-w-0">
          <span className="text-xs font-mono text-muted">#{rank}</span>
          <span className="text-sm text-ink truncate">{c.title || c.source_uri}</span>
          {c.section && <span className="text-xs text-muted truncate">§{c.section}</span>}
          {c.symbol && <Badge tone="accent">{c.symbol}</Badge>}
          {c.domain && <Badge tone={domainTone(c.domain)}>{c.domain}</Badge>}
        </div>
      </div>
      <p className="text-xs text-muted leading-relaxed whitespace-pre-wrap line-clamp-3">{c.snippet}</p>
      <div className="flex gap-3 mt-2 text-[11px] font-mono text-muted flex-wrap">
        <span>vec {c.vector_score.toFixed(3)}</span>
        <span>bm25 {c.keyword_score.toFixed(3)}</span>
        <span>fused {c.fused_score.toFixed(4)}</span>
        <span className="text-accent">rerank {c.rerank_score.toFixed(3)}</span>
      </div>
    </div>
  );
}

export default function TraceView({ trace }: { trace: Trace }) {
  const router = trace.steps.find((s) => s.node === "router");
  const planner = trace.steps.find((s) => s.node === "planner");
  const retrieve = trace.steps.find((s) => s.node === "retrieve_rerank");
  const lat = trace.latency || {};
  const ev = trace.eval_scores;

  return (
    <div className="space-y-5">
      {/* Answer */}
      <Card className="p-5">
        <div className="flex items-center justify-between mb-2 flex-wrap gap-2">
          <h3 className="text-sm uppercase tracking-wide text-muted">Answer</h3>
          <div className="flex gap-2">
            {trace.abstained ? <Badge tone="warn">abstained</Badge> : <Badge tone="good">answered</Badge>}
            <Badge tone={domainTone(trace.routed_domain)}>routed → {trace.routed_domain}</Badge>
          </div>
        </div>
        <p className="text-ink whitespace-pre-wrap leading-relaxed">{trace.answer}</p>
        {trace.citations?.length > 0 && (
          <div className="mt-4 space-y-2">
            <div className="text-xs uppercase tracking-wide text-muted">Citations</div>
            {trace.citations.map((c) => (
              <div key={c.n} className="flex gap-2 text-xs">
                <span className="text-accent font-mono shrink-0">[{c.n}]</span>
                <span className="text-muted">
                  <span className="text-ink">{c.title}</span>
                  {c.section && ` · §${c.section}`}
                  {c.symbol && ` · ${c.symbol}`} — {c.snippet}
                </span>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Pipeline steps */}
      <div className="grid md:grid-cols-3 gap-4">
        <Card className="p-4">
          <div className="text-xs uppercase tracking-wide text-muted mb-2">1 · Router</div>
          {router && (
            <>
              <Badge tone={domainTone(router.domain)}>{router.domain}</Badge>
              <div className="text-xs text-muted mt-2">conf {router.confidence} · {router.method}</div>
              <div className="text-xs text-muted mt-1">{router.rationale}</div>
            </>
          )}
        </Card>
        <Card className="p-4">
          <div className="text-xs uppercase tracking-wide text-muted mb-2">2 · Planner</div>
          {planner && (
            <>
              <Badge tone={planner.is_complex ? "warn" : "muted"}>
                {planner.is_complex ? "multi-step" : "single-step"}
              </Badge>
              <ul className="text-xs text-muted mt-2 space-y-1 list-disc list-inside">
                {planner.subqueries?.map((s: string, i: number) => <li key={i}>{s}</li>)}
              </ul>
            </>
          )}
        </Card>
        <Card className="p-4">
          <div className="text-xs uppercase tracking-wide text-muted mb-2">3 · Retrieve + Rerank</div>
          {retrieve && (
            <div className="text-xs text-muted space-y-1">
              <div>sub-queries: <span className="text-ink">{retrieve.subquery_count}</span></div>
              <div>candidates: <span className="text-ink">{retrieve.candidates_considered}</span></div>
              <div>final context: <span className="text-ink">{retrieve.final_context_size}</span></div>
            </div>
          )}
        </Card>
      </div>

      {/* Reranked context */}
      {trace.final_context && trace.final_context.length > 0 && (
        <Card className="p-5">
          <h3 className="text-sm uppercase tracking-wide text-muted mb-3">Final context (reranked)</h3>
          <div className="space-y-2">
            {trace.final_context.map((c, i) => <ChunkRow key={c.chunk_id} c={c} rank={i + 1} />)}
          </div>
        </Card>
      )}

      {/* Eval + latency + cost */}
      <div className="grid md:grid-cols-3 gap-4">
        <Card className="p-5 md:col-span-1">
          <h3 className="text-sm uppercase tracking-wide text-muted mb-3">Eval (RAG triad)</h3>
          {ev && (
            <>
              <MetricRow label="Context relevance" value={ev.context_relevance} tone="accent" />
              <MetricRow label="Groundedness" value={ev.groundedness} tone="good" />
              <MetricRow label="Answer relevance" value={ev.answer_relevance} tone="accent" />
            </>
          )}
        </Card>
        <Card className="p-5">
          <h3 className="text-sm uppercase tracking-wide text-muted mb-3">Latency (ms)</h3>
          <div className="space-y-1.5 text-sm font-mono">
            {["router_ms", "planner_ms", "retrieval_ms", "generation_ms", "total_ms"].map((k) =>
              lat[k] !== undefined ? (
                <div key={k} className="flex justify-between">
                  <span className="text-muted">{k.replace("_ms", "")}</span>
                  <span className="text-ink">{lat[k].toFixed(2)}</span>
                </div>
              ) : null
            )}
          </div>
        </Card>
        <Card className="p-5">
          <h3 className="text-sm uppercase tracking-wide text-muted mb-3">Tokens & cost</h3>
          <div className="space-y-1.5 text-sm font-mono">
            <div className="flex justify-between"><span className="text-muted">prompt</span><span className="text-ink">{trace.tokens?.prompt ?? 0}</span></div>
            <div className="flex justify-between"><span className="text-muted">completion</span><span className="text-ink">{trace.tokens?.completion ?? 0}</span></div>
            <div className="flex justify-between"><span className="text-muted">embedding</span><span className="text-ink">{trace.tokens?.embedding ?? 0}</span></div>
            <div className="flex justify-between border-t border-border pt-1.5"><span className="text-muted">total</span><span className="text-ink">{trace.tokens?.total ?? 0}</span></div>
            <div className="flex justify-between"><span className="text-muted">cost USD</span><span className="text-accent">${(trace.cost_usd ?? 0).toFixed(6)}</span></div>
          </div>
        </Card>
      </div>
    </div>
  );
}
