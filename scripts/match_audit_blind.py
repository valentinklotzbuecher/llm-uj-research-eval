#!/usr/bin/env python3
"""The human audit sample, shown blind (28 December 2026).

AI-written helper (Claude Code, at Valentin Klotzbücher's request). The browser audit page
shows each judge's score and reason next to a pair, so a reviewer there checks the judges.
This script shows the same 50 items of the audit sample without any judge's score, label or
reason, in one fixed mixed order, so that the reviewer's call is their own:

  show    print items as Markdown (all, or --items 1-10)
  record  store a reviewer's answers in the format that `match_audit.py score` reads
  merge   make one file from several files of the same reviewer (--files)
  report  compare a reviewer with each judge, by stratum of the sample
  summary write the comparison under all three rules, and a table of the items, to --out

An item is either one pair (an evaluator's issue and one model issue: same, partial or
different?) or, for the ten evaluator issues that no judge paired with anything, the
evaluator's issue next to the model's whole list (none, or which one?). What cannot be
hidden: an item with the whole list is one that the judges left unmatched, and every single
pair was returned by at least one judge at some score.

Answers for `record`: "3=same 4=partial 5=different 6=unsure 7=none 8=c:partial",
where 7 and 8 are list items and c is the letter of a model issue. `--reviewer` is a short
label such as initials.

The reviewer's call is their own only if nobody reads the item for them. An answer given
after help, such as an assistant's summary of the passages behind an item, is marked by
hand in the reviewer's file with `"assisted": true` and a `note`.

The audit page's blind review (`annotation/ui/blind.js` in unjournal_tools_interfaces) shows
the same items in the same order and downloads the same format. Its answers can carry more
marks: `more_context` and `model_context` (the reviewer opened more of the evaluation, or of
the model's report, than the item shows), `summary_off` (the reviewer says that the issue
text misstates the evaluator) and `after_judges_shown`. `report` counts a marked answer like
any other and lists its number under `flagged_items`; `--without assisted,more_context`
leaves such answers out, so that a result can be given with and without them.

A judge labels a pair exact, partial or related_but_distinct, in the words of the reviewer's
same, partial and different. `report --rule label` therefore compares like with like: the
reviewer's same or partial with a judge's exact or partial. The default compares with the
judge's score at `--threshold`.

A reviewer who answered in two places has two files. `merge` checks every answer against
the item with its number and writes one file: the first answer to an item counts, and a
later answer to the same item is kept under `repeats`. Keep the files it reads in a folder
that `match_audit.py score` does not read, such as `sittings/` next to the reviewer's file.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import pathlib
import random
import re
import string
from typing import Any

import match_audit

ROOT = pathlib.Path(__file__).resolve().parents[1]
AUDIT_DATA = ROOT / "results" / "match_audit" / "audit_data.json"
REVIEWS_DIR = ROOT / "data" / "human_issue_match_annotations" / "audit"
THIRD_JUDGE = ROOT / "results" / "critique_overlap_third_judge_2026-12-28" / "judge" / "fable_subagents"
ORDER_SEED = "match-audit-blind-2026-12-28"
VERDICTS = ("same", "partial", "different", "unsure")
FLAGS = ("assisted", "more_context", "model_context", "summary_off", "after_judges_shown")
LABELS = ("exact", "partial", "related_but_distinct")  # a judge's labels, the closest first
DRAWS, SEED = 4000, 20261231
MEANING = ("**same**: essentially the same concern (same problem, same mechanism, same implication). "
           "**partial**: the same core, but they differ materially in scope or specifics. "
           "**different**: the same topic at most, with different claims; or unrelated. "
           "**unsure** if you cannot tell.")


def sample_dataset(data: dict[str, Any]) -> dict[str, Any]:
    found = [d for d in data["datasets"] if d["id"].startswith("audit_sample_")]
    assert len(found) == 1, "expected exactly one audit sample"
    return found[0]


def blind_items(ds: dict[str, Any]) -> list[dict[str, Any]]:
    """The sample's items in a fixed order that does not depend on stratum, paper or any verdict."""
    items = [{"kind": "pair", **{k: p[k] for k in ("paper_id", "human_id", "model_id")}, "stratum": p["stratum"]}
             for p in ds["sample"]["pairs"]]
    items += [{"kind": "list", "paper_id": u["paper_id"], "human_id": u["human_id"], "model_id": None,
               "stratum": "unmatched_human"} for u in ds["sample"]["unmatched_human"]]
    items.sort(key=lambda x: hashlib.sha256(f"{ORDER_SEED}|{x['human_id']}|{x['model_id']}".encode()).hexdigest())
    for n, x in enumerate(items, start=1):
        x["item"] = n
    return items


