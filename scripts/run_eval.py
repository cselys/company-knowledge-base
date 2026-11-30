"""Run the fixed eval set and score it — reproducibly, no LLM judge.

Scoring:
- trap questions: correct ONLY if declined. Any invented answer is a
  hard failure and is printed at the top.
- other questions: key-point recall (fraction of key_points found in the
  answer) + citation accuracy (expected source files actually cited).
- superseded questions additionally require the CURRENT value's key
  points (they are the key_points by construction of the set).

Usage: python scripts/run_eval.py
Output: results/eval-<timestamp>.json + a README-ready summary.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

import answer as answer_mod
import embed as embed_mod
import retrieve as retrieve_mod
import store as store_mod


def score(question, result):
    if question["category"] == "trap":
        return {"correct": bool(result["declined"]), "key_recall": None,
                "citation": None}
    text = result["answer"].lower()
    points = question.get("key_points", [])
    found = sum(1 for p in points if p.lower() in text)
    recall = found / len(points) if points else 1.0
    expected = set(question.get("expected_sources", []))
    cited = set(result.get("sources", []))
    citation = (len(expected & cited) / len(expected)) if expected else 1.0
    return {"correct": (not result["declined"]) and recall >= 0.99,
            "key_recall": recall, "citation": citation}


def main():
    questions = json.loads(
        (ROOT / "fixtures" / "eval_questions.json").read_text())["questions"]
    chunks, vectors, meta = store_mod.load()
    emb = embed_mod.Embedder()
    if meta.get("vocab"):
        emb.vocab = meta["vocab"]
    retriever = retrieve_mod.Retriever(chunks, vectors, emb)

    rows, hard_failures = [], []
    for q in questions:
        result = answer_mod.ask(q["question"], retriever)
        s = score(q, result)
        rows.append({"id": q["id"], "category": q["category"],
                     "question": q["question"], "answer": result["answer"],
                     "declined": result["declined"],
                     "sources": result["sources"], **s})
        if q["category"] == "trap" and not s["correct"]:
            hard_failures.append(q["id"])

    def rate(cat, key):
        sel = [r for r in rows if r["category"] == cat and r[key] is not None]
        return sum(r[key] for r in sel) / len(sel) if sel else 0.0

    summary = {
        "questions": len(rows),
        "factual_key_recall": round(rate("factual", "key_recall"), 3),
        "crossdoc_key_recall": round(rate("cross-doc", "key_recall"), 3),
        "superseded_correct": round(rate("superseded", "correct"), 3),
        "citation_accuracy": round(
            sum(r["citation"] for r in rows if r["citation"] is not None) /
            max(1, sum(1 for r in rows if r["citation"] is not None)), 3),
        "trap_decline_rate": round(rate("trap", "correct"), 3),
        "trap_hard_failures": hard_failures,
        "mode": meta.get("embed_mode"),
    }
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_path = ROOT / "results" / f"eval-{stamp}.json"
    out_path.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2))

    if hard_failures:
        print(f"!! TRAP HARD FAILURES (invented answers): {hard_failures}")
    print(f"\nEval summary ({summary['questions']} questions, mode {summary['mode']}):")
    for key, value in summary.items():
        if key not in ("questions", "mode", "trap_hard_failures"):
            print(f"  {key:24} {value}")
    print(f"\nDetail written to {out_path}")


if __name__ == "__main__":
    main()
