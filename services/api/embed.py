"""Embeddings with two honest modes:

- "gemini": Gemini embedding API (needs GEMINI_API_KEY).
- "tfidf":  local TF-IDF vectors over the corpus vocabulary. Weaker
  semantics, zero cost, and LABELED as a fallback everywhere it matters
  (ingest report, /ask responses). Never silently pretend to be the
  real thing.
"""
import re

import numpy as np
import requests

import config

_TOKEN = re.compile(r"[a-z0-9]+")
MAX_VOCAB = 4096


def _tokens(text):
    return _TOKEN.findall(text.lower())


class Embedder:
    def __init__(self):
        self.mode = "gemini" if config.GEMINI_API_KEY else "tfidf"
        self.vocab = None  # tfidf only

    # -- fitting (tfidf vocabulary; gemini is stateless) ----------------
    def fit(self, texts):
        if self.mode == "tfidf":
            from collections import Counter
            df = Counter()
            for text in texts:
                df.update(set(_tokens(text)))
            self.vocab = {t: i for i, (t, _) in
                          enumerate(df.most_common(MAX_VOCAB))}
        return self

    # -- transforming ----------------------------------------------------
    def transform(self, texts):
        if self.mode == "gemini":
            return self._gemini(texts)
        return self._tfidf(texts)

    def _tfidf(self, texts):
        import math
        from collections import Counter
        vecs = np.zeros((len(texts), len(self.vocab)), dtype=np.float32)
        for row, text in enumerate(texts):
            counts = Counter(t for t in _tokens(text) if t in self.vocab)
            for tok, n in counts.items():
                vecs[row, self.vocab[tok]] = 1.0 + math.log(n)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return vecs / norms

    def _gemini(self, texts):
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{config.GEMINI_EMBED_MODEL}:batchEmbedContents")
        out = []
        for i in range(0, len(texts), 100):
            batch = texts[i:i + 100]
            body = {"requests": [
                {"model": f"models/{config.GEMINI_EMBED_MODEL}",
                 "content": {"parts": [{"text": t}]}} for t in batch]}
            resp = requests.post(url, params={"key": config.GEMINI_API_KEY},
                                 json=body, timeout=120)
            resp.raise_for_status()
            out.extend(e["values"] for e in resp.json()["embeddings"])
        vecs = np.array(out, dtype=np.float32)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return vecs / norms
