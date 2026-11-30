"""End-to-end: the one-command report runs and writes report.json."""
import json
import time
from pathlib import Path

from src.report import build_report

ROOT = Path(__file__).resolve().parents[1]


def test_report_end_to_end(tmp_path):
    start = time.time()
    report = build_report(out_dir=tmp_path)
    elapsed = time.time() - start
    assert elapsed < 120, f"report took {elapsed:.1f}s, budget is 120s"
    assert (tmp_path / "report.json").exists()
    saved = json.loads((tmp_path / "report.json").read_text())
    assert saved["clean"]["n_trades"] > 0
    assert saved["leaky"]["n_trades"] > 0
    assert saved["validation"]["lookahead_clean"]["status"] == "PASS"
    assert saved["validation"]["lookahead_leaky"]["status"] == "FAIL"
    assert saved["validation"]["leakage"]["status"] == "PASS"
    assert saved["ingestion"]["reconciled"] is True
    assert "SYNTHETIC" in saved["note"]


def test_leaky_looks_better_but_is_invalid():
    """The demo's whole point: the leak inflates the numbers, and the
    harness still refuses to bless them."""
    report = build_report(out_dir=Path("/tmp") / "qb-smoke")
    assert report["leaky"]["total_return"] > report["clean"]["total_return"]
    assert "INVALID" in report["leaky"]["note"]
