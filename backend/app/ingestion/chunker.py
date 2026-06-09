"""Chunking with structure awareness.

Markdown is split on headings (so a chunk keeps its section context); code is split on
top-level definitions; everything else uses sliding-window character chunks with overlap.
IBM guidance: chunk size, overlap and metadata are the first things to tune for retrieval
quality, so they are all configurable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List

from app.core.config import settings


@dataclass
class ChunkDraft:
    content: str
    meta: dict = field(default_factory=dict)


def _window(text: str, size: int, overlap: int) -> List[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= size:
        return [text]
    out, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        out.append(text[start:end].strip())
        if end == len(text):
            break
        start = end - overlap
    return [c for c in out if c]


def chunk_markdown(text: str, base_meta: dict) -> List[ChunkDraft]:
    # Split on headings while remembering the current section title.
    lines = text.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_title, buf = base_meta.get("title", "Document"), []
    for line in lines:
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            if buf:
                sections.append((current_title, buf))
            current_title, buf = m.group(2).strip(), []
        else:
            buf.append(line)
    if buf:
        sections.append((current_title, buf))

    drafts: List[ChunkDraft] = []
    for section, body in sections:
        body_text = "\n".join(body).strip()
        if not body_text:
            continue
        for piece in _window(body_text, settings.chunk_size, settings.chunk_overlap):
            meta = {**base_meta, "section": section}
            drafts.append(ChunkDraft(content=piece, meta=meta))
    return drafts or [ChunkDraft(content=text.strip(), meta=base_meta)]


_DEF_RE = re.compile(r"^\s*(def |class |func |function |public |private |export )", re.MULTILINE)


def chunk_code(text: str, base_meta: dict) -> List[ChunkDraft]:
    # Split on definition boundaries so a function stays in one chunk where possible.
    matches = list(_DEF_RE.finditer(text))
    drafts: List[ChunkDraft] = []
    if not matches:
        for piece in _window(text, settings.chunk_size, settings.chunk_overlap):
            drafts.append(ChunkDraft(content=piece, meta=base_meta))
        return drafts
    bounds = [m.start() for m in matches] + [len(text)]
    for i in range(len(bounds) - 1):
        block = text[bounds[i]:bounds[i + 1]].strip()
        if not block:
            continue
        # name extraction for citation/search
        name_m = re.search(r"(?:def|class|func|function)\s+([A-Za-z0-9_]+)", block)
        meta = {**base_meta, "symbol": name_m.group(1) if name_m else ""}
        for piece in _window(block, settings.chunk_size, settings.chunk_overlap):
            drafts.append(ChunkDraft(content=piece, meta=meta))
    return drafts


def chunk_text(text: str, base_meta: dict) -> List[ChunkDraft]:
    return [ChunkDraft(content=p, meta=base_meta) for p in _window(text, settings.chunk_size, settings.chunk_overlap)]


def chunk(content: str, source_type: str, base_meta: dict) -> List[ChunkDraft]:
    if source_type == "markdown":
        return chunk_markdown(content, base_meta)
    if source_type == "code":
        return chunk_code(content, base_meta)
    return chunk_text(content, base_meta)
