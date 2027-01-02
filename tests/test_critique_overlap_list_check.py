import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))

import critique_overlap_list_check as c  # noqa: E402

BODY = ("The paper studies a cash transfer. The sample is small and drawn from one district only, "
        "which limits what can be said about other places. Attrition differs between the arms and is not discussed.")
ISSUES = [{"id": "P::E1::H01", "text": "The sample is small.", "quote": "The sample is small and drawn from one district only"},
          {"id": "P::E1::H02", "text": "One district only.", "quote": "drawn from one district only, which limits what can be said"}]


def answer(**kw):
    base = {"listed": [{"id": "H01", "faithful": "yes", "note": ""}, {"id": "H02", "faithful": "partly", "note": "drops the reason"}],
            "duplicates": [{"ids": ["H01", "H02"], "note": "same sentence"}],
            "missed": [{"text": "Attrition differs by arm.", "importance": "moderate",
                        "quote": "Attrition differs between the arms and is not discussed"}]}
    return base | kw


class Sample(unittest.TestCase):
    def test_one_evaluation_per_paper_in_a_fixed_order(self):
        evs = [(f"P{i:02d}", lab) for i in range(30) for lab in ("E1", "E2")]
        got = c.draw_sample(evs)
        self.assertEqual(len(got), 12)
        self.assertEqual(len({p for p, _ in got}), 12)
        self.assertEqual(got, c.draw_sample(evs[::-1]))
        self.assertEqual(c.draw_sample(evs[:6], n=5), c.draw_sample(evs[:6], n=5)[:3])  # only three papers there


class Task(unittest.TestCase):
    def test_text_round_trip(self):
        body, ids = c.split_task(c.task_text(BODY, ISSUES))
        self.assertEqual(body, BODY)
        self.assertEqual(ids, ["H01", "H02"])

    def test_usable_answer(self):
        self.assertEqual(c.answer_problems(answer(), BODY, ["H01", "H02"]), [])
        self.assertEqual(c.answer_problems(answer(duplicates=[], missed=[]), BODY, ["H01", "H02"]), [])

    def test_problems_are_named(self):
        bad = [(answer(listed=[{"id": "H01", "faithful": "yes", "note": ""}]), "one entry for each"),
               (answer(listed=[{"id": "H01", "faithful": "maybe", "note": ""}, {"id": "H02", "faithful": "yes", "note": ""}]), "faithful"),
               (answer(listed=[{"id": "H01", "faithful": "no", "note": ""}, {"id": "H02", "faithful": "yes", "note": ""}]), "a note is needed"),
               (answer(duplicates=[{"ids": ["H01"], "note": ""}]), "duplicates 1"),
               (answer(duplicates=[{"ids": ["H01", "H09"], "note": ""}]), "duplicates 1"),
               (answer(missed=[{"text": "x", "quote": "Attrition is never mentioned in the paper at all", "importance": "minor"}]), "word for word"),
               (answer(missed=[{"text": "x", "quote": "Attrition differs between the arms", "importance": "huge"}]), "importance"),
               ({"listed": []}, "exactly")]
        for raw, word in bad:
            problems = c.answer_problems(raw, BODY, ["H01", "H02"])
            self.assertTrue(problems and word in " ".join(problems), (raw, problems))

    def test_check_folder(self):
        with tempfile.TemporaryDirectory() as d:
            folder = pathlib.Path(d)
            (folder / "X01.txt").write_text(c.task_text(BODY, ISSUES))
            self.assertEqual(c.check_folder(folder), 1)
            (folder / "X01.out.json").write_text(json.dumps(answer()))
            self.assertEqual(c.check_folder(folder), 0)


if __name__ == "__main__":
    unittest.main()
