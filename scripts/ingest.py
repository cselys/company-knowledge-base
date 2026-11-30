"""Ingest the corpus and print the accounting report.

Usage: python scripts/ingest.py [corpus_dir]   (default fixtures/corpus)

Every file is reported — chars extracted, chunks produced — and the
total must reconcile with the sum of the rows. A file with 0 chunks is
called out as an error, never silently dropped.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

import chunk as chunk_mod
import config
import embed as embed_mod
import extract as extract_mod
import store as store_mod


def main():
    corpus = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "fixtures" / "corpus"
    files = sorted(p for p in corpus.iterdir() if p.is_file())
    all_chunks, report, errors = [], {}, []
    for path in files:
        try:
            text = extract_mod.extract_text(path)
            chunks = chunk_mod.chunk_text(path.name, text)
        except Exception as exc:  # reported, not swallowed
            errors.append({"file": path.name, "error": str(exc)})
            report[path.name] = {"chars": 0, "chunks": 0}
            continue
        report[path.name] = {"chars": len(text), "chunks": len(chunks)}
        if not chunks:
            errors.append({"file": path.name, "error": "0 chunks extracted"})
        all_chunks.extend(chunks)

    emb = embed_mod.Embedder().fit([c["text"] for c in all_chunks])
    vectors = emb.transform([c["text"] for c in all_chunks])
    store_mod.save(config.STORE_DIR, all_chunks, vectors, emb.mode,
                   vocab=emb.vocab)

    total = sum(r["chunks"] for r in report.values())
    print(f"{'file':38} {'chars':>7} {'chunks':>6}")
    for name, r in report.items():
        print(f"{name:38} {r['chars']:>7} {r['chunks']:>6}")
    print(f"{'TOTAL':38} {'':>7} {total:>6}  (chunks indexed: {len(all_chunks)}, "
          f"embed mode: {emb.mode})")
    assert total == len(all_chunks), "accounting does not reconcile"
    out = {"files": report, "total_chunks": total,
           "embed_mode": emb.mode, "errors": errors}
    results = ROOT / "results"
    results.mkdir(exist_ok=True)
    (results / "ingest-report.json").write_text(json.dumps(out, indent=2))
    if errors:
        print("ERRORS:", json.dumps(errors, indent=2))
        sys.exit(1)
    print("ingest OK — report written to results/ingest-report.json")


if __name__ == "__main__":
    main()