def render(item: dict[str, Any], ds: dict[str, Any]) -> str:
    """Markdown for one item. Nothing a judge said goes in here."""
    paper = next(p for p in ds["papers"] if p["paper_id"] == item["paper_id"])
    human = next(h for h in paper["human_issues"] if h["id"] == item["human_id"])
    out = [f"### Item {item['item']}", "", f"*{paper['title']}*", "", f"**Evaluator:** {human['text']}"]
    if human.get("quote"):
        out += ["", f"> From the evaluation: \"{human['quote']}\""]
    if item["kind"] == "pair":
        model = next(m for m in paper["model_issues"] if m["id"] == item["model_id"])
        out += ["", f"**Model:** {model['text']}", "", "same, partial or different?"]
    else:
        out += ["", "**The model's issues for this paper:**", ""]
        out += [f"{string.ascii_lowercase[k]}. {m['text']}" for k, m in enumerate(paper["model_issues"])]
        out += ["", "Does one of them raise the evaluator's concern? none, or the letter with same or partial."]
    return "\n".join(out)


def parse_items(spec: str | None, n: int) -> list[int]:
    if not spec:
        return list(range(1, n + 1))
    out: list[int] = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    assert all(1 <= i <= n for i in out), f"items are numbered 1 to {n}"
    return out


def parse_answers(text: str, items: list[dict[str, Any]], ds: dict[str, Any]) -> list[dict[str, Any]]:
    """'3=same 7=none 8=c:partial' -> one record per answer, checked against the kind of item."""
    by_no = {x["item"]: x for x in items}
    papers = {p["paper_id"]: p for p in ds["papers"]}
    out = []
    for token in re.split(r"[\s,;]+", text.strip()):
        if not token:
            continue
        no, _, ans = token.partition("=")
        assert no.isdigit() and int(no) in by_no and ans, f"cannot read {token!r}"
        item = by_no[int(no)]
        rec = {"item": item["item"], "dataset": ds["id"], "human_id": item["human_id"]}
        if item["kind"] == "pair":
            assert ans in VERDICTS, f"item {no} is a pair: answer with one of {', '.join(VERDICTS)}"
            out.append(rec | {"model_id": item["model_id"], "verdict": ans})
        elif ans in ("none", "unsure"):
            out.append(rec | {"model_id": None, "verdict": ans})
        else:
            for part in ans.split("+"):  # an evaluator issue may match two model issues: 8=c:partial+f:same
                letter, _, verdict = part.partition(":")
                models = papers[item["paper_id"]]["model_issues"]
                assert len(letter) == 1 and letter in string.ascii_lowercase[:len(models)] and verdict in ("same", "partial"), \
                    f"item {no} shows a list: answer none, unsure, or a letter with same or partial, such as c:partial"
                out.append(rec | {"model_id": models[string.ascii_lowercase.index(letter)]["id"], "verdict": verdict})
    return out


def review_path(reviewer: str) -> pathlib.Path:
    return REVIEWS_DIR / f"audit_blind_{re.sub(r'[^A-Za-z0-9]+', '_', reviewer).strip('_').lower()}.json"


