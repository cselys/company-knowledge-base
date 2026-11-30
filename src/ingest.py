"""Synthetic market-data ingestion demo.

Pattern borrowed from real scanner/collector work, data fully synthetic:
a WebSocket-style tick stream -> 1-second ticks -> 1-minute OHLCV bars ->
SQLite store. Nothing here touches a real feed, a real symbol, or a real
price. Every number comes from a seeded generator, so a re-run reproduces
the same bars bit for bit.
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

SYMBOLS = ["SYN1", "SYN2", "SYN3", "SYN4"]  # synthetic symbols, not tickers


def generate_daily_bars(symbols=SYMBOLS, n_days=240, seed=7,
                        start="2025-01-02"):
    """Seeded daily OHLCV bars.

    Regime 1 (first half): gentle uptrend, low volatility — a moving
    average rule looks respectable here. Regime 2 (second half): flat
    and choppy — the same rule whipsaws. The regime change is deliberate:
    it is what makes the walk-forward out-of-sample decay visible.
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start=start, periods=n_days)
    frames = []
    for sym in symbols:
        half = n_days // 2
        drift = np.where(np.arange(n_days) < half, 0.002, -0.001)
        vol = np.where(np.arange(n_days) < half, 0.005, 0.025)
        rets = rng.normal(drift, vol)
        close = 100.0 * np.exp(np.cumsum(rets))
        prev_close = np.concatenate([[100.0], close[:-1]])
        open_ = prev_close * np.exp(rng.normal(0, 0.001, n_days))
        span = close * rng.uniform(0.003, 0.008, n_days)
        high = np.maximum(open_, close) + span * 0.4
        low = np.minimum(open_, close) - span * 0.4
        volume = rng.integers(50_000, 200_001, n_days)
        frames.append(pd.DataFrame({
            "symbol": sym, "ts": dates, "open": open_, "high": high,
            "low": low, "close": close, "volume": volume,
        }))
    return pd.concat(frames, ignore_index=True)


def simulate_ticks(symbol, date, seed=7, seconds=23_400):
    """One simulated trading session of 1-second ticks (6.5 hours)."""
    rng = np.random.default_rng(seed)
    price = 100.0 * np.exp(np.cumsum(rng.normal(0, 0.0004, seconds)))
    ts = pd.date_range(
        start=pd.Timestamp(date) + pd.Timedelta(hours=9, minutes=30),
        periods=seconds, freq="s")
    size = rng.integers(1, 101, seconds)
    return pd.DataFrame({"symbol": symbol, "ts": ts, "price": price,
                         "size": size})


def ticks_to_minute_bars(ticks):
    """Aggregate 1-second ticks into 1-minute OHLCV bars."""
    ticks = ticks.set_index("ts")
    bars = ticks["price"].resample("1min").ohlc()
    bars["volume"] = ticks["size"].resample("1min").sum()
    bars = bars.reset_index()
    bars.insert(0, "symbol", ticks["symbol"].iloc[0])
    return bars[["symbol", "ts", "open", "high", "low", "close", "volume"]]


def store_bars(db_path, bars):
    with sqlite3.connect(db_path) as conn:
        bars.to_sql("bars", conn, if_exists="replace", index=False)


def load_bars(db_path, symbol=None):
    with sqlite3.connect(db_path) as conn:
        query = "SELECT * FROM bars"
        params = ()
        if symbol:
            query += " WHERE symbol = ?"
            params = (symbol,)
        query += " ORDER BY ts"
        return pd.read_sql(query, conn, params=params,
                           parse_dates=["ts"])
