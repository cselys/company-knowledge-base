"""Shared helpers for source adapters: the supported-format gate, safe
filenames, and the mirror writer that keeps provenance."""
import re
from pathlib import Path

# Exactly the formats services/api/extract.py can read. An adapter must
# convert into one of these (Drive exports, Notion renders to .md) or
# list the file as skipped with a reason.
SUPPORTED_SUFFIXES = {".md", ".txt", ".html", ".docx", ".xlsx", ".pdf"}


def sanitize_filename(name):
    name = Path(str(name)).name  # strip any path parts a source sends
    name = re.sub(r"[\\/:*?\"<>|]", "_", name)
    name = name.strip() or "untitled"
    return name


def write_mirror(collected, mirror_dir):
    """Write every adapter's files into one flat mirror folder.

    collected: list of adapter results (see __init__ docstring).
    Returns manifest rows: {source, origin, saved_as, bytes}.
    Name collisions across sources are resolved by prefixing the
    source name — and recorded, never silent.
    """
    mirror = Path(mirror_dir)
    mirror.mkdir(parents=True, exist_ok=True)
    used = {}
    manifest = []
    for result in collected:
        source = result["source"]
        for item in result["files"]:
            name = sanitize_filename(item["name"])
            if name in used:
                name = f"{source}__{name}"
            used[name] = source
            (mirror / name).write_bytes(item["data"])
            manifest.append({"source": source, "origin": item.get("origin", ""),
                             "saved_as": name, "bytes": len(item["data"])})
    return manifest