def record(reviewer: str, answers: list[dict[str, Any]], ds: dict[str, Any], path: pathlib.Path, note: str = "") -> dict[str, Any]:
    """Add answers to the reviewer's file. A later answer to the same item replaces the earlier one."""
    review = json.loads(path.read_text()) if path.exists() else {
        "tool": "issue-match-audit", "reviewer": reviewer,
        "mode": "blind: items shown by scripts/match_audit_blind.py without any judge's score, label or reason",
        "order_seed": ORDER_SEED, "dataset": ds["id"], "note": note,
        "verdicts": [], "lists_without_match": []}
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    redone = {a["item"] for a in answers}
    review["verdicts"] = [v for v in review["verdicts"] if v["item"] not in redone]
    review["lists_without_match"] = [v for v in review["lists_without_match"] if v["item"] not in redone]
    for a in answers:
        (review["verdicts"] if a["model_id"] else review["lists_without_match"]).append(a | {"recorded_at": now})
    for key in ("verdicts", "lists_without_match"):
        review[key].sort(key=lambda v: (v["item"], v["model_id"] or ""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(review, indent=1, ensure_ascii=False) + "\n")
    return review


def when(stamp: str) -> dt.datetime:
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def entries_by_item(review: dict[str, Any]) -> dict[int, list[dict[str, Any]]]:
    out: dict[int, list[dict[str, Any]]] = {}
    for v in review["verdicts"] + review["lists_without_match"]:
        out.setdefault(v["item"], []).append(v)
    return out


def check_entry(v: dict[str, Any], by_no: dict[int, dict[str, Any]], papers: dict[str, dict[str, Any]]) -> None:
    """An answer has to fit the item with its number, so that a file made in another order cannot slip in."""
    x = by_no.get(v.get("item"))
    assert x and x["human_id"] == v["human_id"], f"item {v.get('item')}: not an item of this sample"
    if x["kind"] == "pair":
        ok = v["model_id"] == x["model_id"] and v["verdict"] in VERDICTS
    elif v["model_id"] is None:
        ok = v["verdict"] in ("none", "unsure")
    else:
        ok = v["model_id"] in {m["id"] for m in papers[x["paper_id"]]["model_issues"]} and v["verdict"] in ("same", "partial")
    assert ok, f"item {v['item']}: the answer does not fit the item"


def answer_text(entries: list[dict[str, Any]], item: dict[str, Any], papers: dict[str, dict[str, Any]]) -> str:
    """An item's answer as `record --answers` reads it: same, none, c:partial."""
    if item["kind"] == "pair" or entries[0]["model_id"] is None:
        return entries[0]["verdict"]
    ids = [m["id"] for m in papers[item["paper_id"]]["model_issues"]]
    return "+".join(sorted(f"{string.ascii_lowercase[ids.index(v['model_id'])]}:{v['verdict']}" for v in entries))


def call(answer: str) -> str:
    """What an answer says at the level the scoring uses: a match, no match, or unsure."""
    return "unsure" if answer == "unsure" else "no match" if answer in ("different", "none") else "match"


def merge(reviewer: str, sources: list[tuple[str, dict[str, Any]]], ds: dict[str, Any], note: str = "") -> dict[str, Any]:
    """One file from several files of the same reviewer: the first answer to an item counts."""
    by_no = {x["item"]: x for x in blind_items(ds)}
    papers = {p["paper_id"]: p for p in ds["papers"]}
    answers: dict[int, list[tuple[dt.datetime, str, list[dict[str, Any]]]]] = {}
    described = []
    for name, review in sources:
        assert review.get("tool") == "issue-match-audit" and review.get("dataset") == ds["id"], f"{name}: not a review of this sample"
        assert review.get("order_seed") == ORDER_SEED, f"{name}: its items were numbered in another order"
        grouped = entries_by_item(review)
        for no, entries in grouped.items():
            for v in entries:
                check_entry(v, by_no, papers)
            assert len(entries) == 1 or (by_no[no]["kind"] == "list" and all(v["model_id"] for v in entries)), \
                f"{name}: item {no} has two answers"
            answers.setdefault(no, []).append((min(when(v["recorded_at"]) for v in entries), name, entries))
        stamps = sorted((v["recorded_at"] for es in grouped.values() for v in es), key=when)
        described.append({"source": name, "reviewer": review.get("reviewer", ""), "mode": review.get("mode", ""),
                          "note": review.get("note", ""), "items": len(grouped),
                          "first_answer": stamps[0] if stamps else None, "last_answer": stamps[-1] if stamps else None,
                          **{k: review[k] for k in ("exported_at", "judge_reviews_in_this_browser") if k in review}})
    out: dict[str, Any] = {
        "tool": "issue-match-audit", "reviewer": reviewer,
        "mode": "blind: no judge's score, label or reason was shown; one file made from `sources` by "
                "scripts/match_audit_blind.py merge",
        "order_seed": ORDER_SEED, "dataset": ds["id"], "note": note,
        "rule": "the first answer to an item counts; a later answer to the same item is kept under `repeats`",
        "sources": described, "verdicts": [], "lists_without_match": [], "repeats": []}
    for no in sorted(answers):
        (_, name, entries), *later = sorted(answers[no], key=lambda a: a[0])
        for v in entries:
            (out["verdicts"] if v["model_id"] else out["lists_without_match"]).append(v | {"source": name})
        first = answer_text(entries, by_no[no], papers)
        for _, later_name, later_entries in later:
            again = answer_text(later_entries, by_no[no], papers)
            out["repeats"].append({"item": no, "first": first, "later": again, "same_answer": first == again,
                                   "same_call": call(first) == call(again), "later_source": later_name,
                                   "later_answers": later_entries})
    for key in ("verdicts", "lists_without_match"):
        out[key].sort(key=lambda v: (v["item"], v["model_id"] or ""))
    return out


def judge_calls(ds: dict[str, Any]) -> dict[str, dict[tuple[str, str], dict[str, Any]]]:
    """Per judge and pair, its best score and best label: the two judges of the sample, and the third judge if it is there."""
    out: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}

    def add(judge: str, pair: tuple[str, str], score: int, label: str) -> None:
        call = out.setdefault(judge, {}).setdefault(pair, {"score": -1, "label": LABELS[-1]})
        call["score"] = max(call["score"], score)
        call["label"] = min(call["label"], label, key=LABELS.index)

    for p in ds["papers"]:
        for j, ms in p["judge_matches"].items():
            for m in ms:
                add(j, (m["human_id"], m["model_id"]), m["score"], m["label"])
    if THIRD_JUDGE.is_dir():
        out.setdefault("third", {})
        for p in ds["papers"]:
            f = THIRD_JUDGE / f"real__{p['paper_id']}.json"
            if f.exists():
                for m in json.loads(f.read_text())["matches"]:
                    add("third", (m["side1_id"], m["side2_id"]), int(m["score"]), m["label"])
    return out


