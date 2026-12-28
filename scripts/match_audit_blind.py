#!/usr/bin/env python3
"""The human audit sample, shown blind (28 December 2026).

AI-written helper (Claude Code, at Valentin Klotzbücher's request). The browser audit page
shows each judge's score and reason next to a pair, so a reviewer there checks the judges.
This script shows the same 50 items of the audit sample without any judge's score, label or
reason, in one fixed mixed order, so that the reviewer's call is their own:

  show    print items as Markdown (all, or --items 1-10)
  record  store a reviewer's answers in the format that `match_audit.py score` reads
  report  compare a reviewer with each judge, by stratum of the sample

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
hand in the reviewer's file with `"assisted": true` and a `note`. `report` counts it like
any other answer and lists its number under `assisted_items`, so that a result can be
given with and without it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import string
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
AUDIT_DATA = ROOT / "results" / "match_audit" / "audit_data.json"
REVIEWS_DIR = ROOT / "data" / "human_issue_match_annotations" / "audit"
THIRD_JUDGE = ROOT / "results" / "critique_overlap_third_judge_2026-12-28" / "judge" / "fable_subagents"
ORDER_SEED = "match-audit-blind-2026-12-28"
VERDICTS = ("same", "partial", "different", "unsure")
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


def judge_scores(ds: dict[str, Any]) -> dict[str, dict[tuple[str, str], int]]:
    """Best score per pair and judge: the two judges of the sample, and the third judge if it is there."""
    out: dict[str, dict[tuple[str, str], int]] = {}
    for p in ds["papers"]:
        for j, ms in p["judge_matches"].items():
            for m in ms:
                k = (m["human_id"], m["model_id"])
                out.setdefault(j, {})[k] = max(out.get(j, {}).get(k, -1), m["score"])
    if THIRD_JUDGE.is_dir():
        third = out.setdefault("third", {})
        for p in ds["papers"]:
            f = THIRD_JUDGE / f"real__{p['paper_id']}.json"
            if f.exists():
                for m in json.loads(f.read_text())["matches"]:
                    k = (m["side1_id"], m["side2_id"])
                    third[k] = max(third.get(k, -1), int(m["score"]))
    return out


def report(review: dict[str, Any], ds: dict[str, Any], threshold: int = 30) -> dict[str, Any]:
    """By stratum: how many of the reviewed items the reviewer counts as a match (same or partial)."""
    items = {x["item"]: x for x in blind_items(ds)}
    scores = judge_scores(ds)
    pair_verdict = {v["item"]: v["verdict"] for v in review["verdicts"] if items[v["item"]]["kind"] == "pair"}
    strata: dict[str, dict[str, int]] = {}
    for no, verdict in pair_verdict.items():
        s = strata.setdefault(items[no]["stratum"], {"reviewed": 0, "same": 0, "partial": 0, "different": 0, "unsure": 0})
        s["reviewed"] += 1
        s[verdict] += 1
    lists = {x["item"] for x in items.values() if x["kind"] == "list"}
    found = {v["item"] for v in review["verdicts"] if v["item"] in lists}
    none = {v["item"] for v in review["lists_without_match"] if v["verdict"] == "none"}
    judges = {}
    for j, sc in scores.items():
        decided = {no: v for no, v in pair_verdict.items() if v != "unsure"}
        yes = {no for no in decided if sc.get((items[no]["human_id"], items[no]["model_id"]), -1) >= threshold}
        ok = {no for no, v in decided.items() if v != "different"}
        judges[j] = {"pairs": len(decided), "judge_proposes": len(yes), "of_these_reviewer_agrees": len(yes & ok),
                     "judge_does_not_propose": len(decided) - len(yes), "of_these_reviewer_sees_a_match": len(ok - yes),
                     "same_call": len(yes & ok) + len(set(decided) - yes - ok)}
    assisted = sorted({v["item"] for v in review["verdicts"] + review["lists_without_match"] if v.get("assisted")})
    return {"reviewer": review["reviewer"], "threshold": threshold, "pairs_by_stratum": strata,
            "unmatched_issues": {"reviewed": len(found | none), "reviewer_finds_a_match": len(found)},
            "judges": judges, "assisted_items": assisted}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["show", "record", "report"])
    ap.add_argument("--items", help="for show: such as 1-10 or 3,7,12; all items if left out")
    ap.add_argument("--reviewer", help="for record and report: a short label, such as initials")
    ap.add_argument("--answers", help='for record: such as "3=same 7=none 8=c:partial"')
    ap.add_argument("--note", default="", help="for record: how the review was done")
    ap.add_argument("--threshold", type=int, default=30)
    args = ap.parse_args()
    ds = sample_dataset(json.loads(AUDIT_DATA.read_text()))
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
    print(json.dumps(report(json.loads(path.read_text()), ds, args.threshold), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
