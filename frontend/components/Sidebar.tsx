"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/", label: "Overview", icon: "M3 12l9-9 9 9M5 10v10h14V10" },
  { href: "/query", label: "Query", icon: "M21 21l-4.3-4.3M11 19a8 8 0 100-16 8 8 0 000 16z" },
  { href: "/traces", label: "Traces", icon: "M4 6h16M4 12h16M4 18h10" },
  { href: "/evaluation", label: "Evaluation", icon: "M3 3v18h18M7 14l3-3 3 3 4-5" },
  { href: "/corpus", label: "Corpus", icon: "M4 4h16v4H4zM4 10h16v10H4z" },
];

function Logo() {
  return (
    <svg viewBox="0 0 32 32" width="28" height="28" fill="none" aria-label="Agentic RAG">
      <rect x="3" y="3" width="26" height="26" rx="7" stroke="#38bdf8" strokeWidth="2" />
      <circle cx="11" cy="16" r="3" fill="#38bdf8" />
      <circle cx="21" cy="10" r="2.5" fill="#22d3ee" />
      <circle cx="21" cy="22" r="2.5" fill="#34d399" />
      <path d="M13.5 14.5l5.5-3M13.5 17.5l5.5 3" stroke="#94a3b8" strokeWidth="1.5" />
    </svg>
  );
}

export default function Sidebar() {
  const path = usePathname();
  return (
    <aside className="w-60 shrink-0 border-r border-border bg-panel2 h-screen sticky top-0 flex flex-col">
      <div className="px-5 py-5 flex items-center gap-2.5 border-b border-border">
        <Logo />
        <div>
          <div className="font-semibold text-ink leading-tight">Agentic RAG</div>
          <div className="text-[11px] text-muted">Eval & Observability</div>
        </div>
      </div>
      <nav className="flex-1 p-3 space-y-1">
        {NAV.map((n) => {
          const active = path === n.href;
          return (
            <Link
              key={n.href}
              href={n.href}
              data-testid={`nav-${n.label.toLowerCase()}`}
              className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
                active ? "bg-accent/15 text-accent" : "text-muted hover:bg-white/5 hover:text-ink"
              }`}
            >
              <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8">
                <path d={n.icon} strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              {n.label}
            </Link>
          );
        })}
      </nav>
      <div className="p-4 text-[11px] text-muted border-t border-border">
        query → router → planner → retrieve → rerank → answer → eval
      </div>
    </aside>
  );
}
