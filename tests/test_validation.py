"""Validation suite: the leaky variant MUST fail, the clean one MUST pass.

These are the demo's centerpiece tests. If the leaky variant ever passes
the lookahead check, the harness is broken and the demo is worthless.
"""
import pandas as pd
import pytest

from src.features import build_features
from src.ingest import generate_daily_bars
from src.validation import (check_leakage, check_lookahead,
                            check_overfitting, run_validation, walk_forward)


def _bars():
    bars = generate_daily_bars()
    return bars[bars["symbol"] == "SYN1"].sort_values("ts")


def test_leaky_variant_fails_lookahead():
    leaky = build_features(_bars(), leaky=True)
    result = check_lookahead(leaky, "leaky")
    assert result["status"] == "FAIL"
    assert result["violations"] > 0


def test_clean_variant_passes_lookahead():
    clean = build_features(_bars())
    result = check_lookahead(clean, "clean")
    assert result["status"] == "PASS"
    assert result["violations"] == 0


def test_clean_passes_full_validation_suite():
    v = run_validation(_bars())
    assert v["lookahead_clean"]["status"] == "PASS"
    assert v["lookahead_leaky"]["status"] == "FAIL"
    assert v["leakage"]["status"] == "PASS"
    assert v["overfitting"]["status"] in ("PASS", "WARNING")
    assert len(v["walk_forward"]["folds"]) == 4
    assert v["walk_forward"]["pooled_out_of_sample"]["n_days"] > 0


def test_leakage_check_catches_overlap():
    bars = _bars()
    ok = check_leakage(bars["ts"].iloc[100], bars["ts"].iloc[120])
    assert ok["status"] == "PASS"
    bad = check_leakage(bars["ts"].iloc[120], bars["ts"].iloc[100])
    assert bad["status"] == "FAIL"


def _wf_result(is_sharpe, is_ret, oos_sharpe, oos_ret):
    return {
        "mean_in_sample": {"sharpe": is_sharpe, "total_return": is_ret},
        "pooled_out_of_sample": {"sharpe": oos_sharpe,
                                 "total_return": oos_ret, "n_days": 76},
    }


def test_overfitting_warning_logic():
    # Constructed case: strong in-sample, dead out-of-sample -> warning.
    assert check_overfitting(_wf_result(2.0, 0.20, 0.1, -0.05))["status"] == "WARNING"
    # Healthy case: out-of-sample holds up -> no warning.
    assert check_overfitting(_wf_result(1.0, 0.10, 0.9, 0.08))["status"] == "PASS"


def test_walk_forward_folds_are_time_ordered():
    wf = walk_forward(_bars())
    starts = [f["test_start"] for f in wf["folds"]]
    assert starts == sorted(starts)
    for f in wf["folds"]:
        assert f["test_bars"] == 20
        assert f["in_sample"]["n_trades"] >= 0
    assert wf["pooled_out_of_sample"]["n_days"] == 76
