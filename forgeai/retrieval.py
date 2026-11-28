"""Self-contained BM25 retrieval (no external dependencies), configured by the agent definition."""

from __future__ import annotations

import math
import re
from collections import Counter

from forgeai.docs import Chunk

STOPWORDS = set(
    """a an and are as at be been but by can could do does did for from had has have how i if in into is it its
    may me might must my no not of on or our shall should so than that the their them then there these they this
    those to too up us was we were what when where which while who whom why will with would you your yours about
    any all also am being both each few more most other some such only own same just over under again further once
    here very s t don""".split()
)


def stem(w: str) -> str:
    for suf in ("ingly", "edly", "ing", "ies", "ied", "es", "ed", "ly", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf in ("ies", "ied") else "")
    return w


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9]+(?:[.\-/][a-z0-9]+)*", text.lower())
    return [stem(t) for t in toks if t not in STOPWORDS]


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.4, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(c.text + " " + c.doc_id.replace("_", " "))) for c in chunks]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avgdl = (sum(self.lengths) / len(self.lengths)) if self.lengths else 0.0
        df: Counter = Counter()
        for d in self.docs:
            df.update(d.keys())
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query_terms: list[str]) -> list[float]:
        out = []
        q = Counter(query_terms)
        for d, dl in zip(self.docs, self.lengths):
            s = 0.0
            for t, qf in q.items():
                if t not in d:
                    continue
                tf = d[t]
                s += qf * self.idf.get(t, 0.0) * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1)))
            out.append(s)
        return out

    def search(
        self,
        query: str,
        top_k: int = 5,
        max_per_doc: int | None = None,
        expansions: dict[str, list[str]] | None = None,
    ) -> list[tuple[Chunk, float]]:
        terms = tokenize(query)
        if expansions:
            low = query.lower()
            for key, alts in expansions.items():
                if key.lower() in low or stem(key.lower()) in terms:
                    for a in alts:
                        terms.extend(tokenize(a))
        if not terms:
            return []
        scored = sorted(zip(self.chunks, self.scores(terms)), key=lambda x: -x[1])
        out: list[tuple[Chunk, float]] = []
        per_doc: Counter = Counter()
        for ch, s in scored:
            if s <= 0:
                break
            if max_per_doc and per_doc[ch.doc_id] >= max_per_doc:
                continue
            out.append((ch, s))
            per_doc[ch.doc_id] += 1
            if len(out) >= top_k:
                break
        return out

    def rank_of(self, query: str, doc_id: str, expansions: dict | None = None, depth: int = 30) -> int | None:
        """1-based rank of the first chunk from doc_id, used by the critic to diagnose retrieval misses."""
        for i, (ch, _) in enumerate(self.search(query, top_k=depth, expansions=expansions), 1):
            if ch.doc_id == doc_id:
                return i
        return None
