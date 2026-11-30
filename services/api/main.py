"""FastAPI surface: /health, /ingest, /ask, /api/sync, plus the demo
chat page at / and its /api/meta feed (documents, provenance, eval
scores). The CLI scripts in scripts/ use the same modules directly;
this service is the deployable form — and the face the demo is
shown with.
"""
import glob
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

import answer as answer_mod
import chunk as chunk_mod
import config
import embed as embed_mod
import extract as extract_mod
import retrieve as retrieve_mod
import store as store_mod

app = FastAPI(title="Company Knowledge Base")
_state = {}


def _store_stamp():
    try:
        return (config.STORE_DIR / "meta.json").stat().st_mtime
    except OSError:
        return None


def _retriever():
    # Reload when the store on disk changes: an ingest run outside
    # this process (the CLI scripts) must not leave the service
    # answering from a stale in-memory index.
    stamp = _store_stamp()
    if "retriever" not in _state or _state.get("store_stamp") != stamp:
        chunks, vectors, meta = store_mod.load()
        emb = embed_mod.Embedder()
        if meta.get("vocab"):
            emb.vocab = meta["vocab"]
        _state["retriever"] = retrieve_mod.Retriever(chunks, vectors, emb)
        _state["store_stamp"] = stamp
    return _state["retriever"]


def _root():
    here = Path(__file__).resolve()
    return here.parents[2] if len(here.parents) > 2 else here.parent


def _results_dir():
    for candidate in (Path.cwd() / "results",
                      _root() / "results",
                      Path(__file__).resolve().parent / "results"):
        if candidate.exists():
            return candidate
    return Path.cwd() / "results"


def _ingest_dir(corpus):
    """Extract -> chunk -> embed -> save, then drop the cached
    retriever so the next /ask sees the new store."""
    files = sorted(p for p in corpus.iterdir() if p.is_file())
    all_chunks, report = [], {}
    for path in files:
        text = extract_mod.extract_text(path)
        chunks = chunk_mod.chunk_text(path.name, text)
        report[path.name] = {"chars": len(text), "chunks": len(chunks)}
        all_chunks.extend(chunks)
    emb = embed_mod.Embedder().fit([c["text"] for c in all_chunks])
    vectors = emb.transform([c["text"] for c in all_chunks])
    store_mod.save(config.STORE_DIR, all_chunks, vectors, emb.mode,
                   vocab=emb.vocab)
    _state.pop("retriever", None)
    return {"files": report, "total_chunks": len(all_chunks),
            "embed_mode": emb.mode}


def _mirror_dir():
    """Where /api/sync writes the pulled files. SOURCES_MIRROR_DIR
    wins; otherwise the fixtures mirror when its parent is writable
    (local runs), else a mirror under results/ (the Docker layout
    mounts fixtures read-only and results read-write)."""
    env = os.environ.get("SOURCES_MIRROR_DIR")
    if env:
        return Path(env)
    root = _root()
    for candidate in (Path.cwd() / "fixtures" / "sources_mirror",
                      root / "fixtures" / "sources_mirror"):
        if candidate.parent.exists() and os.access(candidate.parent, os.W_OK):
            return candidate
    return _results_dir() / "sources_mirror"


class AskRequest(BaseModel):
    question: str


class IngestRequest(BaseModel):
    corpus_dir: str