def proposes(call: dict[str, Any] | None, rule: str, threshold: int) -> bool:
    """The three rules of the issue comparison: a score of 30 or more, of 45 or more, or the label exact or partial."""
    if call is None:
        return False
    return call["label"] in LABELS[:2] if rule == "label" else call["score"] >= threshold


def rate_draw(rng: random.Random, hits: int, n: int) -> float:
    """One draw of a rate after `hits` of `n`, from the Jeffreys posterior: with 9 of 9 it still allows for misses."""
    return rng.betavariate(hits + 0.5, n - hits + 0.5)


def interval(draws: list[float]) -> list[float]:
    draws = sorted(draws)
    return [round(draws[int(q * (len(draws) - 1))], 1) for q in (0.025, 0.975)]


def weighted(by_stratum: dict[str, list[int]], size: dict[str, int], yes: set[int], ok: set[int]) -> dict[str, Any]:
    """The sampled pairs weighted by the size of their stratum.

    The 95% interval is for the reviewer's rate of agreeing with the judge's proposals: in each stratum that rate is
    drawn from its Jeffreys posterior, and the stratum's share of proposed pairs is held at its value in the sample.
    """
    cells = {s: (len(nos), sum(no in yes for no in nos), sum(no in yes and no in ok for no in nos),
                 sum(no in ok and no not in yes for no in nos)) for s, nos in by_stratum.items()}
    proposed = sum(size[s] * k / n for s, (n, k, _, _) in cells.items())
    confirmed = sum(size[s] * a / n for s, (n, _, a, _) in cells.items())
    missed = sum(size[s] * m / n for s, (n, _, _, m) in cells.items())
    same_call = sum(size[s] * sum((no in yes) == (no in ok) for no in nos) / len(nos) for s, nos in by_stratum.items())
    rng = random.Random(SEED)
    draws = [100 * sum(size[s] * k / n * rate_draw(rng, a, k) for s, (n, k, a, _) in cells.items() if k) / proposed
             for _ in range(DRAWS)] if proposed else []
    return {"pairs_the_judge_proposes": round(proposed), "of_these_reviewer_agrees": round(confirmed),
            "percent": round(100 * confirmed / proposed, 1) if proposed else None,
            "interval_95": interval(draws) if draws else [None, None],
            "pairs_the_judge_does_not_propose_but_reviewer_accepts": round(missed),
            "same_call_percent": round(100 * same_call / sum(size[s] for s in by_stratum), 1) if by_stratum else None}


