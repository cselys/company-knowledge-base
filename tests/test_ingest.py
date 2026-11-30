"""Ingestion: tick simulator -> minute bars -> SQLite store."""
import pandas as pd

from src.ingest import (generate_daily_bars, load_bars,
                        simulate_ticks, store_bars, ticks_to_minute_bars)


def test_daily_bars_deterministic():
    a = generate_daily_bars(seed=7)
    b = generate_daily_bars(seed=7)
    pd.testing.assert_frame_equal(a, b)


def test_daily_bars_shape_and_validity():
    bars = generate_daily_bars()
    assert set(bars["symbol"]) == {"SYN1", "SYN2", "SYN3", "SYN4"}
    assert len(bars) == 4 * 240
    assert (bars["low"] <= bars["close"]).all()
    assert (bars["close"] <= bars["high"]).all()
    assert (bars["low"] <= bars["open"]).all()
    assert (bars["open"] <= bars["high"]).all()
    assert (bars["volume"] > 0).all()
    # No gaps inside a symbol's business-day series.
    for _, g in bars.groupby("symbol"):
        assert g["ts"].is_monotonic_increasing
        assert g["ts"].nunique() == 240


def test_tick_to_minute_bars_reconciles():
    ticks = simulate_ticks("SYN1", "2025-01-02", seed=7)
    assert len(ticks) == 23_400  # 6.5 hours of 1-second ticks
    bars = ticks_to_minute_bars(ticks)
    assert len(bars) == 390
    assert (bars["low"] <= bars["close"]).all()
    assert (bars["close"] <= bars["high"]).all()
    assert (bars["volume"] > 0).all()


def test_sqlite_roundtrip(tmp_path):
    bars = generate_daily_bars()
    db = tmp_path / "bars.db"
    store_bars(db, bars)
    loaded = load_bars(db, "SYN2")
    assert len(loaded) == 240
    assert loaded["symbol"].unique().tolist() == ["SYN2"]
    pd.testing.assert_frame_equal(
        loaded.reset_index(drop=True),
        bars[bars["symbol"] == "SYN2"].reset_index(drop=True))
