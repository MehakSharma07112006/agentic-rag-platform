"""Source loaders: raw text, markdown, code, PDF, and web pages.

PDF + web parsing are best-effort: if pypdf / httpx+bs4 are not installed, the loaders
degrade gracefully so the rest of the pipeline still runs.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

CODE_EXTS = {
    ".py": "python", ".js": "javascript", ".ts": "typescript", ".tsx": "typescript",
    ".jsx": "javascript", ".go": "go", ".java": "java", ".rs": "rust", ".cpp": "cpp",
    ".c": "c", ".rb": "ruby", ".sh": "bash", ".sql": "sql",
}


@dataclass
class LoadedSource:
    content: str
    source_type: str  # markdown|pdf|web|code|text
    title: str
    language: str = ""


def _domain_from_meta(title: str, source_type: str, language: str) -> str:
    """Best-effort domain tag used by the router as a prior."""
    t = title.lower()
    if source_type == "code":
        return "code"
    if any(k in t for k in ("migrat", "upgrade", "breaking", "changelog")):
        return "migration"
    if any(k in t for k in ("runbook", "incident", "on-call", "oncall", "playbook", "ops")):
        return "runbook"
    return "docs"


def load_text(content: str, title: str = "snippet") -> LoadedSource:
    return LoadedSource(content=content, source_type="text", title=title)


def load_file(path: str) -> LoadedSource:
    ext = os.path.splitext(path)[1].lower()
    name = os.path.basename(path)
    if ext == ".pdf":
        return _load_pdf(path, name)
    if ext in (".md", ".markdown"):
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return LoadedSource(content=f.read(), source_type="markdown", title=name)
    if ext in CODE_EXTS:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return LoadedSource(content=f.read(), source_type="code", title=name, language=CODE_EXTS[ext])
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return LoadedSource(content=f.read(), source_type="text", title=name)


def _load_pdf(path: str, name: str) -> LoadedSource:
    try:
        from pypdf import PdfReader

        reader = PdfReader(path)
        text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception:
        text = f"[PDF parsing unavailable for {name}. Install pypdf to extract text.]"
    return LoadedSource(content=text, source_type="pdf", title=name)


def load_web(url: str) -> LoadedSource:
    try:
        import httpx
        from bs4 import BeautifulSoup

        resp = httpx.get(url, timeout=20, follow_redirects=True)
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer"]):
            tag.decompose()
        title = (soup.title.string if soup.title else url) or url
        text = "\n".join(line.strip() for line in soup.get_text("\n").splitlines() if line.strip())
        return LoadedSource(content=text, source_type="web", title=title.strip())
    except Exception:
        return LoadedSource(content=f"[Web fetch unavailable for {url}.]", source_type="web", title=url)


def infer_domain(src: LoadedSource) -> str:
    return _domain_from_meta(src.title, src.source_type, src.language)