def report(review: dict[str, Any], ds: dict[str, Any], threshold: int = 30, without: tuple[str, ...] = (),
           rule: str = "score") -> dict[str, Any]:
    """By stratum: how many of the reviewed items the reviewer counts as a match (same or partial).

    A judge proposes a pair if its score reaches the threshold or, with rule "label", if it labels the pair exact
    or partial. The judges' labels are defined in the words of the reviewer's three answers, so `labels` counts
    the sampled pairs by the reviewer's answer and each judge's label.

    For each judge the sampled pairs are also weighted by the size of their stratum: of the matches that the
    judge proposes among all pairs which a judge of the sample returned, the share that the reviewer would accept.
    Its interval allows for the few pairs read in each stratum; it does not allow for a second reviewer reading differently.
    Pairs that only the third judge returned are not in the sample, so its share covers the rest of its matches.
    """
    assert set(without) <= set(FLAGS), f"--without takes: {', '.join(FLAGS)}"
    assert rule in ("score", "label"), "--rule takes score or label"
    items = {x["item"]: x for x in blind_items(ds)}
    calls = judge_calls(ds)
    pair = lambda no: (items[no]["human_id"], items[no]["model_id"])
    flagged = {f: sorted({v["item"] for v in review["verdicts"] + review["lists_without_match"] if v.get(f)}) for f in FLAGS}
    left_out = {no for f in without for no in flagged[f]}
    verdicts = [v for v in review["verdicts"] if v["item"] not in left_out]
    without_match = [v for v in review["lists_without_match"] if v["item"] not in left_out]
    pair_verdict = {v["item"]: v["verdict"] for v in verdicts if items[v["item"]]["kind"] == "pair"}
    strata: dict[str, dict[str, int]] = {}
    for no, verdict in pair_verdict.items():
        s = strata.setdefault(items[no]["stratum"], {"reviewed": 0, "same": 0, "partial": 0, "different": 0, "unsure": 0})
        s["reviewed"] += 1
        s[verdict] += 1
    lists = {x["item"] for x in items.values() if x["kind"] == "list"}
    found = {v["item"] for v in verdicts if v["item"] in lists}
    none = {v["item"] for v in without_match if v["verdict"] == "none"}
    unsure = {v["item"] for v in without_match if v["verdict"] == "unsure"}
    size = {s["stratum"]: s["population"] for s in ds["sample"].get("strata", [])}
    decided = {no: v for no, v in pair_verdict.items() if v != "unsure"}
    ok = {no for no, v in decided.items() if v != "different"}
    by_stratum: dict[str, list[int]] = {}
    for no in decided:
        by_stratum.setdefault(items[no]["stratum"], []).append(no)
    proposed = {j: {no for no in decided if proposes(c.get(pair(no)), rule, threshold)} for j, c in calls.items()}
    if len(proposed) == 3:
        proposed["two_of_three"] = {no for no in decided if sum(no in yes for yes in proposed.values()) >= 2}
    judges = {}
    for j, yes in proposed.items():
        judges[j] = {"pairs": len(decided), "judge_proposes": len(yes), "of_these_reviewer_agrees": len(yes & ok),
                     "judge_does_not_propose": len(decided) - len(yes), "of_these_reviewer_sees_a_match": len(ok - yes),
                     "same_call": len(yes & ok) + len(set(decided) - yes - ok)}
        if size:
            judges[j]["weighted_to_all_pairs"] = weighted(by_stratum, size, yes, ok)
    all_pairs = {"pairs": sum(size.get(s, 0) for s in strata)}
    if size:
        for v in VERDICTS:
            all_pairs[v] = round(sum(size[s] * c[v] / c["reviewed"] for s, c in strata.items()))
    labels: dict[str, dict[str, dict[str, int]]] = {}
    for j, c in calls.items():
        for no, verdict in pair_verdict.items():
            row = labels.setdefault(j, {v: dict.fromkeys(LABELS + ("no pair",), 0) for v in VERDICTS})[verdict]
            row[c[pair(no)]["label"] if pair(no) in c else "no pair"] += 1
    out = {"reviewer": review["reviewer"], "rule": "label exact or partial" if rule == "label" else f"score >= {threshold}",
           "threshold": None if rule == "label" else threshold, "pairs_by_stratum": strata,
           "weighted_to_all_pairs": all_pairs,
           "unmatched_issues": {"reviewed": len(found | none | unsure), "reviewer_finds_a_match": len(found), "unsure": len(unsure)},
           "judges": judges, "labels": labels, "flagged_items": flagged}
    if without:
        out["left_out"] = sorted(left_out)
    if review.get("repeats"):
        out["repeats"] = {"items": len(review["repeats"]), "same_answer": sum(r["same_answer"] for r in review["repeats"]),
                          "same_call": sum(r["same_call"] for r in review["repeats"])}
    return out


