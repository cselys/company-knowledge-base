# P1 runbook — validation suite + walk-forward

Goal: prove the harness catches cheating and measures overfitting —
the centerpiece of the demo.

## Steps

1. `pytest` — 21 tests, all passing.
2. Read the `[validation]` block of `python -m demo run`:
   - lookahead, clean → PASS (0 violations);
   - lookahead, leaky → FAIL (240 violations — every feature row
     dated after its bar);
   - data leakage → PASS (all 4 walk-forward splits are clean
     time splits);
   - in-sample overfitting → WARNING with the plain-language decay
     message (mean in-sample Sharpe 0.86 → pooled out-of-sample
     0.39; return +6.2% → +1.9%).

## Acceptance

- [ ] `pytest` passes (21 tests, including the leaky-must-fail test).
- [ ] The engine refuses leaky features by default
      (`test_engine_refuses_leaky_features`); the report's leaky P&L
      is produced only with the guard deliberately switched off, and
      is labelled INVALID everywhere it appears.
- [ ] The leakage test proves an overlapping train/test split fails
      (`test_leakage_check_catches_overlap`).
- [ ] The overfitting warning logic is unit-tested with constructed
      folds (strong in-sample / dead out-of-sample → WARNING;
      out-of-sample holding up → PASS).
- [ ] Walk-forward: 4 folds, time-ordered test windows, pooled
      out-of-sample (76 days stitched) reported as the headline —
      not a mean of noisy 20-day Sharpes.
