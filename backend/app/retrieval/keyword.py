"""BM25 lexical retrieval — pure-Python, no Elasticsearch required.

Lexical search is essential for engineering data: exact matches on function names,
config keys, error strings and API versions that embeddings often miss. The index is
rebuilt from the DB on demand and kept in memory.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import List

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def tokenize(text: str) -> List[str]:
    return _TOKEN_RE.findall(text.lower())


class BM25Index:
    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.docs: list[dict] = []          # {chunk_id, payload, tokens}
        self.df: Counter = Counter()
        self.avgdl: float = 0.0
        self.N: int = 0

    def build(self, chunks: List[dict]) -> None:
        """chunks: list of {chunk_id, content, **payload}."""
        self.docs, self.df = [], Counter()
        total_len = 0
        for ch in chunks:
            toks = tokenize(ch.get("content", ""))
            total_len += len(toks)
            self.docs.append({"chunk_id": ch["chunk_id"], "payload": ch, "tokens": toks, "tf": Counter(toks)})
            for t in set(toks):
                self.df[t] += 1
        self.N = len(self.docs)
        self.avgdl = (total_len / self.N) if self.N else 0.0

    def _idf(self, term: str) -> float:
        n = self.df.get(term, 0)
        return math.log(1 + (self.N - n + 0.5) / (n + 0.5))

    def search(self, query: str, top_k: int) -> List[dict]:
        q_terms = tokenize(query)
        scored = []
        for d in self.docs:
            dl = len(d["tokens"]) or 1
            score = 0.0
            for term in q_terms:
                tf = d["tf"].get(term, 0)
                if not tf:
                    continue
                idf = self._idf(term)
                denom = tf + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1))
                score += idf * (tf * (self.k1 + 1)) / denom
            if score > 0:
                scored.append((score, d))
        scored.sort(key=lambda x: x[0], reverse=True)
        out = []
        for score, d in scored[:top_k]:
            payload = dict(d["payload"])
            payload["score"] = float(score)
            out.append(payload)
        return out

    def count(self) -> int:
        return self.N


_index = BM25Index()


def get_keyword_index() -> BM25Index:
    return _index


def rebuild_keyword_index(session) -> int:
    from app.db.models import Chunk

    chunks = session.query(Chunk).all()
    payloads = [{"chunk_id": c.id, "content": c.content, **c.meta} for c in chunks]
    _index.build(payloads)
    return _index.count()
