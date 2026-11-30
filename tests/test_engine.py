"""Engine: no same-bar execution, costs applied, position capped."""
import numpy as np
import pandas as pd
import pytest

from src.engine import backtest, compute_metrics
from src.features import build_features
from src.ingest import generate_daily_bars


def _bars():
    bars = generate_daily_bars()
    return bars[bars["symbol"] == "SYN1"].sort_values("ts")


def test_no_same_bar_execution():
    # Every trade's entry is the open of the bar AFTER its signal bar:
    # entry_ts is always strictly later than the bar whose close produced
    # the signal (the signal bar is entry bar - 1 business day).
    result = backtest(build_features(_bars()))
    feats = build_features(_bars())
    ts = feats["ts"].reset_index(drop=True)
    for t in result["trades"]:
        entry_idx = ts[ts == t["entry_ts"]].index[0]
        assert entry_idx >= 1
        # The signal that caused this entry was computed at the close of
        # the previous bar — the entry bar's own close played no part.
        assert result["positions"][entry_idx] == 1
        assert result["positions"][entry_idx - 1] == 0


def test_engine_refuses_leaky_features():
    with pytest.raises(Exception):
        backtest(build_features(_bars(), leaky=True))


def test_costs_reduce_returns():
    feats = build_features(_bars())
    free = compute_metrics(backtest(feats, cost_bps=0, slippage_bps=0))
    pricey = compute_metrics(backtest(feats, cost_bps=50, slippage_bps=50))
    assert free["n_trades"] == pricey["n_trades"]
    assert pricey["total_return"] < free["total_return"]


def test_position_never_exceeds_cap():
    result = backtest(build_features(_bars()))
    assert set(np.unique(result["positions"])) <= {0, 1}


def test_metrics_are_sane():
    m = compute_metrics(backtest(build_features(_bars())))
    assert m["n_trades"] > 0
    assert 0.0 <= m["win_rate"] <= 1.0
    assert m["max_drawdown"] <= 0.0
    assert isinstance(m["sharpe"], float)


def test_flat_when_fast_never_above_slow():
    # Falling straight line: fast SMA stays below slow SMA -> no trades.
    bars = pd.DataFrame({
        "ts": pd.bdate_range("2025-01-02", periods=60),
        "open": np.linspace(100, 40, 60),
        "high": np.linspace(101, 41, 60),
        "low": np.linspace(99, 39, 60),
        "close": np.linspace(100, 40, 60),
        "volume": 100_000,
    })
    m = compute_metrics(backtest(build_features(bars)))
    assert m["n_trades"] == 0
    assert m["total_return"] == 0.0
