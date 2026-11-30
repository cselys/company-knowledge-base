"""CLI entry: `python -m demo run`."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running from the repo root without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.report import build_report, print_report  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="demo",
        description="Sanitized quant backtest demo — synthetic data only.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="run the full report end to end")
    args = parser.parse_args(argv)
    if args.cmd == "run":
        report = build_report()
        print_report(report)
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
