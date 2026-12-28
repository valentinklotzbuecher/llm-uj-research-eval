#!/usr/bin/env python3
"""A check of the evaluators' issue lists against the evaluations (28 December 2026).

AI-run check (Claude Code, at Valentin Klotzbücher's request). In the 30-paper critique
overlap, Claude Haiku 5.5 turned each published evaluation into a list of issues. Every
issue carries a quote that was checked against the evaluation, but nobody has checked
whether the lists are complete and say what the evaluators say. Here a second reader goes
through a sample of evaluations with the list next to the text:

  prepare  draw the sample and write one file per evaluation (text and list)
  collect  read the answers, check the quotes of missed concerns against the text, store
  summarize

The reading is done by subagents of a Claude Code session, not by API calls. The sample is
12 of the 61 evaluations, at most one per paper, in the order of a seeded hash. Evaluators'
names are taken out of the text before a subagent sees it and out of everything stored.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import critique_overlap_pilot as pilot  # noqa: E402
import critique_overlap_scale as scale  # noqa: E402

ROOT = pilot.ROOT
RUN_ID = "critique_overlap_list_check_2026-12-28"
SOURCE_RUN = scale.DEFAULT_RUN_ID
SEED = "list-check-2026-12-28"
N_SAMPLE = 12
READER_MODEL = "claude-fable-5-2"
FAITHFUL = ("yes", "partly", "no")
IMPORTANCE = ("major", "moderate", "minor", "unstated")

INSTRUCTIONS = """# Instructions: checking lists of issues against evaluations

Each file in your folder (X01.txt, X02.txt, ...) holds the text of one published evaluation
(a referee report) of a research paper, and below it a list of issues that an earlier reader
took from that evaluation. Your job is to check the list against the text. The files have
nothing to do with each other.

The earlier reader was told to list every distinct substantive concern, criticism or request
for further analysis that the evaluator raises about the paper: identification, data,
measurement, analysis, interpretation, robustness, missing evidence, generalisability,
transparency, or presentation that affects understanding. It was told to leave out praise,
summaries of the paper, numeric ratings, journal-tier predictions and remarks about the
evaluation process, to put one issue in each item, and to merge repeated statements of the
same problem.

## What to decide

1. For every listed issue: is it faithful to the evaluation?
   - "yes": the evaluator raises this concern, and the item states it without adding or changing anything material.
   - "partly": the evaluator raises the concern, but the item adds, drops or changes something material (for example it makes a mild remark sound like a serious objection, or it states a different reason).
   - "no": the evaluator does not raise this concern, or the item is not a concern about the paper (for example praise, a summary, a remark on the evaluation process).
   Give a one-sentence note for "partly" and "no"; leave the note empty for "yes".
2. Duplicates: groups of listed issues that state the same concern twice.
3. Missed concerns: substantive concerns, criticisms or requests for further analysis that the
   evaluator raises and that no listed issue states, even in part. Be strict in both directions:
   do not list a point because the list words it differently or more briefly, and do not skip a
   distinct concern because it is short. Leave out praise, summaries, ratings and remarks about the
   evaluation process, as the earlier reader was told to. For each missed concern give a text of one
   to three sentences that stands alone, a quote of about 10 to 40 words copied exactly from the
   evaluation, and the weight the evaluator gives it ("major", "moderate", "minor", "unstated").

## Output

For each file Xnn.txt write Xnn.out.json in the same folder, with this shape and nothing else:

{{"listed": [{{"id": "H01", "faithful": "yes", "note": ""}}],
 "duplicates": [{{"ids": ["H03", "H07"], "note": "both say that the sample is too small"}}],
 "missed": [{{"text": "...", "quote": "...", "importance": "moderate"}}]}}

"listed" has one entry for every listed issue, in the order of the list. "duplicates" and "missed"
may be empty lists.

## How to work

