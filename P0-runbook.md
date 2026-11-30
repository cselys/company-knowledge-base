# P0 runbook — generate data + run the report

Goal: the one-command report runs end to end on a fresh machine and
produces `results/report.json` with the clean and leaky backtests
side by side.

## Steps

1. `pip install -r requirements.txt` (numpy, pandas, pytest).
   Python 3.11+; no keys, no APIs, $0.
2. Optional: `python scripts/generate_data.py` — regenerates
   `fixtures/synthetic/daily_bars.csv` from the seeded generator.
   Re-running it must produce an identical file (same seed).
3. `python -m demo run` (or `python scripts/run_report.py`).
   - ingestion demo: 23,400 simulated 1-second ticks → 390
     one-minute bars, counts reconciled;
   - clean backtest (point-in-time) and leaky backtest (tomorrow's
     close shifted in) on all 4 synthetic symbols;
   - validation suite + walk-forward, printed and written to
     `results/report.json`.

## Acceptance

- [ ] Report completes in under 2 minutes (smoke test: < 1 second).
- [ ] Ingestion reconciled: 23,400 ticks → 390 bars, no OHLC violation.
- [ ] Clean backtest: 12 trades, win rate 62.5%, total return +14.59%,
      Sharpe 0.80, max drawdown −20.40%.
- [ ] Leaky backtest beats clean on every metric (return +23.34%,
      Sharpe 1.18) — and is marked INVALID.
- [ ] `results/report.json` exists and its `note` says the numbers are
      synthetic and illustrative.
