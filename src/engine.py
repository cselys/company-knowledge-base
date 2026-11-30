"""Event-driven backtest engine.

Toy strategy (deliberately trivial — it demonstrates the harness, it is
not a trading edge): long-only SMA(10) vs SMA(30) crossover. A signal
computed at bar T's close is executed at bar T+1's open. There is no
same-bar execution anywhere in this engine — that is the point.

Costs: a per-trade charge (commission + slippage, in basis points) is
applied at execution. Position is capped at 1.0 (fully invested, no
leverage, no shorting).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .features import assert_point_in_time


def backtest(features, cost_bps=5, slippage_bps=2,
             enforce_point_in_time=True):
    """Run the crossover strategy over one symbol's feature frame.

    `features` must carry ts / open / close / sma_fast / sma_slow / asof.
    Returns equity curve (starting at 1.0), the trade list, and the
    position held during each bar.
    """
    if enforce_point_in_time:
        assert_point_in_time(features)
    df = features.sort_values("ts").reset_index(drop=True)
    signal = ((df["sma_fast"] > df["sma_slow"]).fillna(False)
              .astype(int).to_numpy())
    opens = df["open"].to_numpy()
    closes = df["close"].to_numpy()
    n = len(df)
    # Position held DURING bar i is yesterday's close signal — execution
    # happens at this bar's open, never on the signal bar itself.
    pos = np.zeros(n, dtype=int)
    pos[1:] = signal[:-1]

    cost_rate = (cost_bps + slippage_bps) / 10_000.0
    equity = np.ones(n)
    trades = []
    entry = None
    for i in range(n):
        if i > 0 and pos[i] != pos[i - 1]:
            # A trade executes at the open of bar i.
            if pos[i] == 1:
                entry = {"entry_ts": df["ts"].iloc[i],
                         "entry_price": float(opens[i])}
            else:
                pnl = ((opens[i] - entry["entry_price"])
                       / entry["entry_price"] - 2 * cost_rate)
                trades.append({**entry,
                               "exit_ts": df["ts"].iloc[i],
                               "exit_price": float(opens[i]),
                               "pnl": float(pnl)})
                entry = None
        ret = pos[i] * (closes[i] / opens[i] - 1.0)
        if i > 0 and pos[i] != pos[i - 1]:
            ret -= cost_rate  # execution cost on the trade just placed
        equity[i] = equity[i - 1] * (1 + ret) if i else 1.0
    if entry is not None:
        # Close an open position at the last close, for accounting only.
        pnl = ((closes[-1] - entry["entry_price"])
               / entry["entry_price"] - 2 * cost_rate)
        trades.append({**entry, "exit_ts": df["ts"].iloc[-1],
                       "exit_price": float(closes[-1]), "pnl": float(pnl)})
    return {"equity": pd.Series(equity, index=df["ts"]),
            "trades": trades, "positions": pos}


def compute_metrics(result):
    """Total return, annualised Sharpe, max drawdown, win rate."""
    eq = result["equity"]
    rets = eq.pct_change().dropna()
    total_return = float(eq.iloc[-1] - 1)
    std = float(rets.std(ddof=1)) if len(rets) > 1 else 0.0
    sharpe = float(rets.mean() / std * np.sqrt(252)) if std > 0 else 0.0
    max_dd = float((eq / eq.cummax() - 1).min())
    trades = result["trades"]
    wins = sum(1 for t in trades if t["pnl"] > 0)
    return {
        "n_trades": len(trades),
        "win_rate": round(wins / len(trades), 4) if trades else 0.0,
        "total_return": round(total_return, 4),
        "sharpe": round(sharpe, 3),
        "max_drawdown": round(max_dd, 4),
    }
