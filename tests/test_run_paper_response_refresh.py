import contextlib
import importlib.util
import io
import json
import pathlib
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock


SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run_paper_response_refresh.py"
SPEC = importlib.util.spec_from_file_location("run_paper_response_refresh", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(MODULE)


class PaperResponseRefreshRunnerTests(unittest.TestCase):
    def run_main(self, failing, refresh_code=2, report_age=timedelta(0), screen_code=0):
        """Run main() with fake steps; return (exit code, steps run, summary)."""
        steps = []
        with tempfile.TemporaryDirectory() as folder:
            report_path = pathlib.Path(folder) / "last_run_report.json"
            known_path = pathlib.Path(folder) / "known.json"
            known_path.write_text(json.dumps({"papers": {"paper-a": "403", "paper-b": "403"}}))

            def fake_run(command, cwd=None):
                step = pathlib.Path(command[1]).stem
                steps.append(step)
                if step == "screen_paper_response_matches":
                    return subprocess.CompletedProcess(command, screen_code)
                report_path.write_text(json.dumps({
                    "started_at": (datetime.now(timezone.utc) - report_age).isoformat(),
                    "papers_total": 3,
                    "errors": [{"paper_id": paper, "error": "403"} for paper in failing],
                }))
                return subprocess.CompletedProcess(command, refresh_code)

            output = io.StringIO()
            with mock.patch.object(MODULE, "REPORT_PATH", report_path), \
                    mock.patch.object(MODULE, "KNOWN_FAILURES_PATH", known_path), \
                    mock.patch.object(MODULE.subprocess, "run", fake_run), \
                    contextlib.redirect_stdout(output):
                try:
                    code = MODULE.main()
                except Exception as error:
                    return error, steps, None
        return code, steps, json.loads(output.getvalue())

    def test_known_failures_are_warnings_and_screen_runs(self):
        code, steps, summary = self.run_main(["paper-a", "paper-b"])
        self.assertEqual(code, 0)
        self.assertIn("screen_paper_response_matches", steps)
        self.assertEqual(summary["status"], "ok")
        self.assertEqual(summary["known_fetch_failures"], 2)

    def test_new_failure_still_screens_but_exits_nonzero(self):
        code, steps, summary = self.run_main(["paper-a", "paper-new"])
        self.assertEqual(code, 2)
        self.assertIn("screen_paper_response_matches", steps)
        self.assertEqual([e["paper_id"] for e in summary["new_fetch_failures"]], ["paper-new"])
        self.assertEqual(summary["known_failures_no_longer_failing"], ["paper-b"])

    def test_refresh_crash_stops_the_job(self):
        error, steps, _ = self.run_main([], refresh_code=1)
        self.assertIsInstance(error, subprocess.CalledProcessError)
        self.assertNotIn("screen_paper_response_matches", steps)

    def test_stale_report_stops_the_job(self):
        error, steps, _ = self.run_main(["paper-a"], report_age=timedelta(days=7))
        self.assertIsInstance(error, RuntimeError)
        self.assertNotIn("screen_paper_response_matches", steps)

    def test_screen_failure_stops_the_job(self):
        error, _, _ = self.run_main(["paper-a"], screen_code=1)
        self.assertIsInstance(error, subprocess.CalledProcessError)


if __name__ == "__main__":
    unittest.main()
