"use client";
import React from "react";

export function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`bg-panel border border-border rounded-xl ${className}`}>{children}</div>;
}

export function Stat({ label, value, sub }: { label: string; value: React.ReactNode; sub?: string }) {
  return (
    <Card className="p-4">
      <div className="text-muted text-xs uppercase tracking-wide">{label}</div>
      <div className="text-2xl font-semibold mt-1 text-ink">{value}</div>
      {sub && <div className="text-muted text-xs mt-1">{sub}</div>}
    </Card>
  );
}

export function Badge({ children, tone = "accent" }: { children: React.ReactNode; tone?: string }) {
  const tones: Record<string, string> = {
    accent: "bg-accent/15 text-accent border-accent/30",
    good: "bg-good/15 text-good border-good/30",
    warn: "bg-warn/15 text-warn border-warn/30",
    bad: "bg-bad/15 text-bad border-bad/30",
    muted: "bg-white/5 text-muted border-border",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border ${tones[tone] || tones.accent}`}>
      {children}
    </span>
  );
}

export function Bar({ value, max = 1, tone = "accent" }: { value: number; max?: number; tone?: string }) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  const color: Record<string, string> = { accent: "bg-accent", good: "bg-good", warn: "bg-warn", bad: "bg-bad" };
  return (
    <div className="w-full h-2 bg-white/5 rounded-full overflow-hidden">
      <div className={`h-full ${color[tone] || color.accent}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function MetricRow({ label, value, max = 1, tone = "accent" }: { label: string; value: number; max?: number; tone?: string }) {
  return (
    <div className="flex items-center gap-3 py-1.5">
      <div className="w-40 text-sm text-muted shrink-0">{label}</div>
      <div className="flex-1">
        <Bar value={value} max={max} tone={tone} />
      </div>
      <div className="w-16 text-right text-sm font-mono text-ink">{value.toFixed(3)}</div>
    </div>
  );
}

export function Spinner() {
  return (
    <span className="inline-block w-4 h-4 border-2 border-accent/30 border-t-accent rounded-full animate-spin" />
  );
}

export function domainTone(domain: string): string {
  return (
    { code: "accent", docs: "good", migration: "warn", runbook: "bad", web: "muted" } as Record<string, string>
  )[domain] || "muted";
}
