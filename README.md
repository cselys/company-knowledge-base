# Company Knowledge Base — a RAG demo that publishes its own accuracy

Ask your company documents questions. Every answer carries its source —
and when the documents don't say, it says so.

Most knowledge-base demos sell a chatbot that talks. This one sells
**trust**: answers are grounded in the raw document text, every claim is
cited to its source file, questions the corpus cannot answer are declined
plainly, and a fixed evaluation set is re-run and published so the
accuracy numbers are checkable, not vibes.

All data is synthetic (the fictional "Bluepeak Systems"). No real company
document, email, or personal data is in this repo.

## What it does

| Phase | Capability | How |
|---|---|---|
| P0 | Ingest | Per-format text extraction (MD/TXT/HTML/DOCX/XLSX/PDF) → chunks with source metadata → embeddings + keyword index. Every file accounted for — chunks per file reported, no silent drops |
| P1 | Cited answers | Hybrid retrieval (vector + keyword) over raw chunk text; an LLM answers only from retrieved chunks and cites the source file for every claim; weak retrieval → a plain decline |
| P2 | Published eval | A fixed set of 30 questions — factual, cross-document, superseded-version, and trap questions the corpus cannot answer — scored for answer correctness, citation accuracy, and correct-decline rate. Scores below |
| P3 | Multi-source sync | Google Drive, Notion, and Dropbox adapters pull documents into a local mirror with a per-source accounting report; the pipeline then runs on the mirror unchanged |
| P4 | Demo web page | A one-page chat UI: ask box, one-click demo questions, answers with source chips, a documents panel showing where each file came from, and the measured-results card |

## Measured results

From `scripts/run_eval.py`, Gemini path, fixed 30-question set
(`results/eval-20261129-110801.json`). Scored mechanically — key-point
recall, citation accuracy, correct declines. No LLM judge.

| Metric | Score |
|---|---|
| Factual key recall (14 questions) | 1.00 |
| Cross-document key recall (6) | 0.917 |
| Superseded-version correct (4) | 1.00 |
| Citation accuracy | 1.00 |
| Trap questions declined (6/6) | 1.00 |
| Hard failures (an invented trap answer) | 0 |

For comparison, the same set on the no-key TF-IDF fallback scores
factual 0.57 and declines 0/6 traps — the Gemini path is the real
configuration, the fallback is a $0 safety net.

**Known miss, disclosed:** one cross-document question (X05) was
answered "open a ticket with the help desk" instead of surfacing the
support@ email address. An answer-granularity miss, not retrieval or
hallucination — and the reason it is written here: a demo that only
shows perfect scores is not a measurement.

## Multi-source ingestion

Documents don't live in one place, so the knowledge base doesn't ask
them to. Source adapters pull from each system into a local mirror —
with a per-file accounting report, the same discipline as ingest —
and the pipeline (extract → chunk → embed → retrieve → answer) runs
on the mirror unchanged.

| Source | How it connects | What it pulls |
|---|---|---|
| Local folder / upload | filesystem | any supported file |
| Google Drive | service account (read-only) | a folder; Google Docs/Sheets/Slides exported to .docx/.xlsx/.pdf |
| Notion | integration token | pages shared with the integration, rendered to Markdown |
| Dropbox | OAuth refresh token | a folder, one level |

Every file is pulled, skipped with a stated reason, or reported as an
error — per source, in `results/sync-report.json`. New sources are
one small adapter each (the same shape extends to SharePoint/Graph,
S3, or a client's file server); nothing downstream changes.

### Sync modes

| Mode | How | Status |
|---|---|---|
| Manual | The **Sync now** button on the demo page, or `scripts/sync_sources.py` | built in |
| Scheduled | The same sync on a timer — cron / Task Scheduler / systemd timer, hourly or nightly; set once at deployment | built in (deployment config) |
| Event-driven | Drive / Dropbox change notifications trigger a sync within minutes | optional add-on, not in this demo |

The button's sync is guarded: if any source errors, or nothing is
pulled, the mirror and the index are left untouched and the failure is
shown — a half-failed sync never shrinks the knowledge base. Each sync
rebuilds the store from the mirror, so the knowledge base is a mirror
of its sources: a document edited in Drive is replaced at the next
sync, and one deleted there leaves the index too.

## The demo page

The FastAPI app serves the chat UI at `/`. Ask in plain language, or
click one of five demo questions: PTO days (answered from the current
policy, with the superseded one noted), total days off (assembled from
two documents), the Enterprise price (out of a spreadsheet), the CEO's
salary (declined), and the VPN vendor (declined — plausible, but
absent). Declines render in their own amber style, because that is
the moment the room understands the product.

## Design rules (learned the expensive way on demo #1)

1. **Raw text is ground truth.** Summaries and extractions are indexes,
   never the source. If a summary disagrees with the document, the
   document wins.
2. **Declining is a feature.** A knowledge base that answers everything
   is a liability. Weak retrieval → "the documents don't say."
3. **Versions are data.** The corpus deliberately contains a superseded
   policy. The current version wins, and the answer says there was an
   older one.
4. **Every file accounted for.** Ingest and sync report per file and the
   totals reconcile — the same reconciliation habit as every other
   deliverable.
5. **The eval is the product.** The harness that scores this demo is the
   same audit offered as a service for clients' existing RAG systems.

## Architecture

```
Drive / Notion / Dropbox / local folder
      │  (adapters: services/api/sources/)
      ▼
mirror (fixtures/sources_mirror/) ──► extract (per format) ──► chunk
      │                                  │
      │                                  ├──► embeddings ──► vector store (npz)
      │                                  └──► keyword index (BM25-style)
      ▼                                  │
FastAPI /ask ◄── hybrid retrieval ◄──────┘
      │
      ▼
grounded answer + citations — or a plain decline
```

## Repo layout

```
docker-compose.yml        one service: the API
services/api/             extract · chunk · embed · store · retrieve · answer
services/api/sources/     gdrive · notion · dropbox adapters (+ common)
services/api/web/         the single-file demo chat page
scripts/                  ingest.py · ask_kb.py · run_eval.py · sync_sources.py
                          · dropbox_auth.py · smoke_sources.py
fixtures/corpus/          the synthetic Bluepeak Systems documents
fixtures/eval_questions.json   the fixed eval set (the contract)
results/                  ingest reports, sync reports and eval runs land here
```

## Setup (summary)

1. Copy `.env.example` to `.env`; add a `GEMINI_API_KEY` if you have one
   (without one, the system runs on a local TF-IDF fallback — honestly
   labeled, $0).
2. `docker compose up -d --build` — or run the scripts directly with
   `pip install -r requirements.txt`.
3. `python scripts/ingest.py` — builds the store from `fixtures/corpus/`
   and prints the per-file accounting report.
4. Open `http://localhost:8001` — the demo page. Ask a question, or click
   a demo chip. (`python scripts/ask_kb.py "..."` is the CLI equivalent.)
5. `python scripts/run_eval.py` — the full eval; paste the scores into
   the table above.
6. Multi-source: fill in the per-source credentials in `.env` (see
   `P3-runbook.md` for the clicks), then `python scripts/sync_sources.py`
   and re-ingest from `fixtures/sources_mirror/` — or just press
   **Sync now** on the page.

## Deployment

Runs in Docker, so it deploys wherever you work: Azure, Google Cloud,
AWS, or your own server.
