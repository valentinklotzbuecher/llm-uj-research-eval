#!/usr/bin/env python3
"""A third judge for the 30-paper critique overlap (28 December 2026).

AI-run check (Claude Code, at Valentin Klotzbücher's request). The two judges of
results/critique_overlap_scaled_2026-11-10/ disagree on how strict to be, and no person
has checked their matches yet. Here a third judge sees exactly the same blinded lists and
the same judging rule. The judging is done by subagents of a Claude Code session, not by
API calls, so this script sends nothing and costs nothing:

  prepare    rebuild the 90 pairings, check that they are the ones the two judges saw,
             split them into groups and write one prompt file per pairing
  collect    read the subagents' answers, validate them, map them back to the original
             ids and store them like the other judges' files
  summarize  the same rates and intervals as for the other two judges, agreement among
             the three judges, and the third judge's call on the human audit sample

A group holds pairings of different papers only, so no subagent sees a list twice.
The script imports critique_overlap_scale.py and critique_overlap_pilot.py and changes
neither. Design and limits: results/critique_overlap_third_judge_2026-12-28/README.md.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import critique_overlap_pilot as pilot  # noqa: E402
import critique_overlap_scale as scale  # noqa: E402  (sets pilot.model_issue_file)

ROOT = pilot.ROOT
RUN_ID = "critique_overlap_third_judge_2026-12-28"
SOURCE_RUN = scale.DEFAULT_RUN_ID
AUDIT_DATA = ROOT / "results" / "match_audit" / "audit_data.json"
JUDGE_NAME = "fable_subagents"
JUDGE_MODEL = "claude-fable-5-2"
EARLIER = {"codex": "GPT judge (gpt-5.6-terra)", "sonnet": "Claude judge (claude-sonnet-5-5)"}
THIRD_LABEL = "Third judge (claude-fable-5-2, subagents)"
MAJORITY = "majority"
N_GROUPS = 10
KIND_SHIFT = {"real": 0, "placebo": 3, "human_human": 6}
LABELS = ("exact", "partial", "related_but_distinct")

INSTRUCTIONS = """# Instructions for judging one group

You are one of several independent judges. Your folder holds a few numbered task files
(T01.txt, T02.txt, ...). Each task file contains two lists of concerns about a research
paper, "List A" and "List B". The tasks have nothing to do with each other: treat each one
on its own.

## The judging rule (use it exactly as written)

{judge_system}

## Output

For each task file Tnn.txt write a file Tnn.out.json in the same folder, with this shape
and nothing else:

{{"matches": [{{"a_id": "A3", "b_id": "B1", "label": "partial", "score": 55, "reason": "one sentence"}}]}}

- a_id is an id from List A and b_id an id from List B of the same task.
- label is one of "exact", "partial", "related_but_distinct"; score is a whole number from 0 to 100.
- If nothing overlaps, write {{"matches": []}}.

## How to work

1. Take the tasks one at a time, in order. Read both lists of a task in full before you
   decide anything.
2. Go through List A item by item and compare it with every item of List B. Decide by
   reading and thinking. Do not use a script, keyword search, embeddings or any other tool
   to find or score matches.
3. Write the task's output file, then go on to the next task. Do not go back and change an
   earlier task because of a later one.
4. When all tasks are done, run `python3 {check} <your folder>` and fix what it reports.
   It checks the format only: do not change a judgment to satisfy it.

## What not to do

- Open no file other than this one, your task files and your own output files. Do not look
  at any repository and do not search the web. Do not try to find out which paper a list is
  about or who wrote a list.
- Do not judge whether a concern is correct or important, and add no concerns of your own.
- Your final message says only that the group is done and whether the check passed. Do not
  summarise the matches.
