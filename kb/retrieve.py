"""Find the passages most related to a question, using BM25 keyword scoring.

BM25 gives a passage a higher score when it contains the question's words, especially
rare words (like "Stagecraft" or "Jaipur"), and doesn't let long passages win just by
being long. For 5 documents this is exact on names, cities and amounts, and needs no
extra service. With thousands of files I would add meaning-based (embedding) search too.
"""
from __future__ import annotations

import math
import re
from collections import Counter

from .ingest import Chunk

# Common words that carry no meaning for search
STOPWORDS = set("""a an and are as at be by did do does for from has have how i in is it
of on or our that the this to was we were what when where which who why will with
you your us me my can should tell last time best current find""".split())

# A few business words people use that differ from the words in the documents
SYNONYMS = {
    "pharma": ["pharmaceutical", "drug", "doctors"],
    "photographer": ["photography"],
    "monsoon": ["june", "september", "rain"],
    "cost": ["rate", "quoted", "negotiated"],
    "price": ["rate"],
}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9₹]+(?:[.,][0-9]+)*", text.lower())
    return [w for w in words if w not in STOPWORDS]


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        # Search the title and the industry/event tags too, so "pharma launch" finds the pharma recap
        self.docs = [tokenize(" ".join([c.title, *c.tags.get("industry", []), *c.tags.get("event_type", []),
                                        c.text]).replace("_", " ")) for c in chunks]
        self.avgdl = sum(map(len, self.docs)) / max(len(self.docs), 1)
        doc_freq = Counter(t for d in self.docs for t in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in doc_freq.items()}

    def score(self, words: list[str], i: int) -> float:
        tf, dl, s = Counter(self.docs[i]), len(self.docs[i]), 0.0
        for t in set(words):
            if t in tf:
                f = tf[t]
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return s

    def search(self, query: str, k: int = 5, filters: dict[str, str] | None = None) -> list[tuple[Chunk, float]]:
        words = tokenize(query)
        words += [syn for w in words for syn in SYNONYMS.get(w, [])]
        results = []
        for i, chunk in enumerate(self.chunks):
            if filters and not all(v.lower() in [x.lower() for x in chunk.tags.get(key, [])]
                                   for key, v in filters.items() if v):
                continue
            s = self.score(words, i)
            if s > 0:
                results.append((chunk, s))
        return sorted(results, key=lambda r: r[1], reverse=True)[:k]
