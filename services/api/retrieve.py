"""Hybrid retrieval: vector cosine + BM25 keyword score over the same
chunks. The top hybrid score doubles as the decline signal — weak
retrieval means the corpus probably doesn't know, and the system says
so instead of improvising (design rule 2)."""
import math
import re
from collections import Counter

import numpy as np

_TOKEN = re.compile(r"[a-z0-9]+")
VEC_WEIGHT = 0.65
BM25_WEIGHT = 0.35


def _tokens(text):
    return _TOKEN.findall(text.lower())


class Retriever:
    def __init__(self, chunks, vectors, embedder):
        self.chunks = chunks
        self.vectors = vectors
        self.embedder = embedder
        self.doc_tokens = [_tokens(c["text"]) for c in chunks]
        self.avg_len = (sum(len(t) for t in self.doc_tokens) /
                        max(1, len(self.doc_tokens)))
        df = Counter()
        for toks in self.doc_tokens:
            df.update(set(toks))
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5))
                    for t, d in df.items()}

    def _bm25(self, query_tokens, doc_idx):
        toks = self.doc_tokens[doc_idx]
        if not toks:
            return 0.0
        counts = Counter(toks)
        k1, b = 1.5, 0.75
        score = 0.0
        for tok in set(query_tokens):
            if tok not in counts:
                continue
            tf = counts[tok]
            denom = tf + k1 * (1 - b + b * len(toks) / self.avg_len)
            score += self.idf.get(tok, 0.0) * (tf * (k1 + 1) / denom)
        return score

    def search(self, question, top_k):
        qvec = self.embedder.transform([question])[0]
        cos = self.vectors @ qvec
        qtoks = _tokens(question)
        bm25 = np.array([self._bm25(qtoks, i) for i in range(len(self.chunks))])
        # Saturating squash, NOT max-normalization: with max-normalization
        # the best chunk always scores 1.0, so the hybrid score can never
        # fall below the decline threshold — declining would be impossible
        # whenever any keyword overlaps. Absolute strength must matter.
        bm25 = bm25 / (bm25 + 4.0)
        hybrid = VEC_WEIGHT * np.clip(cos, 0, None) + BM25_WEIGHT * bm25
        order = np.argsort(-hybrid)[:top_k]
        return [{"chunk": self.chunks[i], "score": float(hybrid[i]),
                 "cos": float(cos[i]), "bm25": float(bm25[i])}
                for i in order]
