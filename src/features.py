"""Point-in-time feature builder.

The one rule that matters: a feature used at bar T may only be computed
from bars at or before T. The builder stamps every feature row with the
timestamp it was knowable at (`asof`); the engine refuses to run if any
`asof` is later than its bar timestamp.

`leaky=True` builds the same features with tomorrow's close shifted in —
a deliberately broken variant, used only to demonstrate that the
validation suite catches it. It is labelled leaky everywhere it appears.
"""
from __future__ import annotations

import pandas as pd


class PointInTimeError(ValueError):
    """Raised when a feature is dated after the bar it would trade on."""


def sma(series, window):
    return series.rolling(window).mean()


def build_features(bars, fast=10, slow=30, leaky=False):
    """SMA crossover features for one symbol's bars.

    Clean: SMAs from closes up to and including bar T, asof == T.
    Leaky: closes shifted one bar into the future, asof == T + 1 bar —
    the feature "knows" tomorrow's close today.
    """
    df = bars.sort_values("ts").reset_index(drop=True).copy()
    close = df["close"]
    if leaky:
        close = close.shift(-1)
        asof = df["ts"] + pd.Timedelta(days=1)
    else:
        asof = df["ts"]
    df["sma_fast"] = sma(close, fast)
    df["sma_slow"] = sma(close, slow)
    df["asof"] = asof
    df["leaky"] = leaky
    return df


def assert_point_in_time(features):
    """Fail loudly if any feature row knows more than its bar timestamp."""
    bad = features[features["asof"] > features["ts"]]
    if len(bad):
        raise PointInTimeError(
            f"{len(bad)} feature rows are dated after their bar "
            f"(asof > ts) — future data leaked into the features.")
