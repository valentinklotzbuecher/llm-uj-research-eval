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
                   "unmatched_human": [{"paper_id": "P", "human_id": "P::E2::H03"}],
                   "strata": [{"stratum": "both_judges", "population": 10, "sampled": 1},
                              {"stratum": "gpt_only", "population": 30, "sampled": 2},
                              {"stratum": "unmatched_human", "population": 5, "sampled": 1}]},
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
        self.assertEqual(r["unmatched_issues"], {"reviewed": 1, "reviewer_finds_a_match": 0, "unsure": 0})
        # weighted to all pairs: the one pair of 10 that both judges propose is accepted, the two of 30 that only GPT proposes are not
        low, high = r["judges"]["codex"]["weighted_to_all_pairs"].pop("interval_95")
        self.assertTrue(0 <= low < 25 < high <= 100 and high - low > 20, (low, high))  # three pairs leave a wide interval
        self.assertEqual(r["judges"]["codex"].pop("weighted_to_all_pairs"),
                         {"pairs_the_judge_proposes": 40, "of_these_reviewer_agrees": 10, "percent": 25.0,
                          "pairs_the_judge_does_not_propose_but_reviewer_accepts": 0, "same_call_percent": 25.0})
        self.assertEqual(r["judges"]["codex"], {"pairs": 3, "judge_proposes": 3, "of_these_reviewer_agrees": 1,
                                                "judge_does_not_propose": 0, "of_these_reviewer_sees_a_match": 0, "same_call": 1})
        self.assertEqual(r["judges"]["sonnet"]["same_call"], 3)
        self.assertEqual(r["judges"]["sonnet"]["weighted_to_all_pairs"]["percent"], 100.0)
        self.assertLess(r["judges"]["sonnet"]["weighted_to_all_pairs"]["interval_95"][0], 60)  # 1 of 1 is not certainty
        self.assertEqual(r["judges"]["sonnet"]["weighted_to_all_pairs"]["same_call_percent"], 100.0)
        self.assertEqual((r["rule"], r["threshold"]), ("score >= 30", 30))
        # by a judge's own labels: the GPT judge calls one pair exact and two related but distinct
        self.assertEqual(r["labels"]["codex"]["same"], {"exact": 1, "partial": 0, "related_but_distinct": 0, "no pair": 0})
        self.assertEqual(r["labels"]["codex"]["different"], {"exact": 0, "partial": 0, "related_but_distinct": 2, "no pair": 0})
        self.assertEqual(r["labels"]["sonnet"]["different"]["no pair"], 2)
        by_label = b.report(review, self.ds, rule="label")
        self.assertEqual((by_label["rule"], by_label["threshold"]), ("label exact or partial", None))
        self.assertEqual({j: (d["judge_proposes"], d["same_call"]) for j, d in by_label["judges"].items() if j in ("codex", "sonnet")},
                         {"codex": (1, 3), "sonnet": (1, 3)})
        if "third" in r["judges"]:  # the third judge has no file for the toy paper, so two of three need both others
            self.assertEqual(r["judges"]["two_of_three"]["judge_proposes"], 1)
        # an unsure answer is counted as reviewed and decides nothing
        review["lists_without_match"][0]["verdict"] = "unsure"
        review["verdicts"][0]["verdict"] = "unsure"
        r = b.report(review, self.ds)
        self.assertEqual(r["unmatched_issues"], {"reviewed": 1, "reviewer_finds_a_match": 0, "unsure": 1})
        self.assertEqual(sum(s["unsure"] for s in r["pairs_by_stratum"].values()), 1)
        self.assertEqual(r["judges"]["codex"]["pairs"], 2)

    def test_an_answer_given_with_help_is_kept_and_listed(self):
        pair = next(x for x in self.items if x["kind"] == "pair")["item"]
        lst = next(x for x in self.items if x["kind"] == "list")["item"]
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "r.json"
            review = b.record("VK", b.parse_answers(f"{lst}=none", self.items, self.ds), self.ds, path)
            self.assertEqual(b.report(review, self.ds)["flagged_items"]["assisted"], [])
            review["lists_without_match"][0] |= {"assisted": True, "note": "decided after an explanation"}
            path.write_text(json.dumps(review))
            # the mark survives when other items are recorded later
            review = b.record("VK", b.parse_answers(f"{pair}=same", self.items, self.ds), self.ds, path)
        r = b.report(review, self.ds)
        self.assertEqual(r["flagged_items"]["assisted"], [lst])
        self.assertEqual(r["unmatched_issues"], {"reviewed": 1, "reviewer_finds_a_match": 0, "unsure": 0})
        # the result without it
        r = b.report(review, self.ds, without=("assisted",))
        self.assertEqual((r["left_out"], r["unmatched_issues"]["reviewed"]), ([lst], 0))
        with self.assertRaises(AssertionError):
            b.report(review, self.ds, without=("helped",))

    def test_two_sittings_become_one_file(self):
        no = {(x["human_id"], x["model_id"]): x["item"] for x in self.items}
        lst = next(x for x in self.items if x["kind"] == "list")["item"]
        one, two, three = no[("P::E1::H01", "P::M01")], no[("P::E1::H02", "P::M02")], no[("P::E1::H01", "P::M02")]
        with tempfile.TemporaryDirectory() as d:
            chat = b.record("someone", b.parse_answers(f"{one}=same {lst}=none", self.items, self.ds), self.ds, pathlib.Path(d) / "c.json")

        def answer(item, human, model, verdict, second, **marks):
            return {"item": item, "dataset": self.ds["id"], "human_id": human, "model_id": model, "verdict": verdict,
                    "recorded_at": f"2999-01-01T00:00:0{second}.000Z", **marks}
        # the page's download: later answers, one of them to an item of the first sitting, one list item with two matches
        page = {"tool": "issue-match-audit", "reviewer": "vk", "mode": "blind: the page", "order_seed": b.ORDER_SEED,
                "dataset": self.ds["id"], "note": "", "exported_at": "2999-01-01T00:01:00.000Z", "judge_reviews_in_this_browser": 0,
                "verdicts": [answer(one, "P::E1::H01", "P::M01", "partial", 1),
                             answer(two, "P::E1::H02", "P::M02", "different", 2, more_context=True),
                             answer(three, "P::E1::H01", "P::M02", "unsure", 3),
                             answer(lst, "P::E2::H03", "P::M02", "partial", 4), answer(lst, "P::E2::H03", "P::M01", "same", 4)],
                "lists_without_match": []}
        merged = b.merge("vk", [("page.json", page), ("chat.json", chat)], self.ds, note="two sittings")
        self.assertEqual((merged["tool"], merged["reviewer"], merged["note"]), ("issue-match-audit", "vk", "two sittings"))
        # the first answer counts, wherever its file stands in the list
        self.assertEqual(sorted((v["item"], v["verdict"], v["source"]) for v in merged["verdicts"]),
                         sorted([(one, "same", "chat.json"), (two, "different", "page.json"), (three, "unsure", "page.json")]))
        self.assertEqual([(v["item"], v["verdict"], v["source"]) for v in merged["lists_without_match"]], [(lst, "none", "chat.json")])
        self.assertTrue(next(v for v in merged["verdicts"] if v["item"] == two)["more_context"])
        # later answers to the same items are kept apart
        repeats = {r["item"]: r for r in merged["repeats"]}
        self.assertEqual({k: (r["first"], r["later"], r["same_answer"], r["same_call"]) for k, r in repeats.items()},
                         {one: ("same", "partial", False, True), lst: ("none", "a:same+b:partial", False, False)})
        self.assertEqual(len(repeats[lst]["later_answers"]), 2)
        self.assertEqual([(s["source"], s["items"]) for s in merged["sources"]], [("page.json", 4), ("chat.json", 2)])
        self.assertEqual(merged["sources"][0]["judge_reviews_in_this_browser"], 0)
        r = b.report(merged, self.ds)
        self.assertEqual(r["flagged_items"]["more_context"], [two])
        self.assertEqual(r["repeats"], {"items": 2, "same_answer": 0, "same_call": 1})
        self.assertEqual(b.report(merged, self.ds, without=("more_context",))["left_out"], [two])
        # the summary: three rules, with and without the marked answer, and a table that gives no judge's reason
        s = b.summary(merged, self.ds)
        self.assertEqual((s["items_answered"], list(s["judges_by_rule"])), (4, ["score>=30", "score>=45", "label"]))
        self.assertEqual(s["weighted_to_all_pairs"], {"pairs": 40, "same": 10, "partial": 0, "different": 15, "unsure": 15})
        self.assertEqual((s["without_marked_answers"]["marks"], s["without_marked_answers"]["left_out"]), (["more_context"], [two]))
        self.assertEqual(s["repeats"][0], {"item": one, "first": "same", "later": "partial", "same_answer": False, "same_call": True})
        table = b.item_table(merged, self.ds)
        self.assertTrue(table.startswith("**The judges' calls on the sampled items.**"))
        self.assertNotIn("SECRET", table)
        self.assertIn("| P | E1 H01 | M01 | same | exact 85 | partial 70 |", table)
        self.assertIn("| P | E2 H03 | the whole list | none |", table)
        self.assertIn("more_context", table)
        self.assertIn("answered twice: same, then partial", table)
        # the scoring reads the merged file like any other
        import match_audit as ma
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d) / "m.json"
            path.write_text(json.dumps(merged))
            self.assertEqual(len(ma.load_reviews([path])[0]["verdicts"]), 3)
        # an answer that belongs to another item, a file in another order and a pair answered twice are refused
        for change in (lambda p: p["verdicts"][0].update(model_id="P::M02"), lambda p: p.update(order_seed="other"),
                       lambda p: p["verdicts"].append(answer(two, "P::E1::H02", "P::M02", "same", 5))):
            broken = json.loads(json.dumps(page))
            change(broken)
            with self.assertRaises(AssertionError):
                b.merge("vk", [("page.json", broken)], self.ds)

    def test_what_the_answers_imply_for_all_issues(self):
        data = toy()
        sample = data["datasets"][1]
        # the full data: the sample's paper with one more pair, which only the GPT judge proposes
        full = {"id": "full", "judges": [{"id": "codex"}, {"id": "sonnet"}], "papers": json.loads(json.dumps(sample["papers"]))}
        full["papers"][0]["judge_matches"]["codex"].append({"human_id": "P::E1::H02", "model_id": "P::M01", "score": 40,
                                                            "label": "partial", "reason": ""})
        data["datasets"][0] = full
        sample["sample"] |= {"source_dataset": "full", "threshold": 30}
        no = {(x["human_id"], x["model_id"]): x["item"] for x in self.items}
        lst = next(x for x in self.items if x["kind"] == "list")["item"]
        answers = (f"{no[('P::E1::H01', 'P::M01')]}=same {no[('P::E1::H02', 'P::M02')]}=partial "
                   f"{no[('P::E1::H01', 'P::M02')]}=different {lst}=none")
        with tempfile.TemporaryDirectory() as d:
            review = b.record("VK", b.parse_answers(answers, self.items, self.ds), self.ds, pathlib.Path(d) / "r.json")
        # rates: both judges 1 of 1, GPT only 1 of 2, no pair 0 of 1. The first issue has a pair of both judges (1),
        # the second two pairs of the GPT judge only (0.5 if its best pair decides, 0.75 if they are independent), the third none
        got = b.implied_for_all_issues(review, data)
        self.assertEqual((got["issues"], got["low_percent"], got["high_percent"]), (3, 50.0, 58.3))
        self.assertEqual(got["rates"], {"both_judges": "1 of 1", "gpt_only": "1 of 2", "unmatched_human": "0 of 1"})
        self.assertLessEqual(got["low_interval_95"][0], got["low_percent"])
        self.assertLessEqual(got["high_percent"], got["high_interval_95"][1])
        # counting only "same": the GPT-only rate falls to 0
        self.assertEqual(b.implied_for_all_issues(review, data, ("same",))["high_percent"], 33.3)
        self.assertEqual(list(b.summary(review, self.ds, data)["implied_for_all_issues"]), ["same_or_partial", "same"])
        # without the full data, or without an answer in a group, there is nothing to extrapolate from
        self.assertIsNone(b.implied_for_all_issues(review, toy()))
        review["lists_without_match"] = []
        self.assertIsNone(b.implied_for_all_issues(review, data))
        self.assertNotIn("implied_for_all_issues", b.summary(review, self.ds, data))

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
