"use client";
import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, type Trace } from "@/lib/api";
import { Spinner } from "@/components/ui";
import PageHeader from "@/components/PageHeader";
import TraceView from "@/components/TraceView";

export default function TraceDetail() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [trace, setTrace] = useState<Trace | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (id) api.trace(id).then(setTrace).finally(() => setLoading(false));
  }, [id]);

  return (
    <div className="p-8 max-w-5xl">
      <PageHeader
        title="Trace"
        subtitle={trace?.query}
        action={
          <button onClick={() => router.push("/traces")} className="text-sm text-muted hover:text-accent border border-border rounded-lg px-3 py-1.5">
            ← Back
          </button>
        }
      />
      {loading ? (
        <div className="text-muted flex items-center gap-2"><Spinner /> Loading…</div>
      ) : trace ? (
        <TraceView trace={trace} />
      ) : (
        <p className="text-muted">Trace not found.</p>
      )}
    </div>
  );
}
