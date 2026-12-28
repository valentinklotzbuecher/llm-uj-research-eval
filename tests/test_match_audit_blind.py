import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))

import match_audit_blind as b  # noqa: E402


def toy():
    return {"datasets": [{"id": "full"}, {
        "id": "audit_sample_full",
        "sample": {"pairs": [{"stratum": "both_judges", "paper_id": "P", "human_id": "P::E1::H01", "model_id": "P::M01"},
                             {"stratum": "gpt_only", "paper_id": "P", "human_id": "P::E1::H02", "model_id": "P::M02"},
                             {"stratum": "gpt_only", "paper_id": "P", "human_id": "P::E1::H01", "model_id": "P::M02"}],
                   "unmatched_human": [{"paper_id": "P", "human_id": "P::E2::H03"}]},
        "papers": [{
            "paper_id": "P", "title": "A paper",
            "human_issues": [{"id": "P::E1::H01", "text": "attrition differs by arm", "quote": "attrition was higher"},
                             {"id": "P::E1::H02", "text": "few clusters", "quote": ""},
                             {"id": "P::E2::H03", "text": "no pre-registration", "quote": "not registered"}],
            "model_issues": [{"id": "P::M01", "text": "differential attrition"}, {"id": "P::M02", "text": "cluster count"}],
            "judge_matches": {"codex": [{"human_id": "P::E1::H01", "model_id": "P::M01", "score": 85, "label": "exact", "reason": "SECRET both attrition"},
                                        {"human_id": "P::E1::H02", "model_id": "P::M02", "score": 35, "label": "related_but_distinct", "reason": "SECRET clusters"},
                                        {"human_id": "P::E1::H01", "model_id": "P::M02", "score": 30, "label": "related_but_distinct", "reason": "SECRET weak"}],
                              "sonnet": [{"human_id": "P::E1::H01", "model_id": "P::M01", "score": 70, "label": "partial", "reason": "SECRET same"}]},
        }]}]}


class Blind(unittest.TestCase):
    def setUp(self):
        self.ds = b.sample_dataset(toy())
        self.items = b.blind_items(self.ds)

    def test_items_are_numbered_in_a_fixed_order(self):
        self.assertEqual([x["item"] for x in self.items], [1, 2, 3, 4])
        self.assertEqual(sorted(x["kind"] for x in self.items), ["list", "pair", "pair", "pair"])
        again = b.blind_items(b.sample_dataset(toy()))
        self.assertEqual([(x["human_id"], x["model_id"]) for x in self.items], [(x["human_id"], x["model_id"]) for x in again])

    def test_nothing_from_a_judge_is_shown(self):
        text = "\n".join(b.render(x, self.ds) for x in self.items)
        for word in ("SECRET", "85", "70", "exact", "related_but_distinct", "both_judges", "gpt_only", "codex", "sonnet", "E1", "E2"):
            self.assertNotIn(word, text)
        self.assertIn("attrition differs by arm", text)
        self.assertIn("a. differential attrition", text)

    def test_answers(self):
        pair = next(x for x in self.items if x["kind"] == "pair")
        lst = next(x for x in self.items if x["kind"] == "list")
        got = b.parse_answers(f"{pair['item']}=partial, {lst['item']}=b:same", self.items, self.ds)
        self.assertEqual([(g["human_id"], g["model_id"], g["verdict"]) for g in got],
                         [(pair["human_id"], pair["model_id"], "partial"), ("P::E2::H03", "P::M02", "same")])
        self.assertIsNone(b.parse_answers(f"{lst['item']}=none", self.items, self.ds)[0]["model_id"])
        for bad in (f"{pair['item']}=none", f"{pair['item']}=yes", f"{lst['item']}=same", f"{lst['item']}=z:same", "9=same", "x"):
            with self.assertRaises(AssertionError):
                b.parse_answers(bad, self.items, self.ds)

    def test_record_and_report(self):
        no = {(x["human_id"], x["model_id"]): x["item"] for x in self.items}
        lst = next(x for x in self.items if x["kind"] == "list")["item"]
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "r.json"
            answers = (f"{no[('P::E1::H01', 'P::M01')]}=same {no[('P::E1::H02', 'P::M02')]}=same "
                       f"{no[('P::E1::H01', 'P::M02')]}=different {lst}=none")
            b.record("VK", b.parse_answers(answers, self.items, self.ds), self.ds, path)
            # a second answer to the same item replaces the first
            review = b.record("VK", b.parse_answers(f"{no[('P::E1::H02', 'P::M02')]}=different", self.items, self.ds), self.ds, path)
            self.assertEqual(json.loads(path.read_text()), review)
        self.assertEqual(review["tool"], "issue-match-audit")
        self.assertEqual(len(review["verdicts"]), 3)
        self.assertEqual(len(review["lists_without_match"]), 1)
        r = b.report(review, self.ds, threshold=30)
        self.assertEqual(r["pairs_by_stratum"]["both_judges"], {"reviewed": 1, "same": 1, "partial": 0, "different": 0, "unsure": 0})
        self.assertEqual(r["pairs_by_stratum"]["gpt_only"]["different"], 2)
        self.assertEqual(r["unmatched_issues"], {"reviewed": 1, "reviewer_finds_a_match": 0})
        self.assertEqual(r["judges"]["codex"], {"pairs": 3, "judge_proposes": 3, "of_these_reviewer_agrees": 1,
                                                "judge_does_not_propose": 0, "of_these_reviewer_sees_a_match": 0, "same_call": 1})
        self.assertEqual(r["judges"]["sonnet"]["same_call"], 3)

    def test_an_answer_given_with_help_is_kept_and_listed(self):
        pair = next(x for x in self.items if x["kind"] == "pair")["item"]
        lst = next(x for x in self.items if x["kind"] == "list")["item"]
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "r.json"
            review = b.record("VK", b.parse_answers(f"{lst}=none", self.items, self.ds), self.ds, path)
            self.assertEqual(b.report(review, self.ds)["assisted_items"], [])
            review["lists_without_match"][0] |= {"assisted": True, "note": "decided after an explanation"}
            path.write_text(json.dumps(review))
            # the mark survives when other items are recorded later
            review = b.record("VK", b.parse_answers(f"{pair}=same", self.items, self.ds), self.ds, path)
        r = b.report(review, self.ds)
        self.assertEqual(r["assisted_items"], [lst])
        self.assertEqual(r["unmatched_issues"], {"reviewed": 1, "reviewer_finds_a_match": 0})

    def test_the_file_is_read_by_the_audit_scoring(self):
        import match_audit as ma
        pair = next(x for x in self.items if x["kind"] == "pair")
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "r.json"
            b.record("VK", b.parse_answers(f"{pair['item']}=same", self.items, self.ds), self.ds, path)
            reviews = ma.load_reviews([path])
        self.assertEqual(len(reviews), 1)
        self.assertEqual(reviews[0]["verdicts"][0]["dataset"], "audit_sample_full")

    def test_stored_sample(self):
        ds = b.sample_dataset(json.loads(b.AUDIT_DATA.read_text()))
        items = b.blind_items(ds)
        self.assertEqual((len(items), sum(x["kind"] == "list" for x in items)), (50, 10))
        text = "\n".join(b.render(x, ds) for x in items)
        reasons = [m["reason"] for p in ds["papers"] for ms in p["judge_matches"].values() for m in ms]
        self.assertFalse(any(r in text for r in reasons))


if __name__ == "__main__":
    unittest.main()
