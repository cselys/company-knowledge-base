"""Source adapters: pull documents from where they actually live into a
local mirror folder, so the ingest pipeline never has to care where a
file came from.

Every adapter returns the same shape:

    {"source": "gdrive",
     "files":   [{"name": "policy.docx", "data": b"...", "origin": "..."}],
     "skipped": [{"name": "...", "reason": "..."}],
     "errors":  [{"name": "...", "error": "..."}]}

Design rules (same as the rest of the demo):
- a file is pulled, skipped WITH a stated reason, or an error — never
  silently dropped;
- adapters only emit formats the extractor supports (see common.py);
- one adapter failing must not stop the others (sync isolates them).
"""
