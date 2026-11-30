"""One-command report: ingest demo + clean vs leaky backtests + validation.

`python -m demo run` runs the whole thing end to end on synthetic data
and writes results/report.json. The leaky variant is executed with the
point-in-time guard deliberately switched off — that is the only way to
SHOW its inflated P&L — and the validation suite then flags it as
INVALID. Never run a strategy with the guard off outside this demo.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .engine import backtest, compute_metrics
from .features import build_features
from .ingest import (SYMBOLS, generate_daily_bars, simulate_ticks,
                     ticks_to_minute_bars)
from .validation import run_validation

ROOT = Path(__file__).resolve().parents[1]
FIXTURE_CSV = ROOT / "fixtures" / "synthetic" / "daily_bars.csv"
RESULTS_DIR = ROOT / "results"


def _avg_metrics(metrics_list):
    keys = ["n_trades", "win_rate", "total_return", "sharpe", "max_drawdown"]
    out = {}
    for k in keys:
        vals = [m[k] for m in metrics_list]
        out[k] = round(sum(vals) / len(vals), 4) if k != "n_trades" else int(sum(vals))
    return out


def build_report(fixture_csv=FIXTURE_CSV, out_dir=RESULTS_DIR):
    bars = pd.read_csv(fixture_csv, parse_dates=["ts"])
    per_symbol = {}
    clean_metrics, leaky_metrics = [], []
    for sym in SYMBOLS:
        sym_bars = bars[bars["symbol"] == sym].sort_values("ts")
        clean = compute_metrics(backtest(build_features(sym_bars)))
        # DELIBERATELY UNSAFE: guard off, only to display the leak.
        leaky = compute_metrics(backtest(
            build_features(sym_bars, leaky=True),
            enforce_point_in_time=False))
        per_symbol[sym] = {"clean": clean, "leaky": leaky}
        clean_metrics.append(clean)
        leaky_metrics.append(leaky)

    # Ingestion demo: one simulated session of 1-second ticks -> 1-min bars.
    ticks = simulate_ticks("SYN1", "2025-01-02", seed=7)
    minute_bars = ticks_to_minute_bars(ticks)
    ingestion = {
        "session_symbol": "SYN1",
        "ticks_generated": int(len(ticks)),
        "minute_bars": int(len(minute_bars)),
        "bars_expected": 390,
        "reconciled": bool(
            len(minute_bars) == 390
            and (minute_bars["low"] <= minute_bars["close"]).all()
            and (minute_bars["close"] <= minute_bars["high"]).all()
            and (minute_bars["low"] <= minute_bars["open"]).all()
            and (minute_bars["open"] <= minute_bars["high"]).all()),
    }

    # Validation + walk-forward on the flagship symbol.
    flagship = bars[bars["symbol"] == "SYN1"].sort_values("ts")
    validation = run_validation(flagship)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "note": ("ALL NUMBERS ARE SYNTHETIC AND ILLUSTRATIVE. No real "
                 "market data, no real symbols, no trading-performance "
                 "claim. The strategy is a toy SMA crossover that exists "
                 "only to demonstrate the harness."),
        "data": {
            "symbols": SYMBOLS,
            "bars_per_symbol": int(len(flagship)),
            "date_range": [str(flagship["ts"].iloc[0].date()),
                           str(flagship["ts"].iloc[-1].date())],
            "strategy": "long-only SMA(10) vs SMA(30) crossover, "
                        "signal at close, execution at next open, "
                        "5 bps commission + 2 bps slippage per trade",
        },
        "ingestion": ingestion,
        "clean": _avg_metrics(clean_metrics),
        "leaky": {**_avg_metrics(leaky_metrics),
                  "note": "INVALID — caught by the lookahead check. "
                          "Shown only to prove the harness catches it."},
        "per_symbol": per_symbol,
        "validation": validation,
    }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "report.json", "w") as f:
        json.dump(report, f, indent=2, default=str)
    return report


def _pct(x):
    return f"{x:+.2%}"


def print_report(report):
    print("=" * 68)
    print("QUANT BACKTEST DEMO — synthetic data only, illustrative numbers")
    print("=" * 68)
    d = report["data"]
    print(f"\nData: {len(d['symbols'])} synthetic symbols "
          f"({', '.join(d['symbols'])}), {d['bars_per_symbol']} daily bars "
          f"each, {d['date_range'][0]} to {d['date_range'][1]}")
    print(f"Strategy: {d['strategy']}")
    ing = report["ingestion"]
    print(f"\n[ingestion] {ing['ticks_generated']:,} simulated 1-second ticks "
          f"-> {ing['minute_bars']} 1-minute bars "
          f"(expected {ing['bars_expected']}) — "
          f"{'RECONCILED' if ing['reconciled'] else 'MISMATCH — CHECK'}")

    def _block(title, m, invalid=False):
        print(f"\n[{title}]" + ("  <-- INVALID, see validation" if invalid else ""))
        print(f"  trades:        {m['n_trades']}")
        print(f"  win rate:      {m['win_rate']:.1%}")
        print(f"  total return:  {_pct(m['total_return'])}")
        print(f"  Sharpe:        {m['sharpe']:.2f}")
        print(f"  max drawdown:  {m['max_drawdown']:.2%}")

    _block("clean backtest (point-in-time; metrics averaged across "
           "4 symbols, trades summed)", report["clean"])
    _block("leaky backtest (tomorrow's close shifted in — same strategy)",
           report["leaky"], invalid=True)

    v = report["validation"]
    print("\n[validation]")
    for key in ("lookahead_clean", "lookahead_leaky", "leakage"):
        c = v[key]
        print(f"  {c['check']:22s} {c.get('variant', ''):6s} "
              f"{c['status']:7s} — {c['detail']}")
    o = v["overfitting"]
    print(f"  {'in_sample_overfitting':22s} {'':6s} {o['status']:7s} — "
          f"{o['detail']}")
    print("\n  walk-forward folds (SYN1, in-sample -> out-of-sample):")
    for f in v["walk_forward"]["folds"]:
        print(f"    fold {f['fold']}: test from {f['test_start']} — "
              f"IS Sharpe {f['in_sample']['sharpe']:+.2f} / "
              f"return {_pct(f['in_sample']['total_return'])}  ->  "
              f"OOS Sharpe {f['out_of_sample']['sharpe']:+.2f} / "
              f"return {_pct(f['out_of_sample']['total_return'])}")
    pooled = v["walk_forward"]["pooled_out_of_sample"]
    mean_is = v["walk_forward"]["mean_in_sample"]
    print("  (Per-fold 20-day Sharpes are noisy — the pooled line is the "
          "headline.)")
    print(f"  pooled out-of-sample ({pooled['n_days']} days stitched): "
          f"Sharpe {pooled['sharpe']:+.2f} / return "
          f"{_pct(pooled['total_return'])} vs mean in-sample Sharpe "
          f"{mean_is['sharpe']:+.2f} / return {_pct(mean_is['total_return'])}")
    print(f"\nReport written to results/report.json")
    print("=" * 68)
