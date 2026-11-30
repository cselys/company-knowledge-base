"""The chunk store: chunks.jsonl + vectors.npz + meta.json under
STORE_DIR. Deliberately boring files — anyone can inspect the index with
a text editor, which is the point of a demo about trust."""
import json

import numpy as np

import config


def save(store_dir, chunks, vectors, embed_mode, vocab=None):
    from pathlib import Path
    store_dir = Path(store_dir)
    store_dir.mkdir(parents=True, exist_ok=True)
    with open(store_dir / "chunks.jsonl", "w", encoding="utf-8") as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    np.savez_compressed(store_dir / "vectors.npz", vectors=vectors)
    meta = {"embed_mode": embed_mode, "chunks": len(chunks),
            "dim": int(vectors.shape[1]) if len(vectors) else 0,
            "vocab": vocab}
    (store_dir / "meta.json").write_text(json.dumps(meta), encoding="utf-8")


def load(store_dir=None):
    from pathlib import Path
    store_dir = Path(store_dir) if store_dir else config.STORE_DIR
    chunks = [json.loads(line) for line in
              (store_dir / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
              if line.strip()]
    vectors = np.load(store_dir / "vectors.npz")["vectors"]
    meta = json.loads((store_dir / "meta.json").read_text(encoding="utf-8"))
    return chunks, vectors, meta
