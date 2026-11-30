"""Ask the knowledge base from the command line.

Usage: python scripts/ask_kb.py "How many PTO days do employees get?"
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

import answer as answer_mod
import embed as embed_mod
import retrieve as retrieve_mod
import store as store_mod


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    chunks, vectors, meta = store_mod.load()
    emb = embed_mod.Embedder()
    if meta.get("vocab"):
        emb.vocab = meta["vocab"]
    retriever = retrieve_mod.Retriever(chunks, vectors, emb)
    result = answer_mod.ask(" ".join(sys.argv[1:]), retriever)
    print(result["answer"])
    print(f"\nsources: {', '.join(result['sources']) or '—'}"
          f"  (top score {result['top_score']:.3f}, mode {result['mode']})")


if __name__ == "__main__":
    main()
