# P4 runbook — the demo page (presentation layer)

Goal: demos are shown in a browser, not a terminal. The FastAPI app
now serves a one-page chat UI at `/`: ask box, one-click demo
questions, answers with source chips, a documents panel that shows
where each document came from (local / Drive / Notion / Dropbox),
and the measured-results card fed by the latest eval run.

The CLI stays backstage — it is the measurement tool (ingest
accounting, the eval). The page is the showroom; the numbers on it
come from the CLI. Both stories stay true.

## Start it

Docker (the deployable form):

```
docker compose up -d --build
open http://localhost:8001
```

Local (same thing, no Docker) — run from the demo root so the
relative store path resolves:

```
python scripts/ingest.py            # build the store first
uvicorn --app-dir services/api main:app --port 8001
open http://localhost:8001
```

After a sync (P3), re-run ingest on the mirror and refresh the page —
the documents panel picks up per-source badges from
`results/sync-report.json` on its own. After an eval run, the scores
card picks up the newest `results/eval-*.json` on its own. Nothing
to edit by hand; if a panel is empty, its producer hasn't run yet.

## The 3-minute demo script (the five chips, in order)

1. **PTO days** — the answer is 20, cited to the 2026 policy, and it
   *tells you* the 2024 version said 15. (Version awareness.)
2. **Total days off** — 30, assembled from two documents, both cited.
   (Cross-document synthesis; search can't do this.)
3. **Enterprise price** — $1,890/mo out of a spreadsheet. (Formats
   beyond text: xlsx, docx, pdf, html are all in the corpus.)
4. **CEO's salary** — "The documents don't say." (The decline. This
   is the moment the room understands: it won't invent.)
5. **VPN vendor** — declined again, even though the FAQ talks about
   VPN. (Plausible-but-absent: the hard case, handled.)

Then point at the right rail: the documents and their sources
(integration), and the measured-results card (the audit story —
same scores as the README, from the same eval file).

## Recording the 60-second video

Record the browser page, not the terminal: chips 1 → 2 → 4, then a
slow scroll over the documents panel and the scores card. The CLI
appears only in the full-length cut, as the measurement backstage.

## The Sync button and the three sync modes

The page carries a **Sync now** button (hover it for the plain-
language explanation). It runs the P3 sync server-side and re-indexes
in place — the visitor never sees a terminal. It is *guarded*: if any
source errors, the mirror and the index are left untouched and the
failure is shown (the CLI `sync_sources.py` is the operator tool and
behaves differently — it writes what it got and exits 1). An
all-empty pull also leaves the index alone.

| Mode | How | Status |
|---|---|---|
| Manual | The Sync now button (or the CLI) | built in |
| Scheduled | The same sync on a timer — cron / Task Scheduler / systemd timer, hourly or nightly; set once at deployment | built in (deployment config) |
| Event-driven | Drive / Dropbox change notifications trigger a sync within minutes | optional add-on, not in this demo |

In Docker, `fixtures/` is mounted read-only, so the button's mirror
falls back to `results/sources_mirror/` automatically
(`SOURCES_MIRROR_DIR` overrides both).

## Acceptance

- [ ] Page loads at / with the stats line filled (documents, chunks,
      embed mode).
- [ ] All five chips produce the P1-verified answers; declines render
      in the amber style.
- [ ] Documents panel lists every ingested file; after a P3 sync it
      shows source badges.
- [ ] Scores card matches the latest eval JSON exactly.
- [ ] Page works with no network (single file, no external assets).
- [ ] Sync now with no source credentials reports the failures and
      leaves the index untouched; with sources configured it pulls,
      re-indexes, and the documents panel gains the new files with
      source badges.
