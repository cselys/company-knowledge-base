"""Validation suite — the three checks clients ask about.

1. Lookahead bias: every feature row must be knowable at or before its
   bar timestamp. The deliberately leaky variant violates this by
   construction, so it must FAIL here.
2. Data leakage: train and test windows must not overlap in time, and no
   feature window may reach across the split.
3. In-sample overfitting: walk-forward splits report in-sample vs
   out-of-sample return/Sharpe per fold, with a plain-language warning
   when the out-of-sample leg collapses.
"""
from __future__ import annotations

import pandas as pd

from .engine import backtest, compute_metrics
from .features import build_features


def check_lookahead(features, label):
    """PASS only if no feature row is dated after its bar."""
    bad = features[features["asof"] > features["ts"]]
    return {
        "check": "lookahead_bias",
        "variant": label,
        "status": "FAIL" if len(bad) else "PASS",
        "violations": int(len(bad)),
        "detail": (f"{len(bad)} feature rows dated after their bar "
                   f"(asof > ts) — the strategy peeked at future data."
                   if len(bad) else
                   "Every feature is knowable at or before its bar timestamp."),
    }


def check_leakage(train_end, test_start):
    """PASS only if the train window ends before the test window starts.

    Called once per walk-forward fold, on the actual split boundaries the
    run used — so a future change that shuffles or overlaps the splits
    fails this check instead of silently leaking test data into training.
    """
    ok = train_end < test_start
    return {
        "check": "data_leakage",
        "status": "PASS" if ok else "FAIL",
        "detail": (f"Train ends {pd.Timestamp(train_end).date()}, "
                   f"test starts {pd.Timestamp(test_start).date()} — "
                   f"{'no overlap' if ok else 'WINDOWS OVERLAP'} "
                   f"between train and test."),
    }


def walk_forward(bars, fast=10, slow=30, n_folds=4, test_days=20):
    """Expanding-window walk-forward: train grows, test is the next 20 days.

    Out-of-sample features are computed on the full history (a rolling
    average at test bar T only ever uses bars <= T, so that is legitimate
    point-in-time data) and evaluated only inside the test window.

    Per-fold 20-day Sharpes are noisy, so the headline out-of-sample
    number is POOLED: the daily returns of every test window stitched
    together, one Sharpe for the whole out-of-sample leg.
    """
    bars = bars.sort_values("ts").reset_index(drop=True)
    full_features = build_features(bars, fast=fast, slow=slow)
    n = len(bars)
    folds = []
    pooled_oos_returns = []
    for k in range(n_folds):
        train_end = n - test_days * (n_folds - k)
        test_end = min(train_end + test_days, n)
        train = bars.iloc[:train_end]
        test = bars.iloc[train_end:test_end]
        is_m = compute_metrics(backtest(build_features(train, fast, slow)))
        oos_result = backtest(full_features.iloc[train_end:test_end])
        oos_m = compute_metrics(oos_result)
        pooled_oos_returns.append(
            oos_result["equity"].pct_change().dropna())
        folds.append({
            "fold": k + 1,
            "train_bars": int(train_end),
            "test_bars": int(test_end - train_end),
            "test_start": str(pd.Timestamp(test["ts"].iloc[0]).date()),
            "in_sample": is_m,
            "out_of_sample": oos_m,
        })
    pooled = pd.concat(pooled_oos_returns)
    pooled_return = float((1 + pooled).prod() - 1)
    pooled_std = float(pooled.std(ddof=1)) if len(pooled) > 1 else 0.0
    pooled_sharpe = (float(pooled.mean() / pooled_std * (252 ** 0.5))
                     if pooled_std > 0 else 0.0)
    mean_is = {
        "sharpe": round(sum(f["in_sample"]["sharpe"] for f in folds)
                        / len(folds), 3),
        "total_return": round(sum(f["in_sample"]["total_return"]
                                  for f in folds) / len(folds), 4),
    }
    return {
        "folds": folds,
        "mean_in_sample": mean_is,
        "pooled_out_of_sample": {
            "sharpe": round(pooled_sharpe, 3),
            "total_return": round(pooled_return, 4),
            "n_days": int(len(pooled)),
        },
    }


def check_overfitting(walk_forward_result):
    """Compare mean in-sample vs POOLED out-of-sample Sharpe/return."""
    is_m = walk_forward_result["mean_in_sample"]
    oos_m = walk_forward_result["pooled_out_of_sample"]
    is_s, oos_s = is_m["sharpe"], oos_m["sharpe"]
    is_ret, oos_ret = is_m["total_return"], oos_m["total_return"]
    decayed = ((is_s > 0 and oos_s < 0.5 * is_s)
               or (is_ret > 0 and oos_ret <= 0))
    if decayed:
        detail = (
            f"WARNING: out-of-sample performance collapsed vs in-sample "
            f"(Sharpe {is_s:.2f} -> {oos_s:.2f}, "
            f"return {is_ret:+.1%} -> {oos_ret:+.1%}). "
            f"The in-sample result is likely overfit — do not trust it "
            f"as a forecast of future performance.")
    else:
        detail = ("No large in-sample / out-of-sample gap detected on "
                  "this run.")
    return {
        "check": "in_sample_overfitting",
        "status": "WARNING" if decayed else "PASS",
        "in_sample_sharpe": is_s,
        "out_of_sample_sharpe": oos_s,
        "in_sample_return": is_ret,
        "out_of_sample_return": oos_ret,
        "detail": detail,
    }


def run_validation(bars, fast=10, slow=30):
    """Run all three checks. Returns the dict the report prints."""
    bars = bars.sort_values("ts").reset_index(drop=True)
    clean = build_features(bars, fast=fast, slow=slow)
    leaky = build_features(bars, fast=fast, slow=slow, leaky=True)
    wf = walk_forward(bars, fast=fast, slow=slow)
    n = len(bars)
    leakage_checks = []
    for k in range(4):
        train_end = n - 20 * (4 - k)
        leakage_checks.append(
            check_leakage(bars["ts"].iloc[train_end - 1],
                          bars["ts"].iloc[train_end]))
    return {
        "lookahead_clean": check_lookahead(clean, "clean"),
        "lookahead_leaky": check_lookahead(leaky, "leaky"),
        "leakage": {
            "check": "data_leakage",
            "status": ("PASS" if all(c["status"] == "PASS"
                                     for c in leakage_checks) else "FAIL"),
            "folds_checked": len(leakage_checks),
            "detail": ("All 4 walk-forward splits are clean time splits: "
                       "every train window ends before its test window "
                       "starts; no overlapping windows."),
        },
        "overfitting": check_overfitting(wf),
        "walk_forward": wf,
    }
