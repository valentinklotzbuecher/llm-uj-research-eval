"""The memory test's stored answers are complete and give the stored result. Sends nothing."""
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
ANSWERS = ROOT / "results" / "20261227_memory_test"


class MemoryTest(unittest.TestCase):
    def test_answers_are_complete(self):
        for path in sorted(ANSWERS.glob("*.jsonl")):
            answers = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            questions = {(a["kind"], a["title"], a["evaluated"]) for a in answers}
            self.assertEqual((len(answers), len(questions)), (174, 174), path.name)
            self.assertFalse([a["title"] for a in answers if a["problem"]], path.name)

    def test_script_gives_the_stored_result(self):
        stored = (ANSWERS / "summary.txt").read_text(encoding="utf-8")
        run = subprocess.run([sys.executable, "scripts/memory_test.py"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("696 of 696 questions done", run.stdout)
        self.assertEqual(run.stdout.split("\n", 1)[1].strip(), stored.strip())


if __name__ == "__main__":
    unittest.main()
