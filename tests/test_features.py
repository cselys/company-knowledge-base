"""Features: point-in-time discipline is enforced, not assumed."""
import pytest

from src.features import (PointInTimeError, assert_point_in_time,
                          build_features)
from src.ingest import generate_daily_bars


def _bars():
    bars = generate_daily_bars()
    return bars[bars["symbol"] == "SYN1"].sort_values("ts")


def test_clean_features_knowable_at_bar_time():
    f = build_features(_bars())
    assert (f["asof"] == f["ts"]).all()
    assert_point_in_time(f)  # must not raise


def test_leaky_features_peek_one_bar_ahead():
    f = build_features(_bars(), leaky=True)
    assert (f["asof"] > f["ts"]).all()
    with pytest.raises(PointInTimeError):
        assert_point_in_time(f)


def test_sma_uses_only_past_bars():
    # SMA(10) at row 9 is the mean of closes 0..9 — nothing later.
    bars = _bars().reset_index(drop=True)
    f = build_features(bars, fast=10, slow=30)
    expected = bars["close"].iloc[:10].mean()
    assert abs(f["sma_fast"].iloc[9] - expected) < 1e-9
    # And it is NaN before the window is full.
    assert f["sma_fast"].iloc[:9].isna().all()
