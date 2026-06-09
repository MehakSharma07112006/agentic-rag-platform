"use client";
import { useEffect, useState } from "react";
import { api, type Dataset, type EvalRunSummary } from "@/lib/api";
import { Card, Badge, MetricRow, Spinner } from "@/components/ui";
import PageHeader from "@/components/PageHeader";

const RETRIEVAL_KEYS = ["avg_hit@5", "avg_mrr", "avg_map", "avg_ndcg@5"];
const TRIAD_KEYS = ["avg_context_relevance", "avg_groundedness", "avg_answer_relevance"];

export default function EvaluationPage() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selected, setSelected] = useState<string>("");
  const [runs, setRuns] = useState<EvalRunSummary[]>([]);
  const [running, setRunning] = useState(false);
  const [loading, setLoading] = useState(true);

  async function loadRuns(id: string) {
    setRuns(await api.runs(id));
  }

  useEffect(() => {
    api.datasets().then((d) => {
      setDatasets(d);
      if (d[0]) {
        setSelected(d[0].id);
        loadRuns(d[0].id);
      }
    }).finally(() => setLoading(false));
  }, []);

  async function runEval() {
    if (!selected) return;
    setRunning(true);
    try {
      await api.runDataset(selected, `run-${runs.length + 1}`);
      await loadRuns(selected);
    } finally {
      setRunning(false);
    }
  }

  const latest = runs[0];
  const previous = runs[1];

  function delta(key: string): React.ReactNode {
    if (!latest || !previous) return null;
    const d = (latest.metrics[key] ?? 0) - (previous.metrics[key] ?? 0);
    if (Math.abs(d) < 0.0005) return <span className="text-muted text-xs">±0</span>;
    return <span className={`text-xs ${d > 0 ? "text-good" : "text-bad"}`}>{d > 0 ? "▲" : "▼"} {Math.abs(d).toFixed(3)}</span>;
  }

  return (
    <div className="p-8 max-w-5xl">
      <PageHeader
        title="Evaluation"
        subtitle="Run a golden dataset through the pipeline and track the RAG triad, retrieval ranking metrics (Hit@K, MRR, MAP, NDCG), abstention, latency and cost. Compare runs to catch regressions."
        action={
          <button
            data-testid="button-run-eval"
            onClick={runEval}
            disabled={running || !selected}
            className="bg-accent text-bg font-medium rounded-lg px-4 py-2 disabled:opacity-40 hover:opacity-90 transition flex items-center gap-2"
          >
            {running ? <><Spinner /> Running…</> : "Run evaluation"}
          </button>
        }
      />

      {loading ? (
        <div className="text-muted flex items-center gap-2"><Spinner /> Loading…</div>
      ) : (
        <>
          <Card className="p-4 mb-5 flex items-center gap-3 flex-wrap">
            <span className="text-sm text-muted">Dataset</span>
            <select
              value={selected}
              onChange={(e) => { setSelected(e.target.value); loadRuns(e.target.value); }}
              className="bg-panel2 border border-border rounded-lg px-3 py-1.5 text-ink text-sm outline-none"
              data-testid="select-dataset"
            >
              {datasets.map((d) => <option key={d.id} value={d.id}>{d.name} ({d.items} items)</option>)}
            </select>
            <span className="text-xs text-muted">{runs.length} run(s)</span>
          </Card>

          {!latest ? (
            <Card className="p-6 text-muted text-sm">No runs yet. Click “Run evaluation”.</Card>
          ) : (
            <>
              <div className="grid md:grid-cols-2 gap-4 mb-5">
                <Card className="p-5">
                  <h3 className="text-sm uppercase tracking-wide text-muted mb-3">RAG triad <span className="text-xs">(latest: {latest.label})</span></h3>
                  {TRIAD_KEYS.map((k) => (
                    <div key={k} className="flex items-center gap-2">
                      <div className="flex-1"><MetricRow label={k.replace("avg_", "").replace(/_/g, " ")} value={latest.metrics[k] ?? 0} tone="good" /></div>
                      <div className="w-12 text-right">{delta(k)}</div>
                    </div>
                  ))}
                </Card>
                <Card className="p-5">
                  <h3 className="text-sm uppercase tracking-wide text-muted mb-3">Retrieval ranking</h3>
                  {RETRIEVAL_KEYS.map((k) => (
                    <div key={k} className="flex items-center gap-2">
                      <div className="flex-1"><MetricRow label={k.replace("avg_", "").toUpperCase()} value={latest.metrics[k] ?? 0} tone="accent" /></div>
                      <div className="w-12 text-right">{delta(k)}</div>
                    </div>
                  ))}
                </Card>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-5">
                <Card className="p-4"><div className="text-xs text-muted uppercase">Abstention</div><div className="text-xl font-semibold mt-1">{((latest.metrics["abstention_rate"] ?? 0) * 100).toFixed(0)}%</div></Card>
                <Card className="p-4"><div className="text-xs text-muted uppercase">Avg latency</div><div className="text-xl font-semibold mt-1">{(latest.metrics["avg_latency_ms"] ?? 0).toFixed(1)}ms</div></Card>
                <Card className="p-4"><div className="text-xs text-muted uppercase">Avg cost</div><div className="text-xl font-semibold mt-1">${(latest.metrics["avg_cost_usd"] ?? 0).toFixed(6)}</div></Card>
                <Card className="p-4"><div className="text-xs text-muted uppercase">Items</div><div className="text-xl font-semibold mt-1">{latest.metrics["items"] ?? 0}</div></Card>
              </div>

              <Card className="p-0 overflow-hidden">
                <div className="px-4 py-3 border-b border-border text-sm uppercase tracking-wide text-muted">Run history</div>
                <table className="w-full text-sm">
                  <thead className="text-muted text-xs uppercase border-b border-border">
                    <tr>
                      <th className="text-left font-medium px-4 py-2">Run</th>
                      <th className="text-right font-medium px-3 py-2">Ground.</th>
                      <th className="text-right font-medium px-3 py-2">MRR</th>
                      <th className="text-right font-medium px-3 py-2">NDCG@5</th>
                      <th className="text-right font-medium px-3 py-2">Abstain</th>
                      <th className="text-right font-medium px-4 py-2">When</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border font-mono">
                    {runs.map((r) => (
                      <tr key={r.run_id} className="hover:bg-white/5">
                        <td className="px-4 py-2 font-sans text-ink">{r.label}</td>
                        <td className="px-3 py-2 text-right text-good">{(r.metrics["avg_groundedness"] ?? 0).toFixed(3)}</td>
                        <td className="px-3 py-2 text-right text-accent">{(r.metrics["avg_mrr"] ?? 0).toFixed(3)}</td>
                        <td className="px-3 py-2 text-right text-accent">{(r.metrics["avg_ndcg@5"] ?? 0).toFixed(3)}</td>
                        <td className="px-3 py-2 text-right text-warn">{((r.metrics["abstention_rate"] ?? 0) * 100).toFixed(0)}%</td>
                        <td className="px-4 py-2 text-right font-sans text-xs text-muted">{new Date(r.created_at).toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            </>
          )}
        </>
      )}
    </div>
  );
}