- Read the whole evaluation before you look at the list. Then go through the list item by item
  with the text open, and finally go through the evaluation once more, paragraph by paragraph,
  for concerns that the list does not have.
- Decide by reading. Do not use a script or a search to find or judge issues.
- Never write a person's name. Where the text shows [name], a name was taken out.
- When all files are done, run `python3 {check} <your folder>` and fix what it reports. It checks
  the format and that each quote is in the text. Do not change a judgment to satisfy it; if a
  quote is not found, copy it again exactly from the text.
- Open no file other than this one, your task files and your own output files. Do not look at any
  repository and do not search the web.
- Your final message says only that the folder is done and whether the check passed.
"""


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def draw_sample(evaluations: list[tuple[str, str]], n: int = N_SAMPLE) -> list[tuple[str, str]]:
    """The first n evaluations in seeded hash order, at most one per paper."""
    out: list[tuple[str, str]] = []
    for paper, label in sorted(evaluations, key=lambda e: sha(f"{SEED}|{e[0]}|{e[1]}")):
        if paper not in {p for p, _ in out}:
            out.append((paper, label))
        if len(out) == n:
            break
    return out


def task_text(body: str, issues: list[dict[str, Any]]) -> str:
    lines = ["EVALUATION", "", body.strip(), "", "=" * 60, "LISTED ISSUES", ""]
    for it in issues:
        lines += [f"[{it['id'].rsplit('::', 1)[1]}] {it['text']}", f"      quote: \"{it['quote']}\"", ""]
    return "\n".join(lines)


def split_task(text: str) -> tuple[str, list[str]]:
    body, _, listed = text.partition("\n" + "=" * 60 + "\nLISTED ISSUES\n")
    return body.removeprefix("EVALUATION\n").strip(), re.findall(r"^\[(H\d+)\] ", listed, flags=re.M)


def answer_problems(raw: Any, body: str, ids: list[str]) -> list[str]:
    if not isinstance(raw, dict) or set(raw) != {"listed", "duplicates", "missed"}:
        return ['the file must have exactly "listed", "duplicates" and "missed"']
    out = []
    if [x.get("id") if isinstance(x, dict) else None for x in raw["listed"]] != ids:
        out.append(f'"listed" must have one entry for each of {ids[0]} to {ids[-1]}, in that order')
    for x in raw["listed"]:
        if not isinstance(x, dict) or set(x) != {"id", "faithful", "note"} or x["faithful"] not in FAITHFUL:
            out.append(f"listed {x.get('id') if isinstance(x, dict) else x}: needs id, faithful ({', '.join(FAITHFUL)}) and note")
        elif x["faithful"] != "yes" and not str(x["note"]).strip():
            out.append(f"listed {x['id']}: a note is needed for \"{x['faithful']}\"")
    for n, d in enumerate(raw["duplicates"], start=1):
        if not isinstance(d, dict) or set(d) != {"ids", "note"} or len(d["ids"]) < 2 or not set(d["ids"]) <= set(ids):
            out.append(f"duplicates {n}: needs ids (two or more listed ids) and note")
    for n, m in enumerate(raw["missed"], start=1):
        if not isinstance(m, dict) or set(m) != {"text", "quote", "importance"} or m["importance"] not in IMPORTANCE \
                or not str(m["text"]).strip():
            out.append(f"missed {n}: needs text, quote and importance ({', '.join(IMPORTANCE)})")
        elif not pilot.quote_in_source(m["quote"], body):
            out.append(f"missed {n}: the quote is not in the evaluation word for word")
    return out


def check_folder(folder: pathlib.Path) -> int:
    bad = 0
    tasks = sorted(folder.glob("X??.txt"))
    for t in tasks:
        out = folder / f"{t.stem}.out.json"
        if not out.exists():
            print(f"{t.stem}: no output file {out.name}")
            bad += 1
            continue
        try:
            raw = json.loads(out.read_text())
        except json.JSONDecodeError as e:
            print(f"{t.stem}: not valid JSON ({e})")
            bad += 1
            continue
        problems = answer_problems(raw, *split_task(t.read_text()))
        for p in problems:
            print(f"{t.stem}: {p}")
        bad += bool(problems)
    print(f"{'OK' if not bad else 'PROBLEMS'}: {len(tasks)} files, {len(tasks) - bad} usable")
    return 1 if bad else 0


def sample_tasks() -> list[dict[str, Any]]:
    import build_human_issue_reference as ref

    src = ROOT / "results" / SOURCE_RUN
    sel = pilot.load_selection(src)
    evs = {(p["paper"], e["label"]): e for p in sel["papers"] for e in p["evaluations"]}
    tasks = []
    for n, (paper, label) in enumerate(draw_sample(sorted(evs)), start=1):
        ev = evs[(paper, label)]
        path = scale.source_file(ev["sha256"])
        assert hashlib.sha256(path.read_bytes()).hexdigest() == ev["sha256"], f"{paper} {label}: source changed"
        pats = scale.name_patterns(paper)
        body = ref.redact(pilot.strip_front_matter(path.read_text(encoding="utf-8", errors="replace")), pats)
        issues = json.loads((src / "human_issues" / f"{paper}__{label}.json").read_text())["issues"]
        tasks.append({"task": f"X{n:02d}", "paper": paper, "label": label, "patterns": pats,
                      "body": body, "issues": issues, "text": task_text(body, issues)})
    return tasks


def stage_prepare(args: argparse.Namespace, run_dir: pathlib.Path) -> int:
    tasks = sample_tasks()
    work = pathlib.Path(args.work)
    per = -(-len(tasks) // args.folders)
    assignment = {}
    for n, t in enumerate(tasks):
        folder = work / f"F{n // per + 1:02d}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{t['task']}.txt").write_text(t["text"])
        assignment[t["task"]] = {"folder": folder.name, "evaluation": f"{t['paper']}__{t['label']}",
                                 "task_sha256": sha(t["text"]), "n_listed": len(t["issues"]), "body_chars": len(t["body"])}
    check = work / "check.py"
    check.write_text(
        "import pathlib, sys\n"
        f"sys.path.insert(0, {str(pathlib.Path(__file__).resolve().parent)!r})\n"
        "from critique_overlap_list_check import check_folder\n"
        "raise SystemExit(check_folder(pathlib.Path(sys.argv[1])))\n")
    text = INSTRUCTIONS.format(check=check)
    (work / "INSTRUCTIONS.md").write_text(text)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "reader_instructions.md").write_text(text.replace(str(check), "check.py"))
    (run_dir / "assignment.json").write_text(json.dumps({
        "source_run": SOURCE_RUN, "seed": SEED,
        "rule": f"the first {N_SAMPLE} of the 61 evaluations in the order of SHA-256(seed|paper|label), at most one per paper",
        "tasks": assignment}, indent=2))
    print(f"{len(tasks)} evaluations in {args.folders} folders under {work}; "
          f"{sum(len(t['issues']) for t in tasks)} listed issues, {sum(len(t['body']) for t in tasks)} characters of text")
    return 0


def stage_collect(args: argparse.Namespace, run_dir: pathlib.Path) -> int:
    import build_human_issue_reference as ref

    assignment = json.loads((run_dir / "assignment.json").read_text())["tasks"]
    work = pathlib.Path(args.work)
    out_dir = run_dir / "checks"
    out_dir.mkdir(parents=True, exist_ok=True)
    missing = 0
    for t in sample_tasks():
        info = assignment[t["task"]]
        assert sha(t["text"]) == info["task_sha256"], f"{t['task']}: the task text changed"
        f = work / info["folder"] / f"{t['task']}.out.json"
        raw = json.loads(f.read_text()) if f.exists() else None
        problems = answer_problems(raw, t["body"], [i["id"].rsplit("::", 1)[1] for i in t["issues"]]) if raw else ["no answer"]
        if problems:
            print(f"{t['task']} ({info['evaluation']}): not usable: {problems[0]}")
            missing += 1
            continue
        clean = lambda s: ref.redact(str(s).strip(), t["patterns"])  # noqa: E731
        payload = {
            "evaluation": info["evaluation"], "paper": t["paper"], "evaluator_label": t["label"],
            "reader": {"model_requested": READER_MODEL, "how": "subagent of a Claude Code session; no API call",
                       "task_sha256": info["task_sha256"]},
            "n_listed": len(t["issues"]),
            "listed": [{"id": f"{t['paper']}::{t['label']}::{x['id']}", "faithful": x["faithful"], "note": clean(x["note"])}
                       for x in raw["listed"]],
            "duplicates": [{"ids": [f"{t['paper']}::{t['label']}::{i}" for i in d["ids"]], "note": clean(d["note"])}
                           for d in raw["duplicates"]],
            "missed": [{"text": clean(m["text"]), "quote": clean(m["quote"]), "importance": m["importance"],
                        "quote_verified": True} for m in raw["missed"]],
        }
        (out_dir / f"{info['evaluation']}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    print(f"{len(assignment) - missing} checks stored in {out_dir.relative_to(ROOT)}; {missing} missing or unusable")
    return 1 if missing else 0


def stage_summarize(args: argparse.Namespace, run_dir: pathlib.Path) -> int:
    checks = [json.loads(f.read_text()) for f in sorted((run_dir / "checks").glob("*.json"))]
    listed = [x for c in checks for x in c["listed"]]
    missed = [m for c in checks for m in c["missed"]]
    dup_extra = sum(len(d["ids"]) - 1 for c in checks for d in c["duplicates"])
    n = len(listed)
    summary = {
        "run_id": RUN_ID, "generated_at": pilot.utc_now(), "source_run": SOURCE_RUN, "reader": READER_MODEL,
        "n_evaluations": len(checks), "n_listed": n,
        "faithful": {k: sum(x["faithful"] == k for x in listed) for k in FAITHFUL},
        "faithful_pct": {k: pilot.rate(sum(x["faithful"] == k for x in listed), n) for k in FAITHFUL},
        "listed_issues_that_repeat_another": dup_extra,
        "missed": len(missed),
        "missed_by_importance": {k: sum(m["importance"] == k for m in missed) for k in IMPORTANCE},
        "missed_per_evaluation": {"min": min(len(c["missed"]) for c in checks), "max": max(len(c["missed"]) for c in checks),
                                  "mean": round(len(missed) / len(checks), 1)},
        "evaluations_with_nothing_missed": sum(not c["missed"] for c in checks),
        "share_of_concerns_listed_pct": pilot.rate(n - dup_extra, n - dup_extra + len(missed)),
        "per_evaluation": [{"evaluation": c["evaluation"], "listed": c["n_listed"],
                            "not_faithful": sum(x["faithful"] == "no" for x in c["listed"]),
                            "partly": sum(x["faithful"] == "partly" for x in c["listed"]),
                            "repeats": sum(len(d["ids"]) - 1 for d in c["duplicates"]),
                            "missed": len(c["missed"]),
                            "missed_major": sum(m["importance"] == "major" for m in c["missed"])} for c in checks],
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "per_evaluation"}, indent=1))
    for row in summary["per_evaluation"]:
        print(row)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["prepare", "collect", "summarize"])
    ap.add_argument("--work", help="folder outside the repository for the subagents' files")
    ap.add_argument("--folders", type=int, default=4)
    args = ap.parse_args()
    if args.stage != "summarize" and not args.work:
        ap.error("--work is needed for prepare and collect")
    run_dir = ROOT / "results" / RUN_ID
    return {"prepare": stage_prepare, "collect": stage_collect, "summarize": stage_summarize}[args.stage](args, run_dir)


if __name__ == "__main__":
    raise SystemExit(main())