def implied_for_all_issues(review: dict[str, Any], data: dict[str, Any], accept: tuple[str, ...] = ("same", "partial")) -> dict[str, Any] | None:
    """What the answers imply for all evaluator issues: the share with a model issue that the reviewer would accept.

    A rough extrapolation, not a count. Every pair that a judge of the sample returned is taken to be accepted at
    the rate of its stratum in the sample, and an issue that no judge paired at the rate of the sampled lists.
    `low` lets an issue's best pair decide (its pairs fully dependent), `high` takes its pairs as independent.
    For the 95% intervals each stratum's rate is drawn from its Jeffreys posterior.
    """
    ds = sample_dataset(data)
    full = next((d for d in data["datasets"] if d["id"] == ds["sample"].get("source_dataset") and d.get("papers")), None)
    if full is None:
        return None
    items = {x["item"]: x for x in blind_items(ds)}
    answers: dict[str, list[int]] = {}
    for no, entries in entries_by_item(review).items():
        if entries[0]["verdict"] != "unsure":
            answers.setdefault(items[no]["stratum"], []).append(int(any(v["model_id"] and v["verdict"] in accept for v in entries)))
    shapes: dict[tuple[str, ...], int] = {}  # the strata of an issue's pairs -> how many issues have them
    for p in full["papers"]:
        best: dict[tuple[str, str], dict[str, int]] = {}
        for j, ms in p["judge_matches"].items():
            for m in ms:
                k = (m["human_id"], m["model_id"])
                best.setdefault(k, {})[j] = max(best.get(k, {}).get(j, -1), m["score"])
        pairs: dict[str, list[str]] = {h["id"]: [] for h in p["human_issues"]}
        for (h, _), sc in best.items():
            pairs[h].append(match_audit.pair_stratum({j["id"]: sc.get(j["id"]) for j in full["judges"]}, ds["sample"]["threshold"]))
        for strata in pairs.values():
            shape = tuple(sorted(strata)) or ("unmatched_human",)
            shapes[shape] = shapes.get(shape, 0) + 1
    if not {s for shape in shapes for s in shape} <= set(answers):
        return None
    n = sum(shapes.values())

    def shares(rate: dict[str, float]) -> tuple[float, float]:
        low = sum(k * max(rate[s] for s in shape) for shape, k in shapes.items())
        high = sum(k * (1 - math.prod(1 - rate[s] for s in shape)) for shape, k in shapes.items())
        return 100 * low / n, 100 * high / n

    rng = random.Random(SEED)
    lows, highs = zip(*(shares({s: rate_draw(rng, sum(v), len(v)) for s, v in answers.items()}) for _ in range(DRAWS)))
    low, high = shares({s: sum(v) / len(v) for s, v in answers.items()})
    return {"issues": n, "counts_as_a_match": list(accept),
            "rates": {s: f"{sum(v)} of {len(v)}" for s, v in sorted(answers.items())},
            "low_percent": round(low, 1), "low_interval_95": interval(list(lows)),
            "high_percent": round(high, 1), "high_interval_95": interval(list(highs))}


