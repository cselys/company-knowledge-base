"""Sync every enabled source into the local mirror folder, with the
same accounting discipline as ingest: every file pulled, skipped with
a reason, or an error — per source, in a table and in
results/sync-report.json.

Usage: python scripts/sync_sources.py
Then:  python scripts/ingest.py fixtures/sources_mirror

The mirror folder is managed by this script (rebuilt each sync) —
don't hand-edit files in it. One source failing does not stop the
others; the run still exits 1 if anything errored.
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "api"))

import config  # noqa: F401  (importing it loads .env)
from sources import dropbox as dropbox_mod
from sources import gdrive as gdrive_mod
from sources import notion as notion_mod
from sources.common import write_mirror

ADAPTERS = {"gdrive": gdrive_mod.fetch, "notion": notion_mod.fetch,
            "dropbox": dropbox_mod.fetch}


def main():
    enabled = [s.strip() for s in os.environ.get(
        "KB_SOURCES", "gdrive,notion,dropbox").split(",") if s.strip()]
    mirror = Path(os.environ.get(
        "SOURCES_MIRROR_DIR", str(ROOT / "fixtures" / "sources_mirror")))
    mirror.mkdir(parents=True, exist_ok=True)
    for old in mirror.iterdir():  # the mirror is sync-managed; rebuild it
        if old.is_file() and old.name != ".gitkeep":
            old.unlink()

    collected, per_source, any_errors = [], {}, False
    for name in enabled:
        fetch = ADAPTERS.get(name)
        if fetch is None:
            per_source[name] = {"pulled": 0, "skipped": [],
                                "errors": [{"name": "(config)",
                                            "error": f"unknown source '{name}'"}]}
            any_errors = True
            continue
        try:
            result = fetch()
        except Exception as exc:  # one source down must not stop the rest
            result = {"source": name, "files": [], "skipped": [],
                      "errors": [{"name": "(connect)", "error": str(exc)}]}
        collected.append(result)
        per_source[name] = {"pulled": len(result["files"]),
                            "skipped": result["skipped"],
                            "errors": result["errors"]}
        any_errors = any_errors or bool(result["errors"])

    manifest = write_mirror(collected, mirror)
    report = {"synced_at": datetime.now(timezone.utc).isoformat(),
              "mirror": str(mirror), "per_source": per_source,
              "files": manifest,
              "total_files": len(manifest),
              "total_bytes": sum(row["bytes"] for row in manifest)}
    out = ROOT / "results" / "sync-report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{'source':<10} {'pulled':>6} {'skipped':>7} {'errors':>6}")
    for name in enabled:
        ps = per_source[name]
        print(f"{name:<10} {ps['pulled']:>6} {len(ps['skipped']):>7} {len(ps['errors']):>6}")
        for row in ps["skipped"]:
            print(f"  skipped  {row['name']}: {row['reason']}")
        for row in ps["errors"]:
            print(f"  ERROR    {row['name']}: {row['error']}")
    print(f"total: {report['total_files']} files, {report['total_bytes']} bytes "
          f"-> {mirror}")
    print(f"report: {out}")
    if any_errors:
        print("SYNC COMPLETED WITH ERRORS")
        return 1
    print(f"next: python scripts/ingest.py {mirror}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