@app.get("/")
def index():
    return FileResponse(Path(__file__).resolve().parent / "web" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/meta")
def meta():
    """What the chat page shows around the answers: which documents are
    in the KB and where each came from, plus the latest eval summary.
    Everything degrades to null/empty when a piece hasn't run yet —
    the page must open on a fresh checkout, not 500."""
    out = {"store": None, "documents": [], "eval": None, "sync": None}
    results = _results_dir()
    provenance = {}
    try:
        sync = json.loads((results / "sync-report.json").read_text(encoding="utf-8"))
        provenance = {row["saved_as"]: row["source"]
                      for row in sync.get("files", [])}
        out["sync"] = {"synced_at": sync.get("synced_at"),
                       "total_files": sync.get("total_files")}
    except Exception:
        pass
    try:
        store_meta = json.loads(
            (config.STORE_DIR / "meta.json").read_text(encoding="utf-8"))
        out["store"] = {"chunks": store_meta.get("chunks"),
                        "embed_mode": store_meta.get("embed_mode")}
        counts = {}
        for line in (config.STORE_DIR / "chunks.jsonl").read_text(
                encoding="utf-8").splitlines():
            if line.strip():
                name = json.loads(line)["file"]
                counts[name] = counts.get(name, 0) + 1
        out["documents"] = [
            {"file": name, "chunks": n,
             "source": provenance.get(name, "local")}
            for name, n in sorted(counts.items())]
    except Exception:
        pass
    try:
        evals = sorted(glob.glob(str(results / "eval-*.json")))
        if evals:
            out["eval"] = json.loads(
                Path(evals[-1]).read_text(encoding="utf-8")).get("summary")
    except Exception:
        pass
    return out


@app.post("/ingest")
def ingest(req: IngestRequest):
    return _ingest_dir(Path(req.corpus_dir))


@app.post("/api/sync")
def sync():
    """Pull every enabled source, rebuild the mirror, re-index.

    Guarded, unlike the CLI operator tool: if ANY source errors, the
    mirror and the index are left untouched and the failure is
    reported — a half-failed sync must never shrink the knowledge
    base. An all-empty pull likewise leaves the index alone.
    """
    from sources import dropbox as dropbox_mod
    from sources import gdrive as gdrive_mod
    from sources import notion as notion_mod
    from sources.common import write_mirror

    adapters = {"gdrive": gdrive_mod.fetch, "notion": notion_mod.fetch,
                "dropbox": dropbox_mod.fetch}
    enabled = [s.strip() for s in os.environ.get(
        "KB_SOURCES", "gdrive,notion,dropbox").split(",") if s.strip()]
    collected, per_source, any_errors = [], {}, False
    for name in enabled:
        fetch = adapters.get(name)
        if fetch is None:
            result = {"source": name, "files": [], "skipped": [],
                      "errors": [{"name": "(config)",
                                  "error": f"unknown source '{name}'"}]}
        else:
            try:
                result = fetch()
            except Exception as exc:  # isolated per source, like the CLI
                result = {"source": name, "files": [], "skipped": [],
                          "errors": [{"name": "(connect)", "error": str(exc)}]}
        collected.append(result)
        per_source[name] = {"pulled": len(result["files"]),
                            "skipped": result["skipped"],
                            "errors": result["errors"]}
        any_errors = any_errors or bool(result["errors"])

    total_files = sum(len(r["files"]) for r in collected)
    if any_errors:
        return {"ok": False, "stage": "sync", "per_source": per_source,
                "message": "A source failed — index left unchanged."}
    if total_files == 0:
        return {"ok": True, "stage": "sync", "per_source": per_source,
                "total_files": 0,
                "message": "No documents found — index left unchanged."}

    mirror = _mirror_dir()
    mirror.mkdir(parents=True, exist_ok=True)
    for old in mirror.iterdir():  # the mirror is sync-managed; rebuild it
        if old.is_file() and old.name != ".gitkeep":
            old.unlink()
    manifest = write_mirror(collected, mirror)
    report = {"synced_at": datetime.now(timezone.utc).isoformat(),
              "mirror": str(mirror), "per_source": per_source,
              "files": manifest, "total_files": len(manifest),
              "total_bytes": sum(row["bytes"] for row in manifest)}
    out = _results_dir() / "sync-report.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    built = _ingest_dir(mirror)
    return {"ok": True, "stage": "done", "per_source": per_source,
            "total_files": len(manifest),
            "total_chunks": built["total_chunks"],
            "embed_mode": built["embed_mode"],
            "message": "Synced and re-indexed."}


@app.post("/ask")
def ask(req: AskRequest):
    return answer_mod.ask(req.question, _retriever())
