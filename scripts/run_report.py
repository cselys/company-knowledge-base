#!/usr/bin/env python3
"""Run the full demo report. Equivalent to `python -m demo run`."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.report import build_report, print_report  # noqa: E402

if __name__ == "__main__":
    print_report(build_report())
