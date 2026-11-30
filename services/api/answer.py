"""Grounded answering. The LLM sees ONLY the retrieved chunks, must cite
the source file for every claim, must prefer the newest document when
versions conflict (and say so), and must decline when the chunks don't
contain the answer. Without an API key, the fallback returns the best
chunk verbatim, labeled as an extract — never dressed up as an answer.
"""
import re

import requests

import config

DECLINE_TEXT = "The documents don't say."

PROMPT = """You are a knowledge-base assistant. Answer the question using
ONLY the source chunks below.

Rules:
- Cite the source file for every claim, like [policy-pto-2026.md].
- If two chunks conflict because one document is an older version of
  another, answer from the NEWER document and note that an older version
  said otherwise.
- If the chunks do not contain the answer, reply with exactly:
  "The documents don't say." — do not guess, do not use outside knowledge.
- Be brief and factual.

Sources:
{sources}

Question: {question}
"""


def _cited_files(text, known_files):
    return sorted({f for f in known_files if f in text})


def ask(question, retriever):
    hits = retriever.search(question, config.KB_TOP_K)
    if not hits or hits[0]["score"] < config.KB_MIN_SCORE:
        return {"answer": DECLINE_TEXT, "declined": True, "sources": [],
                "top_score": float(hits[0]["score"]) if hits else 0.0,
                "mode": retriever.embedder.mode}
    known_files = {c["file"] for c in retriever.chunks}
    if not config.GEMINI_API_KEY:
        best = hits[0]["chunk"]
        return {"answer": best["text"], "declined": False,
                "sources": [best["file"]], "top_score": hits[0]["score"],
                "mode": "extract-fallback"}
    sources = "\n\n".join(
        f"[{h['chunk']['file']}]\n{h['chunk']['text']}" for h in hits)
    # temperature 0: the decline decision is a gate, not a creative
    # choice — the same question over the same chunks must give the
    # same verdict on every run (at the API default the small model's
    # answer/decline call visibly wobbles between calls).
    body = {"contents": [{"parts": [{"text": PROMPT.format(
        sources=sources, question=question)}]}],
        "generationConfig": {"temperature": 0}}
    url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
           f"{config.GEMINI_CHAT_MODEL}:generateContent")
    resp = requests.post(url, params={"key": config.GEMINI_API_KEY},
                         json=body, timeout=120)
    resp.raise_for_status()
    text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    declined = text.startswith(DECLINE_TEXT)
    return {"answer": text, "declined": declined,
            "sources": _cited_files(text, known_files),
            "top_score": hits[0]["score"], "mode": "gemini"}