RULES = {"score>=30": ("score", 30), "score>=45": ("score", 45), "label": ("label", 30)}
JUDGE_NAMES = {"codex": "GPT judge", "sonnet": "Claude judge", "third": "Third judge"}
SHARED = ("pairs_by_stratum", "weighted_to_all_pairs", "unmatched_issues")


def summary(review: dict[str, Any], ds: dict[str, Any], data: dict[str, Any] | None = None) -> dict[str, Any]:
    """The comparison under the three rules of the issue comparison, with and without the marked answers."""
    by_rule = {name: report(review, ds, threshold, rule=rule) for name, (rule, threshold) in RULES.items()}
    base = by_rule["label"]
    out = {"reviewer": review["reviewer"], "dataset": ds["id"], "items_answered": len(entries_by_item(review)),
           **{k: base[k] for k in SHARED}, "labels": base["labels"],
           "judges_by_rule": {name: r["judges"] for name, r in by_rule.items()},
           "flagged_items": base["flagged_items"],
           "repeats": [{k: r[k] for k in ("item", "first", "later", "same_answer", "same_call")} for r in review.get("repeats", [])]}
    if data is not None:
        implied = {name: implied_for_all_issues(review, data, accept)
                   for name, accept in (("same_or_partial", ("same", "partial")), ("same", ("same",)))}
        if all(implied.values()):
            out["implied_for_all_issues"] = implied
    marks = tuple(f for f in FLAGS if base["flagged_items"][f])
    if marks:
        less = {name: report(review, ds, threshold, marks, rule) for name, (rule, threshold) in RULES.items()}
        out["without_marked_answers"] = {"marks": list(marks), "left_out": less["label"]["left_out"],
                                         **{k: less["label"][k] for k in SHARED},
                                         "judges_by_rule": {name: r["judges"] for name, r in less.items()}}
    return out


