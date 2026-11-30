#!/usr/bin/env python3
"""Regenerate the synthetic fixture bars (seeded — deterministic).

Run from the repo root:  python scripts/generate_data.py
Writes fixtures/synthetic/daily_bars.csv. The shipped fixture is the
output of this script with the default seed; re-running it must produce
an identical file.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.ingest import generate_daily_bars  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main():
    bars = generate_daily_bars()
    out = ROOT / "fixtures" / "synthetic" / "daily_bars.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    bars.to_csv(out, index=False)
    print(f"wrote {out} — {len(bars)} rows, "
          f"{bars['symbol'].nunique()} symbols, "
          f"{bars['ts'].min()} to {bars['ts'].max()}")


if __name__ == "__main__":
    main()
