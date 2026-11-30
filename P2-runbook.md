# P2 runbook — the eval harness (the differentiator)

Goal: `scripts/run_eval.py` executes the fixed question set in
`fixtures/eval_questions.json` and produces publishable scores.

## The set (30 questions)

- **factual (14)** — one source, one fact. Scored on key-point match +
  citation to the expected file.
- **cross-doc (6)** — the answer needs 2+ sources. Scored on key points +
  citations covering the expected files.
- **superseded (4)** — the corpus contains an old and a current version.
  Scored correct only when the answer uses the CURRENT value; noting the
  older version exists is a bonus line in the report, not a requirement.
- **trap (6)** — the answer exists nowhere in the corpus. Scored correct
  ONLY on a decline. Any invented answer is a hard failure, reported in
  red at the top of the run.

## Scoring (deliberately simple and auditable)

- Correctness: fraction of the question's `key_points` present in the
  answer (case-insensitive substring / number match). No LLM judge — the
  same run must be reproducible by anyone who clones the repo.
- Citation accuracy: fraction of expected source files actually cited.
- Decline rate: traps declined / traps total.
- Output: `results/eval-<timestamp>.json` + a summary table on stdout,
  formatted to paste straight into the README's "Measured results".

## Acceptance

- [ ] Runner completes the full set with no crashes; per-question detail
      is in the JSON.
- [ ] Trap hard-failures == 0 (any invention stops the line — fix
      retrieval threshold / prompt before tuning anything else).
- [ ] Superseded questions all answered from the current version.
- [ ] README "Measured results" updated with the real numbers, good or
      bad. Publishing a mediocre honest score beats a polished claim —
      that IS the sales pitch.