"""


# --------------------------------------------------------------------------
# Pure helpers (covered by tests/test_critique_overlap_third_judge.py)
# --------------------------------------------------------------------------

def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def assign_groups(pairings: list[dict[str, Any]], papers: list[str], n_groups: int = N_GROUPS) -> dict[str, list[str]]:
    """Split pairings into groups so that no group holds the same list twice.

    A paper's three pairings go to three different groups, and so do the two pairings that
    use one paper's model issues (its real pairing and the placebo pairing before it).
    Within a group the order is a hash of the pairing id.
    """
    index = {p: i for i, p in enumerate(papers)}
    groups: dict[str, list[str]] = {f"G{g:02d}": [] for g in range(n_groups)}
    for pr in pairings:
        g = (index[pr["paper"]] + KIND_SHIFT[pr["kind"]]) % n_groups
        groups[f"G{g:02d}"].append(pr["id"])
    return {g: sorted(ids, key=lambda i: sha(f"{RUN_ID}|{i}")) for g, ids in groups.items()}


def lists_used(pr: dict[str, Any]) -> list[tuple[str, str]]:
    """The item lists a pairing shows: ('H', paper) for human issues, ('M', paper) for model issues."""
    if pr["kind"] == "real":
        return [("H", pr["paper"]), ("M", pr["paper"])]
    if pr["kind"] == "placebo":
        return [("H", pr["paper"]), ("M", pr["other_paper"])]
    return [("H", pr["paper"])]


def prompt_ids(prompt: str) -> tuple[set[str], set[str]]:
    a_part, b_part = prompt.split("\n\nList B\n", 1)
    return (set(re.findall(r"^\[(A\d+)\] ", a_part, flags=re.M)),
            set(re.findall(r"^\[(B\d+)\] ", b_part, flags=re.M)))


def answer_problems(raw: Any, ids_a: set[str], ids_b: set[str]) -> list[str]:
    """Format problems of one answer; an empty list means it can be used."""
    if not isinstance(raw, dict) or set(raw) != {"matches"} or not isinstance(raw["matches"], list):
        return ['the file must be {"matches": [...]} and nothing else']
    out, seen = [], set()
    for n, m in enumerate(raw["matches"], start=1):
        if not isinstance(m, dict) or set(m) != {"a_id", "b_id", "label", "score", "reason"}:
            out.append(f"match {n}: needs exactly a_id, b_id, label, score, reason")
            continue
        if m["a_id"] not in ids_a:
            out.append(f"match {n}: a_id {m['a_id']!r} is not in List A")
        if m["b_id"] not in ids_b:
            out.append(f"match {n}: b_id {m['b_id']!r} is not in List B")
        if m["label"] not in LABELS:
            out.append(f"match {n}: label {m['label']!r} is not one of {', '.join(LABELS)}")
        if isinstance(m["score"], bool) or not isinstance(m["score"], int) or not 0 <= m["score"] <= 100:
            out.append(f"match {n}: score must be a whole number from 0 to 100")
        if not isinstance(m["reason"], str) or not m["reason"].strip():
            out.append(f"match {n}: reason is empty")
        if (m["a_id"], m["b_id"]) in seen:
            out.append(f"match {n}: the pair {m['a_id']}/{m['b_id']} is listed twice")
        seen.add((m["a_id"], m["b_id"]))
    return out


def check_folder(folder: pathlib.Path) -> int:
    """Used by the subagents (through check.py) and by collect."""
    bad, n_matches = 0, 0
    tasks = sorted(folder.glob("T??.txt"))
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
        problems = answer_problems(raw, *prompt_ids(t.read_text()))
        for p in problems:
            print(f"{t.stem}: {p}")
        bad += bool(problems)
        n_matches += len(raw["matches"]) if not problems else 0
    print(f"{'OK' if not bad else 'PROBLEMS'}: {len(tasks)} tasks, {len(tasks) - bad} usable, {n_matches} matches")
    return 1 if bad else 0


def agreement(x: dict[str, int], y: dict[str, int]) -> dict[str, Any]:
    keys = sorted(set(x) & set(y))
    a, b = [x[k] for k in keys], [y[k] for k in keys]
    same = sum(i == j for i, j in zip(a, b))
    kappa = pilot.cohen_kappa(a, b)
    return {"n": len(keys), "agree_pct": round(100.0 * same / len(keys), 1) if keys else None,
            "kappa": round(kappa, 2) if kappa is not None else None}


# --------------------------------------------------------------------------
# Stages
# --------------------------------------------------------------------------

def source_pairings() -> tuple[list[str], dict[str, dict[str, Any]]]:
    src = ROOT / "results" / SOURCE_RUN
    sel = pilot.load_selection(src)
    sets = pilot.load_issue_sets(src, sel)
    pairings = pilot.build_pairings(sel, sets)
    for pr in pairings:
        pr["blinded"] = pilot.blind_lists(pr["id"], pr["side1"], pr["side2"])
        pr["prompt"] = pilot.judge_user_prompt(pr["blinded"])
    return [p["paper"] for p in sel["papers"]], {pr["id"]: pr for pr in pairings}


def check_same_as_earlier(pairings: dict[str, dict[str, Any]]) -> int:
    """The two earlier judges must have seen the same lists, with the same side as List A."""
    n = 0
    for judge in EARLIER:
        for pid, pr in pairings.items():
            d = json.loads((ROOT / "results" / SOURCE_RUN / "judge" / judge / f"{pid.replace('::', '__')}.json").read_text())
            assert d["pairing"]["id"] == pid, pid
            assert d["side1_ids"] == [i["id"] for i in pr["side1"]], f"{judge} {pid}: side 1 differs"
            assert d["side2_ids"] == [i["id"] for i in pr["side2"]], f"{judge} {pid}: side 2 differs"
            assert d["list_a_was_side2"] == pr["blinded"]["swapped"], f"{judge} {pid}: List A differs"
            n += 1
    return n


def stage_prepare(args: argparse.Namespace, run_dir: pathlib.Path) -> int:
    papers, pairings = source_pairings()
    checked = check_same_as_earlier(pairings)
    groups = assign_groups(list(pairings.values()), papers)
    for g, ids in groups.items():
        used = [u for i in ids for u in lists_used(pairings[i])]
        assert len(used) == len(set(used)), f"{g} would show a list twice"
    work = pathlib.Path(args.work)
    assignment: dict[str, Any] = {}
    for g, ids in groups.items():
        folder = work / g
        folder.mkdir(parents=True, exist_ok=True)
        assignment[g] = {}
        for n, pid in enumerate(ids, start=1):
            task = f"T{n:02d}"
            (folder / f"{task}.txt").write_text(pairings[pid]["prompt"])
            assignment[g][task] = {"pairing": pid, "prompt_sha256": sha(pairings[pid]["prompt"])}
    check = work / "check.py"
    check.write_text(
        "import pathlib, sys\n"
        f"sys.path.insert(0, {str(pathlib.Path(__file__).resolve().parent)!r})\n"
        "from critique_overlap_third_judge import check_folder\n"
        "raise SystemExit(check_folder(pathlib.Path(sys.argv[1])))\n")
    text = INSTRUCTIONS.format(judge_system=pilot.JUDGE_SYSTEM, check=check)
    (work / "INSTRUCTIONS.md").write_text(text)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "agent_instructions.md").write_text(text.replace(str(check), "check.py"))
    (run_dir / "assignment.json").write_text(json.dumps({
        "source_run": SOURCE_RUN, "n_pairings": len(pairings), "n_groups": len(groups),
        "rule": "group = (position of the paper in the selection + 0 for real, 3 for placebo, "
                "6 for human_human) mod 10; order within a group by SHA-256 of the pairing id",
        "judge_system_sha256": sha(pilot.JUDGE_SYSTEM), "groups": assignment}, indent=2))
    print(f"{len(pairings)} pairings in {len(groups)} groups under {work}; "
          f"{checked} stored judgments checked: same lists and same List A as the two earlier judges")
    return 0


def stage_collect(args: argparse.Namespace, run_dir: pathlib.Path) -> int:
    _, pairings = source_pairings()
    assignment = json.loads((run_dir / "assignment.json").read_text())["groups"]
    work = pathlib.Path(args.work)
    out_dir = run_dir / "judge" / JUDGE_NAME
    out_dir.mkdir(parents=True, exist_ok=True)
    done = missing = 0
    for g, tasks in assignment.items():
        for task, info in tasks.items():
            pr = pairings[info["pairing"]]
            f = work / g / f"{task}.out.json"
            assert sha((work / g / f"{task}.txt").read_text()) == info["prompt_sha256"] == sha(pr["prompt"]), f"{g}/{task}: prompt changed"
            if not f.exists():
                missing += 1
                continue
            raw = json.loads(f.read_text())
            problems = answer_problems(raw, *prompt_ids(pr["prompt"]))
            if problems:
                print(f"{g}/{task}: not usable: {problems[0]}")
                missing += 1
                continue
            matches, invalid = pilot.unblind_matches(raw, pr["blinded"])
            payload = {
                "pairing": {k: pr[k] for k in ("id", "kind", "paper", "side1_desc", "side2_desc")}
                           | ({"other_paper": pr["other_paper"]} if "other_paper" in pr else {}),
                "judge": {"name": JUDGE_NAME, "model_requested": JUDGE_MODEL,
                          "how": "subagent of a Claude Code session; no API call", "group": g, "task": task,
                          "prompt_sha256": sha(pilot.JUDGE_SYSTEM),
                          "schema_sha256": sha(json.dumps(pilot.JUDGE_SCHEMA, sort_keys=True)),
                          "user_prompt_sha256": info["prompt_sha256"],
                          "blinding": "sides assigned to List A/B at random; items shuffled; neutral ids; no source labels",
                          "completed_at": dt.datetime.fromtimestamp(f.stat().st_mtime, dt.timezone.utc).isoformat(timespec="seconds")},
                "list_a_was_side2": pr["blinded"]["swapped"],
                "side1_ids": [it["id"] for it in pr["side1"]],
                "side2_ids": [it["id"] for it in pr["side2"]],
                "matches": matches,
                "invalid_id_matches_dropped": invalid,
                "error": None,
            }
            dest = out_dir / f"{pr['id'].replace('::', '__')}.json"
            text = json.dumps(payload, indent=2, ensure_ascii=False)
            if not dest.exists() or json.loads(dest.read_text())["matches"] != matches:
                dest.write_text(text)
            done += 1
    print(f"{done} judgments stored in {out_dir.relative_to(ROOT)}; {missing} missing or unusable")
    return 1 if missing else 0


def covered(d: dict[str, Any], rule: str) -> tuple[dict[str, int], dict[str, int]]:
    matches, _ = pilot.valid_matches(d)
    c1, c2 = pilot.covered_ids(matches, "side1", rule), pilot.covered_ids(matches, "side2", rule)
    return {i: int(i in c1) for i in d["side1_ids"]}, {i: int(i in c2) for i in d["side2_ids"]}


def load_judgments() -> dict[str, dict[str, dict[str, Any]]]:
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for name, folder in ([(j, ROOT / "results" / SOURCE_RUN / "judge" / j) for j in EARLIER]
                         + [(JUDGE_NAME, ROOT / "results" / RUN_ID / "judge" / JUDGE_NAME)]):
        out[name] = {}
        for f in sorted(folder.glob("*.json")):
            if f.name.endswith(".failed.json"):
                continue
            d = json.loads(f.read_text())
            if "pairing" in d:
                out[name][d["pairing"]["id"]] = d
    return out


def stage_summarize(args: argparse.Namespace, run_dir: pathlib.Path) -> int:
    src = ROOT / "results" / SOURCE_RUN
    rows = scale.judgment_rows(src) | scale.judgment_rows(run_dir)
    judges = [*EARLIER, JUDGE_NAME]
    n_third = len(rows.get(JUDGE_NAME, []))
    boot = {j: scale.bootstrap(rows[j]) for j in judges}
    stored = json.loads((src / "summary.json").read_text())["bootstrap"]["judges"]
    for j in EARLIER:  # the scoring here must give the published numbers for the two earlier judges
        assert boot[j] == stored[j], f"scoring differs from the stored summary for {j}"

    data = load_judgments()
    common = sorted(set.intersection(*(set(data[j]) for j in judges)))
    # An issue counts for the majority if at least two of the three judges count it as covered.
    majority_rows = []
    for pid in common:
        first = data[judges[0]][pid]
        row = {"kind": first["pairing"]["kind"], "paper": first["pairing"]["paper"],
               "n1": len(first["side1_ids"]), "n2": len(first["side2_ids"])}
        for rule in pilot.RULES:
            per_judge = [covered(data[j][pid], rule) for j in judges]
            row[f"c1[{rule}]"] = sum(sum(c[0][i] for c in per_judge) >= 2 for i in first["side1_ids"])
            row[f"c2[{rule}]"] = sum(sum(c[1][i] for c in per_judge) >= 2 for i in first["side2_ids"])
        majority_rows.append(row)
    boot[MAJORITY] = scale.bootstrap(majority_rows)
    summary: dict[str, Any] = {
        "run_id": RUN_ID, "generated_at": pilot.utc_now(), "source_run": SOURCE_RUN,
        "judges": {**EARLIER, JUDGE_NAME: THIRD_LABEL},
        "n_pairings_third_judge": n_third, "n_pairings_all_three": len(common),
        "complete": n_third == len(rows["codex"]),
        "bootstrap": boot, "rules": {},
    }
    for rule in pilot.RULES:
        r: dict[str, Any] = {}
        # Papers in which the model covers a larger share of the evaluators' issues than the evaluators do of each other's
        higher = {}
        for j in [*judges, MAJORITY]:
            by_paper: dict[str, dict[str, dict[str, Any]]] = {}
            for x in (majority_rows if j == MAJORITY else rows[j]):
                by_paper.setdefault(x["paper"], {})[x["kind"]] = x
            both = [p for p, k in by_paper.items() if {"real", "human_human"} <= set(k)]
            n = sum(k["real"][f"c1[{rule}]"] / k["real"]["n1"]
                    > (k["human_human"][f"c1[{rule}]"] + k["human_human"][f"c2[{rule}]"]) / (k["human_human"]["n1"] + k["human_human"]["n2"])
                    for k in (by_paper[p] for p in both))
            higher[j] = {"papers_model_higher": n, "n_papers": len(both)}
        r["papers_model_higher"] = higher
        # Issue-level calls on the pairings that all three judges have
        calls: dict[str, dict[str, dict[str, int]]] = {j: {"real": {}, "human_human": {}, "placebo": {}} for j in judges}
        for pid in common:
            for j in judges:
                d = data[j][pid]
                c1, c2 = covered(d, rule)
                kind = d["pairing"]["kind"]
                calls[j][kind].update({f"{pid}|{i}": v for i, v in c1.items()})
                if kind == "human_human":
                    calls[j][kind].update({f"{pid}|{i}": v for i, v in c2.items()})
        r["agreement"] = {kind: {f"{a} vs {b}": agreement(calls[a][kind], calls[b][kind])
                                 for n, a in enumerate(judges) for b in judges[n + 1:]}
                          for kind in ("real", "human_human")}
        tie: dict[str, Any] = {}
        for kind in ("real", "human_human"):
            cells = {"both": [], "gpt_only": [], "claude_only": [], "neither": []}
            for k, g in calls["codex"][kind].items():
                s = calls["sonnet"][kind][k]
                cells["both" if g and s else "gpt_only" if g else "claude_only" if s else "neither"].append(calls[JUDGE_NAME][kind][k])
            tie[kind] = {c: {"n": len(v), "third_judge_yes": sum(v),
                             "third_judge_yes_pct": pilot.rate(sum(v), len(v))} for c, v in cells.items()}
        r["third_judge_by_earlier_calls"] = tie
        summary["rules"][rule] = r

    # Did a subagent judge differently late in its group, or one subagent differently from the others?
    # Issues covered at score >= 30 in the real and the evaluator-against-evaluator pairings.
    groups = json.loads((run_dir / "assignment.json").read_text())["groups"]
    position = {info["pairing"]: int(task[1:]) for tasks in groups.values() for task, info in tasks.items()}
    group_of = {info["pairing"]: g for g, tasks in groups.items() for info in tasks.values()}

    def tally(key: Any) -> dict[str, dict[str, int]]:
        cells: dict[str, dict[str, int]] = {}
        for pid in common:
            if data[JUDGE_NAME][pid]["pairing"]["kind"] == "placebo":
                continue
            cell = cells.setdefault(key(pid), {"pairings": 0, "issues": 0, **{j: 0 for j in judges}})
            cell["pairings"] += 1
            for j in judges:
                c1, c2 = covered(data[j][pid], "score>=30")
                both = data[j][pid]["pairing"]["kind"] == "human_human"
                cell[j] += sum(c1.values()) + (sum(c2.values()) if both else 0)
                if j == judges[0]:
                    cell["issues"] += len(c1) + (len(c2) if both else 0)
        return dict(sorted(cells.items()))

    summary["by_position_in_group"] = tally(
        lambda pid: f"tasks {(position[pid] - 1) // 3 * 3 + 1} to {(position[pid] - 1) // 3 * 3 + 3}")
    summary["by_group"] = tally(group_of.__getitem__)

    # The human audit sample: what the third judge says about each sampled item (threshold 30)
    audit = None
    if AUDIT_DATA.exists():
        ds = json.loads(AUDIT_DATA.read_text())
        ds = ds["datasets"] if isinstance(ds, dict) and "datasets" in ds else ds
        sample = next((x for x in (ds.values() if isinstance(ds, dict) else ds)
                       if x.get("id") == f"audit_sample_{SOURCE_RUN}"), None)
        if sample:
            best: dict[tuple[str, str], int] = {}
            touched: dict[str, int] = {}
            for pid, d in data[JUDGE_NAME].items():
                if d["pairing"]["kind"] != "real":
                    continue
                for m in pilot.valid_matches(d)[0]:
                    k = (m["side1_id"], m["side2_id"])
                    best[k] = max(best.get(k, -1), m["score"])
                    touched[m["side1_id"]] = max(touched.get(m["side1_id"], -1), m["score"])
            have = {d["pairing"]["paper"] for d in data[JUDGE_NAME].values() if d["pairing"]["kind"] == "real"}
            audit = {"threshold": 30,
                     "pairs": [{**p, "third_judge_score": best.get((p["human_id"], p["model_id"])),
                                "third_judge_proposes": best.get((p["human_id"], p["model_id"]), -1) >= 30}
                               for p in sample["sample"]["pairs"] if p["paper_id"] in have],
                     "unmatched_human": [{**u, "third_judge_best_score": touched.get(u["human_id"]),
                                          "third_judge_matches_it": touched.get(u["human_id"], -1) >= 30}
                                         for u in sample["sample"]["unmatched_human"] if u["paper_id"] in have]}
            by: dict[str, list[int]] = {}
            for p in audit["pairs"]:
                by.setdefault(p["stratum"], []).append(int(p["third_judge_proposes"]))
            audit["by_stratum"] = {s: {"n": len(v), "third_judge_proposes": sum(v)} for s, v in by.items()}
            audit["by_stratum"]["unmatched_human"] = {
                "n": len(audit["unmatched_human"]),
                "third_judge_matches_it": sum(u["third_judge_matches_it"] for u in audit["unmatched_human"])}
    summary["audit_sample"] = audit

    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    (run_dir / "summary.md").write_text(summary_markdown(summary))
    print(summary_markdown(summary))
    return 0


def summary_markdown(s: dict[str, Any]) -> str:
    judges = list(s["judges"])
    cols = [*judges, MAJORITY]
    short = {"codex": "GPT judge", "sonnet": "Claude judge", JUDGE_NAME: "Third judge", MAJORITY: "Two of three"}
    measures = [("real_human_covered", "Evaluator issues the model also raised"),
                ("human_human_both_directions", "Evaluator issues the other evaluator also raised"),
                ("real_minus_human_human", "Difference (percentage points)"),
                ("placebo_human_matched", "Placebo: evaluator issues matched to another paper's model issues"),
                ("real_model_overlapping", "Model issues that match an evaluator issue")]

    def cell(v: dict[str, Any] | None) -> str:
        if not v or v.get("point") is None:
            return "n/a"
        ci = v.get("ci95")
        return f"{v['point']:.1f}" + (f" [{ci[0]:.1f}, {ci[1]:.1f}]" if ci else "")

    out = [f"# Third judge for the 30-paper critique overlap: results ({s['run_id']})", "",
           "Generated by `scripts/critique_overlap_third_judge.py summarize`. AI judges only; no person has checked "
           "these matches yet. Rates are percent of issues; brackets are 95% percentile bootstrap intervals over "
           "papers, computed as for the two earlier judges. \"Two of three\" counts an issue as covered if at least "
           "two of the three judges do.", "",
           f"Third judge: {s['n_pairings_third_judge']} of 90 pairings"
           + ("." if s["complete"] else " (not complete: its rates cover only these pairings and are not comparable yet)."), ""]
    for rule in pilot.RULES:
        out += [f"## {pilot.RULE_LABEL[rule]}", "", "| Measure | " + " | ".join(short[j] for j in cols) + " |",
                "|---|" + "---|" * len(cols)]
        for key, label in measures:
            out.append(f"| {label} | " + " | ".join(cell(s["bootstrap"][j][rule].get(key)) for j in cols) + " |")
        h = s["rules"][rule]["papers_model_higher"]
        out.append("| Papers in which the model's share is the higher one | "
                   + " | ".join(f"{h[j]['papers_model_higher']} of {h[j]['n_papers']}" for j in cols) + " |")
        out += ["", "Agreement on single issues (covered or not), pairings that all three judges have:", "",
                "| Judges | Model against evaluator | Evaluator against evaluator |", "|---|---|---|"]
        ag = s["rules"][rule]["agreement"]
        for pair in ag["real"]:
            a, b = pair.split(" vs ")
            out.append(f"| {short[a]} and {short[b]} | "
                       + " | ".join(f"{ag[k][pair]['agree_pct']}% (kappa {ag[k][pair]['kappa']}, n = {ag[k][pair]['n']})"
                                    for k in ("real", "human_human")) + " |")
        tie = s["rules"][rule]["third_judge_by_earlier_calls"]
        names = {"both": "Both earlier judges: covered", "gpt_only": "Only the GPT judge: covered",
                 "claude_only": "Only the Claude judge: covered", "neither": "Neither: covered"}
        out += ["", "Share of issues that the third judge counts as covered, by what the two earlier judges said:", "",
                "| Earlier judges | Model against evaluator | Evaluator against evaluator |", "|---|---|---|"]
        for c, label in names.items():
            out.append(f"| {label} | " + " | ".join(
                f"{tie[k][c]['third_judge_yes']} of {tie[k][c]['n']}"
                + (f" ({tie[k][c]['third_judge_yes_pct']}%)" if tie[k][c]["n"] else "") for k in ("real", "human_human")) + " |")
        out.append("")
    def count_table(first: str, cells: dict[str, dict[str, int]]) -> list[str]:
        return ([f"| {first} | Pairings | Issues | " + " | ".join(short[j] for j in judges) + " |",
                 "|---|---|---|" + "---|" * len(judges)]
                + [f"| {name} | {c['pairings']} | {c['issues']} | "
                   + " | ".join(f"{c[j]} ({pilot.rate(c[j], c['issues'])}%)" for j in judges) + " |"
                   for name, c in cells.items()])

    out += ["## Position of a task in its group, and the ten subagents", "",
            "A subagent judged nine pairings one after the other. Issues counted as covered at score ≥ 30 in the "
            "real and the evaluator-against-evaluator pairings, by where the pairing stood in its group and by "
            "group. The two earlier judges saw each pairing in a call of its own, so their columns show how the "
            "pairings differ.", "",
            *count_table("Position", s["by_position_in_group"]), "",
            *count_table("Subagent", s["by_group"])]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=["prepare", "collect", "summarize"])
    ap.add_argument("--work", help="folder outside the repository for the subagents' task files and answers")
    args = ap.parse_args()
    if args.stage != "summarize" and not args.work:
        ap.error("--work is needed for prepare and collect")
    run_dir = ROOT / "results" / RUN_ID
    return {"prepare": stage_prepare, "collect": stage_collect, "summarize": stage_summarize}[args.stage](args, run_dir)


if __name__ == "__main__":
    raise SystemExit(main())
