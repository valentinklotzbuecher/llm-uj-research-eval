import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))

import critique_overlap_third_judge as t  # noqa: E402


def ring_pairings(n):
    """The three pairings of each paper, with the placebo taking the next paper's model issues."""
    papers = [f"P{i:02d}" for i in range(n)]
    out = []
    for i, p in enumerate(papers):
        other = papers[(i + 1) % n]
        out += [{"id": f"real::{p}", "kind": "real", "paper": p},
                {"id": f"placebo::{p}::{other}", "kind": "placebo", "paper": p, "other_paper": other},
                {"id": f"human_human::{p}", "kind": "human_human", "paper": p}]
    return papers, out


class Groups(unittest.TestCase):
    def test_every_pairing_once_and_no_list_twice_in_a_group(self):
        papers, pairings = ring_pairings(30)
        groups = t.assign_groups(pairings, papers)
        self.assertEqual(sorted(i for ids in groups.values() for i in ids), sorted(p["id"] for p in pairings))
        self.assertEqual({len(v) for v in groups.values()}, {9})
        by_id = {p["id"]: p for p in pairings}
        for ids in groups.values():
            used = [u for i in ids for u in t.lists_used(by_id[i])]
            self.assertEqual(len(used), len(set(used)))

    def test_order_does_not_depend_on_input_order(self):
        papers, pairings = ring_pairings(30)
        self.assertEqual(t.assign_groups(pairings, papers), t.assign_groups(pairings[::-1], papers))

    def test_lists_used(self):
        self.assertEqual(t.lists_used({"kind": "placebo", "paper": "A", "other_paper": "B"}), [("H", "A"), ("M", "B")])
        self.assertEqual(t.lists_used({"kind": "human_human", "paper": "A"}), [("H", "A")])


PROMPT = "List A\n[A1] first [B9] is only text\n[A2] second\n\nList B\n[B1] one\n[B2] two\n\nReturn JSON matching the supplied schema."


def match(**kw):
    return {"a_id": "A1", "b_id": "B2", "label": "partial", "score": 50, "reason": "same sample problem"} | kw


class Answers(unittest.TestCase):
    def setUp(self):
        self.ids = t.prompt_ids(PROMPT)

    def test_prompt_ids(self):
        self.assertEqual(self.ids, ({"A1", "A2"}, {"B1", "B2"}))

    def test_usable_answers(self):
        self.assertEqual(t.answer_problems({"matches": []}, *self.ids), [])
        self.assertEqual(t.answer_problems({"matches": [match(), match(a_id="A2", score=0)]}, *self.ids), [])

    def test_problems_are_named(self):
        bad = [({"matches": [match(a_id="B1")]}, "not in List A"),
               ({"matches": [match(b_id="B9")]}, "not in List B"),
               ({"matches": [match(label="related")]}, "label"),
               ({"matches": [match(score=101)]}, "score"),
               ({"matches": [match(score=55.5)]}, "score"),
               ({"matches": [match(score=True)]}, "score"),
               ({"matches": [match(reason=" ")]}, "reason"),
               ({"matches": [match(), match()]}, "twice"),
               ({"matches": [{"a_id": "A1", "b_id": "B1"}]}, "needs exactly"),
               ({"matches": [], "note": "x"}, "nothing else"),
               ([], "nothing else")]
        for raw, word in bad:
            problems = t.answer_problems(raw, *self.ids)
            self.assertTrue(problems and word in " ".join(problems), (raw, problems))

    def test_check_folder(self):
        with tempfile.TemporaryDirectory() as d:
            folder = pathlib.Path(d)
            (folder / "T01.txt").write_text(PROMPT)
            (folder / "T02.txt").write_text(PROMPT)
            (folder / "T01.out.json").write_text(json.dumps({"matches": [match()]}))
            self.assertEqual(t.check_folder(folder), 1)  # T02 has no answer yet
            (folder / "T02.out.json").write_text("{not json")
            self.assertEqual(t.check_folder(folder), 1)
            (folder / "T02.out.json").write_text(json.dumps({"matches": []}))
            self.assertEqual(t.check_folder(folder), 0)


class Agreement(unittest.TestCase):
    def test_agreement_on_shared_items_only(self):
        x = {"a": 1, "b": 1, "c": 0, "d": 0, "only_x": 1}
        y = {"a": 1, "b": 0, "c": 0, "d": 0}
        self.assertEqual(t.agreement(x, y), {"n": 4, "agree_pct": 75.0, "kappa": 0.5})
        self.assertEqual(t.agreement({}, y), {"n": 0, "agree_pct": None, "kappa": None})


class StoredRun(unittest.TestCase):
    def test_third_judge_sees_what_the_two_earlier_judges_saw(self):
        papers, pairings = t.source_pairings()
        self.assertEqual((len(papers), len(pairings)), (30, 90))
        self.assertEqual(t.check_same_as_earlier(pairings), 180)
        groups = t.assign_groups(list(pairings.values()), papers)
        stored = json.loads((t.ROOT / "results" / t.RUN_ID / "assignment.json").read_text())
        self.assertEqual({g: [x["pairing"] for x in v.values()] for g, v in stored["groups"].items()}, groups)
        for tasks in stored["groups"].values():
            for info in tasks.values():
                self.assertEqual(info["prompt_sha256"], t.sha(pairings[info["pairing"]]["prompt"]))
        self.assertEqual(stored["judge_system_sha256"], t.sha(t.pilot.JUDGE_SYSTEM))


if __name__ == "__main__":
    unittest.main()
