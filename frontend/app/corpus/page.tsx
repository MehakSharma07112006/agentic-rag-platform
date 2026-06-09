"use client";
import { useEffect, useState } from "react";
import { api, type DocItem } from "@/lib/api";
import { Card, Badge, domainTone, Spinner } from "@/components/ui";
import PageHeader from "@/components/PageHeader";

const DOMAINS = ["docs", "code", "migration", "runbook"];
const TYPES = ["text", "markdown", "code"];

export default function CorpusPage() {
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState<"text" | "web">("text");

  // text form
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [stype, setStype] = useState("markdown");
  const [domain, setDomain] = useState("docs");
  // web form
  const [url, setUrl] = useState("");

  async function refresh() {
    setDocs(await api.documents());
  }
  useEffect(() => { refresh().finally(() => setLoading(false)); }, []);

  async function addText() {
    if (!title.trim() || !text.trim()) return;
    setBusy(true);
    try {
      await api.ingestText({ text, title, source_type: stype, domain });
      setTitle(""); setText("");
      await refresh();
    } finally { setBusy(false); }
  }
  async function addWeb() {
    if (!url.trim()) return;
    setBusy(true);
    try {
      await api.ingestWeb({ url });
      setUrl("");
      await refresh();
    } finally { setBusy(false); }
  }
  async function del(id: string) {
    await api.deleteDoc(id);
    await refresh();
  }

  return (
    <div className="p-8 max-w-5xl">
      <PageHeader title="Corpus" subtitle="Ingest engineering docs, markdown, code or web pages. Content is chunked with structure-aware splitting, embedded, and indexed into both the vector store and BM25." />

      <Card className="p-4 mb-6">
        <div className="flex gap-2 mb-4">
          <button onClick={() => setTab("text")} className={`text-sm px-3 py-1.5 rounded-lg ${tab === "text" ? "bg-accent/15 text-accent" : "text-muted"}`}>Paste text / code</button>
          <button onClick={() => setTab("web")} className={`text-sm px-3 py-1.5 rounded-lg ${tab === "web" ? "bg-accent/15 text-accent" : "text-muted"}`}>From URL</button>
        </div>

        {tab === "text" ? (
          <div className="space-y-3">
            <div className="flex gap-3 flex-wrap">
              <input data-testid="input-title" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Title (e.g. auth.py or Setup Guide)" className="flex-1 min-w-[200px] bg-panel2 border border-border rounded-lg px-3 py-2 text-ink text-sm outline-none focus:border-accent" />
              <select value={stype} onChange={(e) => setStype(e.target.value)} className="bg-panel2 border border-border rounded-lg px-3 py-2 text-ink text-sm">
                {TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
              <select value={domain} onChange={(e) => setDomain(e.target.value)} className="bg-panel2 border border-border rounded-lg px-3 py-2 text-ink text-sm">
                {DOMAINS.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
            <textarea data-testid="input-content" value={text} onChange={(e) => setText(e.target.value)} rows={5} placeholder="Paste markdown, docs, or source code here…" className="w-full bg-panel2 border border-border rounded-lg p-3 text-ink text-sm outline-none focus:border-accent font-mono resize-none" />
            <button data-testid="button-ingest-text" onClick={addText} disabled={busy} className="bg-accent text-bg font-medium rounded-lg px-4 py-2 disabled:opacity-40 flex items-center gap-2">
              {busy ? <><Spinner /> Ingesting…</> : "Ingest"}
            </button>
          </div>
        ) : (
          <div className="flex gap-3 flex-wrap">
            <input data-testid="input-url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://docs.example.com/page" className="flex-1 min-w-[260px] bg-panel2 border border-border rounded-lg px-3 py-2 text-ink text-sm outline-none focus:border-accent" />
            <button data-testid="button-ingest-web" onClick={addWeb} disabled={busy} className="bg-accent text-bg font-medium rounded-lg px-4 py-2 disabled:opacity-40 flex items-center gap-2">
              {busy ? <><Spinner /> Fetching…</> : "Fetch & ingest"}
            </button>
          </div>
        )}
      </Card>

      {loading ? (
        <div className="text-muted flex items-center gap-2"><Spinner /> Loading…</div>
      ) : (
        <Card className="p-0 overflow-hidden">
          <div className="px-4 py-3 border-b border-border text-sm uppercase tracking-wide text-muted">{docs.length} documents</div>
          <table className="w-full text-sm">
            <tbody className="divide-y divide-border">
              {docs.map((d) => (
                <tr key={d.id} className="hover:bg-white/5">
                  <td className="px-4 py-3 text-ink">{d.title}</td>
                  <td className="px-3 py-3"><Badge tone={domainTone(d.domain)}>{d.domain}</Badge></td>
                  <td className="px-3 py-3 text-xs text-muted">{d.source_type}</td>
                  <td className="px-3 py-3 text-xs font-mono text-muted">{d.chunks} chunks</td>
                  <td className="px-4 py-3 text-right">
                    <button data-testid={`button-delete-${d.id}`} onClick={() => del(d.id)} className="text-xs text-bad/80 hover:text-bad border border-border hover:border-bad/40 rounded px-2 py-1">delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
