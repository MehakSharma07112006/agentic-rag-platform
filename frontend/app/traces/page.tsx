"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, type TraceSummary } from "@/lib/api";
import { Card, Badge, domainTone, Spinner } from "@/components/ui";
import PageHeader from "@/components/PageHeader";

export default function TracesPage() {
  const [traces, setTraces] = useState<TraceSummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.traces().then(setTraces).finally(() => setLoading(false));
  }, []);

  return (
    <div className="p-8 max-w-6xl">
      <PageHeader title="Traces" subtitle="Every query records a full lifecycle trace. Click one to inspect routing, planning, retrieval, citations, eval, latency and cost." />
      {loading ? (
        <div className="text-muted flex items-center gap-2"><Spinner /> Loading…</div>
      ) : traces.length === 0 ? (
        <Card className="p-6 text-muted text-sm">No traces yet. Run a query first.</Card>
      ) : (
        <Card className="p-0 overflow-hidden">
          <table className="w-full text-sm">
            <thead className="text-muted text-xs uppercase tracking-wide border-b border-border">
              <tr>
                <th className="text-left font-medium px-4 py-3">Query</th>
                <th className="text-left font-medium px-3 py-3">Domain</th>
                <th className="text-right font-medium px-3 py-3">Ground.</th>
                <th className="text-right font-medium px-3 py-3">Ans.rel</th>
                <th className="text-right font-medium px-3 py-3">Latency</th>
                <th className="text-right font-medium px-3 py-3">Cost</th>
                <th className="text-right font-medium px-4 py-3">When</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {traces.map((t) => (
                <tr key={t.trace_id} className="hover:bg-white/5 transition">
                  <td className="px-4 py-3">
                    <Link href={`/traces/${t.trace_id}`} className="text-ink hover:text-accent" data-testid={`link-trace-${t.trace_id}`}>
                      {t.query}
                    </Link>
                    {t.abstained && <Badge tone="warn">abstain</Badge>}
                  </td>
                  <td className="px-3 py-3"><Badge tone={domainTone(t.routed_domain)}>{t.routed_domain}</Badge></td>
                  <td className="px-3 py-3 text-right font-mono text-good">{t.eval_scores?.groundedness?.toFixed(3)}</td>
                  <td className="px-3 py-3 text-right font-mono text-accent">{t.eval_scores?.answer_relevance?.toFixed(3)}</td>
                  <td className="px-3 py-3 text-right font-mono text-muted">{t.latency_ms.toFixed(0)}ms</td>
                  <td className="px-3 py-3 text-right font-mono text-muted">${t.cost_usd.toFixed(5)}</td>
                  <td className="px-4 py-3 text-right text-xs text-muted">{new Date(t.created_at).toLocaleTimeString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
