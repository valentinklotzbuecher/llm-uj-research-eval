"""Offline tests for scripts/refresh_human_ratings.py and for the ratings it last wrote."""

import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import refresh_human_ratings as rh  # noqa: E402


def rating(title, evaluator="Evaluator 1", value="70"):
    return {"research": title, "evaluator": evaluator, "criteria": "overall", "middle_rating": value}


def paper(title, status=rh.PUBLISHED):
    return {"label_paper_title": title, "status": status}


class Clean(unittest.TestCase):
    def test_title_takes_the_spelling_of_research_csv(self):
        kept, _, _ = rh.clean([rating("Do Nudges Work")], [paper("Do “Nudges”\n Work?")], {"Do “Nudges” Work?"})
        self.assertEqual(kept, [rating("Do “Nudges” Work?")])

    def test_unpublished_evaluation_is_left_out(self):
        kept, _, unpublished = rh.clean([rating("A"), rating("B")], [paper("A"), paper("B", "10_pending")], {"A"})
        self.assertEqual([r["research"] for r in kept], ["A"])
        self.assertEqual(unpublished, {"B"})

    def test_published_row_wins_over_a_duplicate(self):
        for rows in ([paper("A"), paper("A", "")], [paper("A", ""), paper("A")]):
            self.assertEqual(len(rh.clean([rating("A")], rows, {"A"})[0]), 1)

    def test_stops_when_a_rated_paper_would_be_lost(self):
        with self.assertRaises(SystemExit):
            rh.clean([rating("A")], [paper("A")], set())
        with self.assertRaises(SystemExit):
            rh.clean([rating("A")], [], {"A"})

    def test_two_spellings_with_one_label_stay_two_evaluators(self):
        rows = [rating("Women's Work", value="60"), rating("Womens Work", value="77"), rating("Women's Work", value="60")]
        kept, _, _ = rh.clean(rows, [paper("Women's Work")], {"Women's Work"})
        self.assertEqual([(r["evaluator"], r["middle_rating"]) for r in kept],
                         [("Evaluator 1", "60"), ("Evaluator 2", "77"), ("Evaluator 1", "60")])


class CommittedData(unittest.TestCase):
    def setUp(self):
        self.ratings = rh.read(rh.DATA / "rsx_evalr_rating.csv")

    def test_every_rated_paper_joins_exactly(self):
        published = {r["label_paper_title"] for r in rh.read(rh.DATA / "research.csv") if r["status"] == rh.PUBLISHED}
        labelled = {(r["research"] or "").strip() for r in rh.read(rh.DATA / "UJ_map.csv", ";")}
        rated = {r["research"] for r in self.ratings}
        self.assertEqual(rated - published, set())
        self.assertEqual(rated - labelled - rh.NO_PDF, set())

    def test_evaluators_have_generic_labels_only(self):
        self.assertEqual([r for r in self.ratings if not r["evaluator"].startswith("Evaluator ")
                          or not r["evaluator"][10:].isdigit()], [])


if __name__ == "__main__":
    unittest.main()
