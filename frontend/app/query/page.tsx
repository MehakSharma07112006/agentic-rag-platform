"use client";
import { useState } from "react";
import { api, type Trace } from "@/lib/api";
import { Card, Spinner } from "@/components/ui";
import PageHeader from "@/components/PageHeader";
import TraceView from "@/components/TraceView";

const EXAMPLES = [
  "What breaks if we migrate from API v1 to v2 and which files need changes?",
  "How do I authenticate requests to the Payments API?",
  "How do I create a charge in code with idempotency?",
  "What should on-call do when there is a high error rate on charges?",
];

export default function QueryPage() {
  const [q, setQ] = useState("");
  const [trace, setTrace] = useState<Trace | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");

  async function run(query: string) {
    if (!query.trim()) return;
    setLoading(true);
    setErr("");
    setTrace(null);
    try {
      setTrace(await api.query(query));
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="p-8 max-w-5xl">
      <PageHeader
        title="Query"
        subtitle="Ask a question against the indexed engineering corpus. The full agentic pipeline runs and the trace is captured."
      />

      <Card className="p-4 mb-5">
        <textarea
          data-testid="input-query"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) run(q);
          }}
          placeholder="Ask anything about the codebase or docs…  (⌘/Ctrl + Enter to run)"
          rows={3}
          className="w-full bg-panel2 border border-border rounded-lg p-3 text-ink placeholder:text-muted/60 outline-none focus:border-accent resize-none"
        />
        <div className="flex items-center justify-between mt-3 gap-3 flex-wrap">
          <div className="flex gap-2 flex-wrap">
            {EXAMPLES.map((ex) => (
              <button
                key={ex}
                onClick={() => { setQ(ex); run(ex); }}
                className="text-xs text-muted border border-border rounded-full px-3 py-1 hover:border-accent hover:text-accent transition"
              >
                {ex.length > 42 ? ex.slice(0, 42) + "…" : ex}
              </button>
            ))}
          </div>
          <button
            data-testid="button-run-query"
            onClick={() => run(q)}
            disabled={loading || !q.trim()}
            className="bg-accent text-bg font-medium rounded-lg px-5 py-2 disabled:opacity-40 hover:opacity-90 transition flex items-center gap-2"
          >
            {loading ? <><Spinner /> Running…</> : "Run query"}
          </button>
        </div>
      </Card>

      {err && <Card className="p-4 mb-5 border-bad/40 text-bad text-sm">Error: {err}</Card>}
      {trace && <TraceView trace={trace} />}
    </div>
  );
}
