"""Run the three evaluation scripts from start to end against a local stand-in for the paid APIs."""
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from fake_model_apis import FakeApis  # noqa: E402

ASTRA = "results/20261224_gpt-6.3-astra_modular_v2_remaining49"
SOL = "results/20261227_gpt-6.2-sol-pro_modular_v2"
PAPERS = ["Angrist_et_al._2023", "Bettle_2023", "Hill_et_al._2024", "Xing_et_al._2023"]
missing = [m for m in ("anthropic", "openai", "pandas") if importlib.util.find_spec(m) is None]


@unittest.skipIf(missing, f"not installed: {', '.join(missing)}")
class RunScripts(unittest.TestCase):
    def setUp(self):
        """A small copy of the repository with four papers of one page."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = pathlib.Path(folder.name) / "repo"
        for name in ("methods.qmd", "track_llm_run.py", "scripts/run_claude_benchmark.py", "scripts/run_sol_pro.py", "results/llm_runs_metadata.csv",
                     f"{ASTRA}/run_evaluation.py", f"{ASTRA}/system_prompt.txt"):
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, self.repo / name)
        registry = self.repo / "results/llm_runs_metadata.csv"
        registry.write_text(registry.read_text().splitlines()[0] + "\n")  # without the real runs
        for name in ("papers", "key", f"{ASTRA}/json"):
            (self.repo / name).mkdir(parents=True)
        for paper in PAPERS:
            (self.repo / f"papers/{paper}.pdf").write_bytes(b"%PDF-1.4 " + paper.encode())
        for provider in ("anthropic", "openai"):
            (self.repo / f"key/{provider}_key.txt").write_text("test-key-1234\n")
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        subprocess.run(["git", "add", "papers"], cwd=self.repo, check=True)
        (self.repo / "papers/Private_draft.pdf").write_bytes(b"%PDF-1.4 not in git")
        self.api = FakeApis().__enter__()
        self.addCleanup(self.api.__exit__)

    def run_script(self, script, *args, cwd=None, timeout=60):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC_", "OPENAI_", "UJ_"))}
        env.update(ANTHROPIC_BASE_URL=self.api.url, OPENAI_BASE_URL=self.api.url + "/v1", UJ_POLL_SECONDS="0.05", NO_PROXY="*")
        done = subprocess.run([sys.executable, str(self.repo / script), *args], cwd=cwd or self.repo, env=env,
                              capture_output=True, text=True, timeout=timeout)
        return done.returncode, done.stdout + done.stderr

    def claude(self, *args, **kwargs):
        return self.run_script("scripts/run_claude_benchmark.py", *args, **kwargs)

    def run_dir(self, run="claude-opus-5-6_modular_v2"):
        return next((self.repo / "results").glob(f"*_{run}"))

    def registry(self):
        lines = (self.repo / "results/llm_runs_metadata.csv").read_text().splitlines()
        return [line for line in lines if "claude-opus-5-6_modular_v2," in line]

    def test_claude_test_paper_then_batches(self):
        code, out = self.claude()
        self.assertIn("0 of 4 papers done, 0 in a batch, 4 to send", out)  # the draft outside git is left out
        self.assertEqual(self.api.log, [])
        code, out = self.claude("--all")
        self.assertIn("Run --test first", out)
        self.assertEqual(self.api.log, [])

        code, out = self.claude("--test", cwd="/")
        self.assertEqual(code, 0, out)
        self.assertIn("ends in 1234", out)
        self.assertIn("overall 70 (55-85), $0.50", out)
        code, out = self.claude("--test")
        self.assertIn("already done", out)
        self.assertEqual(self.api.count("POST", "/v1/messages"), 1)

        code, out = self.claude("--all")
        self.assertEqual(code, 0, out)
        self.assertIn("4 of 4 papers done, $1.25 in all", out)  # 0.50 + 3 at half price
        self.assertEqual(sorted(f.name for f in (self.run_dir() / "json").iterdir()), [f"{p}.response.json" for p in PAPERS])
        saved = json.loads((self.run_dir() / "json/Bettle_2023.response.json").read_text())
        self.assertEqual(saved["parsed"]["metrics"]["overall"]["midpoint"], 70)
        self.assertNotIn("signature", json.dumps(saved))
        self.assertEqual(len(self.registry()), 1)
        self.assertTrue(self.registry()[0].endswith("completed"))
        calls = len(self.api.log)
        self.assertIn("Nothing left to do", self.claude("--all")[1])
        self.assertEqual(len(self.api.log), calls)

    def test_claude_failed_answers_are_kept_and_all_but_refusals_sent_again(self):
        self.claude("--test")
        self.api.batch_outcome = {"Bettle_2023": "refusal", "Hill_et_al-_2024": "errored", "Xing_et_al-_2023": "broken"}
        code, out = self.claude("--all")
        self.assertIn("Bettle_2023: no evaluation, stopped with refusal", out)
        self.assertIn("Hill_et_al._2024: errored, not billed server trouble", out)
        self.assertIn("Xing_et_al._2023: no evaluation, not in the expected form", out)
        self.assertIn("1 of 4 papers done, $1.00 in all", out)
        self.assertEqual(len(list((self.run_dir() / "failed").iterdir())), 2)
        self.assertTrue(self.registry()[0].endswith("in_progress"))
        self.assertIn("1 of 4 papers done, 0 in a batch, 2 to send", self.claude()[1])
        code, out = self.claude("--all")
        self.assertIn("3 of 4 papers done, $1.50 in all", out)
        self.assertIn("Declined by Claude's safety filter: Bettle_2023.", out)
        self.assertEqual(self.api.count("POST", "/v1/messages/batches"), 2)
        self.assertTrue(self.registry()[0].endswith("completed"))
        self.assertIn("Nothing left to do", self.claude("--all")[1])
        self.assertEqual(self.api.count("POST", "/v1/messages/batches"), 2)

    def test_claude_collects_batches_after_a_stop(self):
        self.claude("--test")
        self.api.polls_until_done = 10**9
        with self.assertRaises(subprocess.TimeoutExpired):
            self.claude("--all", timeout=6)
        self.api.polls_until_done = 1
        self.assertIn("1 of 4 papers done, 3 in a batch, 0 to send", self.claude()[1])
        code, out = self.claude("--all")
        self.assertIn("4 of 4 papers done", out)
        self.assertEqual(self.api.count("POST", "/v1/messages/batches"), 1)

    def test_claude_other_model_and_effort_are_runs_of_their_own(self):
        self.claude("--test")
        self.claude("--all")
        opus = {f.name: f.read_bytes() for f in (self.run_dir() / "json").iterdir()}
        fable, top = ("--model", "claude-fable-5-2"), ("--effort", "max")

        self.assertIn("claude-fable-5-2, high effort: 0 of 4 papers done, 0 in a batch, 4 to send", self.claude(*fable)[1])
        self.assertIn("Run --test first", self.claude(*fable, "--all")[1])
        self.assertIn("overall 70 (55-85), $1.00", self.claude(*fable, "--test")[1])  # twice the price of Opus
        self.assertIn("4 of 4 papers done, $2.50 in all", self.claude(*fable, "--all")[1])
        self.assertIn("claude-opus-5-6, max effort: 0 of 4 papers done", self.claude(*top)[1])
        self.assertIn("1 of 4 papers done, $0.50 in all", self.claude(*top, "--test")[1])

        self.assertEqual(self.api.settings, [("claude-opus-5-6", "high")] * 4 + [("claude-fable-5-2", "high")] * 4
                         + [("claude-opus-5-6", "max")])
        self.assertEqual({f.name: f.read_bytes() for f in (self.run_dir() / "json").iterdir()}, opus)
        self.assertEqual(len(list((self.run_dir("claude-fable-5-2_modular_v2") / "json").iterdir())), 4)
        self.assertEqual(len(list((self.run_dir("claude-opus-5-6_modular_v2_max") / "json").iterdir())), 1)
        registry = (self.repo / "results/llm_runs_metadata.csv").read_text()
        self.assertEqual([registry.count(x) for x in ("Claude Opus 5.6 with", "Claude Fable 5.2 with", "Effort max")], [2, 1, 1])
        self.assertIn("Nothing left to do", self.claude("--all")[1])

    def test_claude_wrong_key(self):
        (self.repo / "key/anthropic_key.txt").write_text("an-old-key")
        code, out = self.claude("--test")
        self.assertEqual(code, 1)
        self.assertIn("The API refused the request (401)", out)

    def test_astra_one_paper_then_the_rest(self):
        shutil.copy(ROOT / "results/.file_cache.json", self.repo / "results/.file_cache.json")
        before = (self.repo / "results/.file_cache.json").read_bytes()
        (self.repo / "papers/Private_draft.pdf").unlink()
        script = f"{ASTRA}/run_evaluation.py"
        code, out = self.run_script(script, "--limit", "1", cwd="/")
        self.assertIn("completed Angrist_et_al._2023", out)
        self.assertEqual(self.api.count("POST", "/v1/responses"), 1)
        code, out = self.run_script(script)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.api.count("POST", "/v1/responses"), 4)
        self.assertEqual(len(list((self.repo / ASTRA / "json").iterdir())), 4)
        self.assertEqual((self.repo / "results/.file_cache.json").read_bytes(), before)

    def sol(self, *args):
        return self.run_script("scripts/run_sol_pro.py", *args, cwd="/")

    def prepare_sol(self):
        """Six papers, of which the first run has already paid one, and their lengths from the Astra run."""
        papers = PAPERS + ["Carson_et_al._2023", "Green_et_al._2025"]
        for paper in papers:
            (self.repo / f"papers/{paper}.pdf").write_bytes(b"%PDF-1.4 " + paper.encode())
            subprocess.run(["git", "add", f"papers/{paper}.pdf"], cwd=self.repo, check=True)
            (self.repo / f"{ASTRA}/json/{paper}.response.json").write_text('{"usage": {"input_tokens": 50000}}')
        paid = SOL + "/json/Angrist_et_al._2023.response.json"
        (self.repo / paid).parent.mkdir(parents=True)
        shutil.copy(ROOT / paid, self.repo / paid)
        self.jobs = lambda: self.api.count("POST", "/v1/responses")

    def test_sol_pro_three_papers_then_the_others(self):
        self.prepare_sol()
        code, out = self.sol()
        self.assertIn("1 of 6 papers done, 0 at OpenAI, 5 to send, $0.34 spent", out)
        code, out = self.sol("--all")
        self.assertEqual(code, 1)
        self.assertIn("Please add a limit", out)
        self.assertEqual(self.api.log, [])

        self.api.over_limit = 1  # one job is accepted and then turned away: it is sent again
        code, out = self.sol("--all", "--limit", "1.2")  # enough for two more papers
        self.assertEqual(code, 0, out)
        self.assertIn("it is sent again", out)
        self.assertIn("3 of 6 papers done, 0 at OpenAI", out)
        self.assertEqual(self.jobs(), 3)
        code, out = self.sol("--all", "--limit", "20")
        self.assertEqual(code, 0, out)
        self.assertIn("overall 70 (55-85), read 2.9 times, $0.31", out)
        self.assertIn("Pro mode is at work", out)
        self.assertIn("6 of 6 papers done", out)
        self.assertEqual(self.jobs(), 6)  # five papers, one of them twice; the paid one is taken over
        lines = (self.repo / "results/llm_runs_metadata.csv").read_text().splitlines()
        self.assertEqual([line.endswith("completed") for line in lines if "sol-pro-direct" in line], [True])
        code, out = self.sol("--all", "--limit", "20")
        self.assertIn("Nothing left to do", out)
        self.assertEqual(self.jobs(), 6)

    def test_sol_pro_stops_when_papers_are_read_only_once(self):
        self.prepare_sol()
        self.api.sol_readings = 1.01
        for _ in range(2):  # starting it again sends nothing more
            code, out = self.sol("--all", "--limit", "20")
            self.assertEqual(code, 1)
            self.assertIn("That is not Pro mode", out)
            self.assertNotIn("Pro mode is at work", out)
            self.assertEqual(self.jobs(), 3)


if __name__ == "__main__":
    unittest.main()
