#!/usr/bin/env python3
"""Run the weekly no-model paper-response refresh and deterministic screen.

Papers listed in data/paper_response_known_failures.json are reported as
warnings when their public PDF cannot be fetched. The screen still runs if other
papers fail, but the job then exits 2 so that the new failure is visible.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = ROOT / "data" / "paper_response_evidence" / "last_run_report.json"
KNOWN_FAILURES_PATH = ROOT / "data" / "paper_response_known_failures.json"

# The refresh exits 2 when it completed but could not fetch every paper.
REFRESH_COMPLETED = (0, 2)


def run(command: list[str], accept: tuple[int, ...] = (0,)) -> int:
    code = subprocess.run(command, cwd=ROOT).returncode
    if code not in accept:
        raise subprocess.CalledProcessError(code, command)
    return code


def load_current_report(path: Path, started: datetime) -> dict[str, Any]:
    """Read the refresh report, refusing one left over from an earlier run."""
    report = json.loads(path.read_text(encoding="utf-8"))
    if datetime.fromisoformat(report["started_at"]) < started:
        raise RuntimeError(f"Refresh did not write a new report: {path}")
    return report


def classify_failures(
    errors: list[dict[str, Any]], known: dict[str, str]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Split failures into known and new, and list known papers that now work."""
    failed = {error["paper_id"] for error in errors}
    expected = [error for error in errors if error["paper_id"] in known]
    new = [error for error in errors if error["paper_id"] not in known]
    return expected, new, sorted(set(known) - failed)


def main() -> int:
    started = datetime.now(timezone.utc)
    known = json.loads(KNOWN_FAILURES_PATH.read_text(encoding="utf-8"))["papers"]
    run([
        sys.executable,
        "scripts/paper_response_evidence.py",
        "refresh",
        "--browser-resolve",
        "auto",
    ], accept=REFRESH_COMPLETED)
    report = load_current_report(REPORT_PATH, started)
    expected, new, no_longer_failing = classify_failures(report["errors"], known)
    run([sys.executable, "scripts/screen_paper_response_matches.py"])
    print(json.dumps({
        "status": "new_fetch_failures" if new else "ok",
        "started_at": started.isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "model_calls": 0,
        "steps": ["public_endpoint_refresh", "deterministic_suggestion_change_screen"],
        "papers_total": report["papers_total"],
        "known_fetch_failures": len(expected),
        "known_failures_no_longer_failing": no_longer_failing,
        "new_fetch_failures": new,
    }, indent=2))
    return 2 if new else 0


if __name__ == "__main__":
    raise SystemExit(main())
