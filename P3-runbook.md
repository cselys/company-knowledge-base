# P3 runbook — multi-source sync (Drive / Notion / Dropbox)

Goal: the same corpus, pulled from where documents actually live.
`scripts/sync_sources.py` mirrors every enabled source into
`fixtures/sources_mirror/` with a per-source accounting table and
`results/sync-report.json`; ingest then runs on the mirror unchanged.

Overlay this add-on onto the demo root (same folder layout), then
`pip install -r requirements.txt` and replace `.env.example` values in
your `.env` per source below. Only configure the sources you use —
remove the rest from `KB_SOURCES`.

## 1. Google Drive (service account — no OAuth dance)

1. Google Cloud Console (any project): IAM & Admin → Service Accounts
   → Create. No roles needed for reading shared files.
2. Open the account → Keys → Add key → JSON. Save as
   `keys/gdrive-sa.json` (the add-on's updated `.gitignore` covers
   `keys/` — replace yours with it; the key must never be committed).
3. In Drive: create folder **KB Demo**, drop documents in, then Share
   the folder with the service account's email as **Viewer**.
4. The folder ID is the last segment of its Drive URL.
   `.env`: `GOOGLE_CREDENTIALS_JSON=keys/gdrive-sa.json`,
   `GDRIVE_FOLDER_ID=<id>`.
Google Docs export to .docx, Sheets to .xlsx, Slides to .pdf
automatically; uploaded files download as-is.

## 2. Notion (integration token)

1. notion.so/my-integrations → New integration, workspace = your
   WebSnapFix workspace, copy the token → `.env`: `NOTION_API_KEY=`.
2. Create the demo pages in Notion, then on each page: **··· →
   Connect to → your integration**. Pages not shared are invisible to
   the API — the share list is the scope, by design.
Pages render to .md. Databases are reported as skipped in v1.

## 3. Dropbox (app + refresh token)

1. dropbox.com/developers/apps → Create app → Scoped access → Full
   Dropbox (simpler for a demo) → Permissions tab: enable
   `files.metadata.read` and `files.content.read`.
2. `.env`: `DROPBOX_APP_KEY=`, `DROPBOX_APP_SECRET=` from the app page.
3. Run `python scripts/dropbox_auth.py`, approve in the browser,
   paste the code, and put the printed line in `.env`:
   `DROPBOX_REFRESH_TOKEN=`.
4. Create the folder **/KB Demo** in Dropbox and drop documents in.

## 4. Sync + ingest

```
python scripts/sync_sources.py
python scripts/ingest.py fixtures/sources_mirror
```

Suggested demo split (one provenance per source): Drive holds the
pricing sheet + handbook (as Google-native files), Notion holds the
FAQ + Q3 minutes as pages, Dropbox holds the PDF + the security docx,
the rest stays local. Ask one question per source and show the
citation — that is the integration story, live.

Note on eval integrity: the frozen 30-question set belongs to the
fixture corpus in `fixtures/corpus`. Multi-source sync is a separate
demonstration; don't re-run the eval against the mirror and compare
scores — different assembly, different claim.

## Acceptance

- [ ] Sync table shows a pulled count for every enabled source.
- [ ] Every file NOT pulled appears as skipped (with a reason) or an
      error — nothing unaccounted; `results/sync-report.json` totals
      match the printed table.
- [ ] Ingest on the mirror reconciles (files = manifest rows, chunks
      sum matches), errors [].
- [ ] One question answered from each source, each with the correct
      source file cited.
- [ ] Re-running sync + ingest gives identical counts (deterministic).
- [ ] `python scripts/smoke_sources.py` passes (adapter logic,
      mocked transports — run it any time, no tokens needed).