def item_table(review: dict[str, Any], ds: dict[str, Any]) -> str:
    """Every item with the reviewer's answer next to each judge's label and score. Not for a reviewer who is still answering."""
    items = blind_items(ds)
    papers = {p["paper_id"]: p for p in ds["papers"]}
    calls = judge_calls(ds)
    answered = entries_by_item(review)
    repeats = {r["item"]: r for r in review.get("repeats", [])}
    short = lambda issue: issue.split("::", 1)[1].replace("::", " ")

    def cell(judge: str, human: str, model: str | None) -> str:
        call = calls[judge].get((human, model))
        return f"{call['label'].replace('_', ' ')} {call['score']}" if call else "–"

    out = ["**The judges' calls on the sampled items.** A reviewer who has not answered all items yet does not read this file.",
           "", f"Reviewer: {review['reviewer']}. A pair shows each judge's label and score for it; – means that the judge did not "
           "return the pair. A list item shows the reviewer's answer and, where the reviewer found a match, the judges' calls on it.",
           "", "| Item | Group of the sample | Paper | Evaluator issue | Model issue | Reviewer | "
           + " | ".join(JUDGE_NAMES.get(j, j) for j in calls) + " | Marks |", "|" + "---|" * (7 + len(calls))]
    for x in items:
        entries = answered.get(x["item"], [])
        marks = [f for f in FLAGS if any(v.get(f) for v in entries)]
        if x["item"] in repeats:
            marks.append(f"answered twice: {repeats[x['item']]['first']}, then {repeats[x['item']]['later']}")
        models = [x["model_id"]] if x["kind"] == "pair" else sorted({v["model_id"] for v in entries if v["model_id"]})
        out.append(f"| {x['item']} | {x['stratum']} | {x['paper_id']} | {short(x['human_id'])} | "
                   f"{', '.join(short(m) for m in models) or 'the whole list'} | "
                   f"{answer_text(entries, x, papers) if entries else 'not answered'} | "
                   + " | ".join("; ".join(cell(j, x["human_id"], m) for m in models) or "–" for j in calls)
                   + f" | {'; '.join(marks)} |")
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["show", "record", "merge", "report", "summary"])
    ap.add_argument("--items", help="for show: such as 1-10 or 3,7,12; all items if left out")
    ap.add_argument("--reviewer", help="for all but show: a short label, such as initials")
    ap.add_argument("--answers", help='for record: such as "3=same 7=none 8=c:partial"')
    ap.add_argument("--note", default="", help="for record and merge: how the review was done")
    ap.add_argument("--files", type=pathlib.Path, nargs="+", help="for merge: the reviewer's files, in any order")
    ap.add_argument("--without", default="", help="for report: leave out answers with these marks, such as assisted,more_context")
    ap.add_argument("--out", type=pathlib.Path, help="for summary: the folder for summary.json and items.md")
    ap.add_argument("--threshold", type=int, default=30)
    ap.add_argument("--rule", choices=["score", "label"], default="score",
                    help="for report: a judge proposes a pair by its score (--threshold) or by its label, exact or partial")
    args = ap.parse_args()
    data = json.loads(AUDIT_DATA.read_text())
    ds = sample_dataset(data)
    items = blind_items(ds)
    if args.command == "show":
        wanted = parse_items(args.items, len(items))
        print(f"{len(items)} items. For each pair: {MEANING}\n")
        print("\n\n".join(render(x, ds) for x in items if x["item"] in wanted))
        return 0
    if not args.reviewer:
        ap.error("--reviewer is needed")
    path = review_path(args.reviewer)
    if args.command == "record":
        review = record(args.reviewer, parse_answers(args.answers or "", items, ds), ds, path, args.note)
        done = {v["item"] for v in review["verdicts"]} | {v["item"] for v in review["lists_without_match"]}
        left = [x["item"] for x in items if x["item"] not in done]
        print(f"{len(done)} of {len(items)} items answered in {path.relative_to(ROOT)}; left: {left or 'none'}")
        return 0
    if args.command == "merge":
        if not args.files:
            ap.error("--files is needed")
        assert path.resolve() not in {f.resolve() for f in args.files}, "merge would overwrite one of the files it reads"
        name = lambda f: str(f.resolve().relative_to(ROOT)) if f.resolve().is_relative_to(ROOT) else f.name
        review = merge(args.reviewer, [(name(f), json.loads(f.read_text())) for f in args.files], ds, args.note)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(review, indent=1, ensure_ascii=False) + "\n")
        done = set(entries_by_item(review))
        left = [x["item"] for x in items if x["item"] not in done]
        print(f"{len(done)} of {len(items)} items in {path.relative_to(ROOT)}; left: {left or 'none'}; "
              f"answered twice: {[r['item'] for r in review['repeats']] or 'none'}")
        return 0
    if args.command == "summary":
        if not args.out:
            ap.error("--out is needed")
        review = json.loads(path.read_text())
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "summary.json").write_text(json.dumps(summary(review, ds, data), indent=1, ensure_ascii=False) + "\n")
        (args.out / "items.md").write_text(item_table(review, ds))
        print(f"summary.json and items.md written to {args.out}")
        return 0
    marks = tuple(f for f in args.without.split(",") if f)
    print(json.dumps(report(json.loads(path.read_text()), ds, args.threshold, marks, args.rule), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
