"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, type Stats, type TraceSummary } from "@/lib/api";
import { Card, Stat, Badge, domainTone, Spinner } from "@/components/ui";
import PageHeader from "@/components/PageHeader";

export default function Overview() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [traces, setTraces] = useState<TraceSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.stats(), api.traces()])
      .then(([s, t]) => {
        setStats(s);
        setTraces(t.slice(0, 8));
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="p-8 max-w-6xl">
      <PageHeader
        title="Platform Overview"
        subtitle="An agentic RAG platform with hybrid retrieval, query routing, multi-step planning, grounded answers, trace-based observability, and automated evaluation of retrieval quality, faithfulness, latency and token cost."
      />

      {loading || !stats ? (
        <div className="text-muted flex items-center gap-2"><Spinner /> Loading…</div>
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <Stat label="Documents" value={stats.documents} sub={`${stats.chunks} chunks indexed`} />
            <Stat label="Queries run" value={stats.queries} sub={`${(stats.recent_abstention_rate * 100).toFixed(0)}% recent abstain`} />
            <Stat label="Avg latency" value={`${stats.avg_latency_ms.toFixed(1)} ms`} sub="last 50 queries" />
            <Stat label="Total cost" value={`$${stats.total_cost_usd.toFixed(5)}`} sub="all queries" />
          </div>

          <div className="grid md:grid-cols-3 gap-4 mb-6">
            <Stat label="Vector index" value={stats.vector_count} sub="embeddings in store" />
            <Stat label="Keyword index" value={stats.keyword_count} sub="BM25 documents" />
            <Card className="p-4 flex flex-col justify-center">
              <Link href="/query" data-testid="cta-query" className="bg-accent text-bg font-medium text-center rounded-lg py-2.5 hover:opacity-90 transition">
                Ask a question →
              </Link>
            </Card>
          </div>

          <Card className="p-5">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm uppercase tracking-wide text-muted">Recent traces</h3>
              <Link href="/traces" className="text-xs text-accent">view all</Link>
            </div>
            {traces.length === 0 ? (
              <p className="text-sm text-muted">No queries yet. Head to the Query page to run one.</p>
            ) : (
              <div className="divide-y divide-border">
                {traces.map((t) => (
                  <Link
                    key={t.trace_id}
                    href={`/traces/${t.trace_id}`}
                    className="flex items-center gap-3 py-2.5 hover:bg-white/5 px-2 -mx-2 rounded transition"
                  >
                    <Badge tone={domainTone(t.routed_domain)}>{t.routed_domain}</Badge>
                    <span className="flex-1 text-sm text-ink truncate">{t.query}</span>
                    {t.abstained && <Badge tone="warn">abstain</Badge>}
                    <span className="text-xs font-mono text-muted">{t.latency_ms.toFixed(0)}ms</span>
                    <span className="text-xs font-mono text-muted">g{t.eval_scores?.groundedness?.toFixed(2)}</span>
                  </Link>
                ))}
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
