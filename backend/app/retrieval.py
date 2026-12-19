"""Hybrid retrieval: BM25 and dense cosine similarity, merged with reciprocal rank fusion."""
import math
from collections import Counter
from dataclasses import dataclass

import numpy as np

from .embeddings import Embedder
from .kb import Chunk
from .text import tokenize

RRF_K = 60  # the constant from the original RRF paper; damps the weight of any single top rank
# Equal weights ranked worse than dense alone on the dev questions; see README "Measured results".
KEYWORD_WEIGHT = 0.25


class BM25:
    def __init__(self, documents: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.term_counts = [Counter(d) for d in documents]
        self.lengths = [len(d) for d in documents]
        self.avg_length = sum(self.lengths) / len(documents)
        document_frequency = Counter(term for counts in self.term_counts for term in counts)
        n = len(documents)
        self.idf = {t: math.log(1 + (n - df + 0.5) / (df + 0.5)) for t, df in document_frequency.items()}
        self.unseen_idf = math.log(1 + (n + 0.5) / 0.5)

    def scores(self, query: list[str]) -> np.ndarray:
        out = np.zeros(len(self.term_counts))
        for i, counts in enumerate(self.term_counts):
            norm = self.k1 * (1 - self.b + self.b * self.lengths[i] / self.avg_length)
            out[i] = sum(
                self.idf[t] * counts[t] * (self.k1 + 1) / (counts[t] + norm)
                for t in set(query)
                if t in counts
            )
        return out

    def coverage(self, query: list[str], index: int) -> float:
        """Share of the query's IDF weight found in one document; unknown words weigh the most."""
        terms = set(query)
        total = sum(self.idf.get(t, self.unseen_idf) for t in terms)
        found = sum(self.idf[t] for t in terms if t in self.term_counts[index])
        return found / total if total else 0.0


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float
    similarity: float
    coverage: float


@dataclass(frozen=True)
class Retrieval:
    hits: list[Hit]
    similarity: float  # best cosine similarity of any chunk
    coverage: float  # best keyword coverage among the returned chunks


class HybridRetriever:
    def __init__(self, chunks: list[Chunk], embedder: Embedder):
        self.chunks = chunks
        self.embedder = embedder
        self.vectors = embedder.passages([c.search_text for c in chunks])
        self.bm25 = BM25([tokenize(c.search_text) for c in chunks])

    def search(self, query: str, k: int, mode: str = "hybrid") -> Retrieval:
        terms = tokenize(query)
        similarity = self.vectors @ self.embedder.query(query)
        keyword = self.bm25.scores(terms)

        fused = np.zeros(len(self.chunks))
        if mode in ("hybrid", "dense"):
            for rank, i in enumerate(np.argsort(-similarity, kind="stable")):
                fused[i] += 1 / (RRF_K + rank + 1)
        if mode in ("hybrid", "keyword"):
            for rank, i in enumerate(np.argsort(-keyword, kind="stable")):
                if keyword[i] > 0:  # no shared terms means no keyword vote at all
                    fused[i] += KEYWORD_WEIGHT / (RRF_K + rank + 1)

        hits = [
            Hit(self.chunks[i], float(fused[i]), float(similarity[i]), self.bm25.coverage(terms, i))
            for i in np.argsort(-fused, kind="stable")[:k]
            if fused[i] > 0
        ]
        return Retrieval(hits, float(similarity.max()), max((h.coverage for h in hits), default=0.0))
