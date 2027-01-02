# A third judge for the 30-paper critique overlap (28 December 2026)

AI-run check (Claude Code, at Valentin Klotzbücher's request). It is not in the paper.

## Why

`results/critique_overlap_scaled_2026-11-10/` compares, for 30 papers, the issues that each evaluator raised with the
issues in a one-shot report by Claude Opus 5.5. Two AI judges decided which issues match. They agree on the direction
(the model raises more of an evaluator's issues than a second evaluator does) and disagree on the level (61% against
35% of an evaluator's issues at the historical rule). No person has checked the matches.

A third judge shows whether the result depends on the judge. It cannot show which judge is right. That needs people:
the audit sample in `results/match_audit/audit_data.json`, shown blind by `scripts/match_audit_blind.py`.

## What was done

- **Same task.** The third judge got the same 90 pairings as the two earlier judges: 30 real ones (all evaluators'
  issues against the model's issues), 30 placebo ones (evaluators' issues against the model's issues for the next
  paper) and 30 that set the first two evaluators against each other. `prepare` rebuilds the blinded lists and checks,
  for all 180 stored judgments, that the two sides and the side shown as List A are the same. The judging rule is the
  earlier judges' system prompt, word for word (same SHA-256, in `assignment.json`).
- **Judge.** Claude Fable 5.2 (`claude-fable-5-2`), as ten subagents of a Claude Code session on 28 December 2026. Each
  subagent judged nine pairings, one after the other. The scripts call no API and need no key: the subagents ran
  inside the session and used its allowance.
- **Groups.** A paper's three pairings went to three different groups, and so did the two pairings that show one
  paper's model issues. No subagent saw a list twice. The rule is in `assignment.json`.
- **Instructions.** Each subagent was given `agent_instructions.md` and its nine task files, each holding exactly the
  text that the earlier judges received as the user message. It was told to decide by reading, to take the tasks in
  order, to use no script or search for matching, and to open no other file.
- **Checks.** A script checked each answer's format (ids exist, label, score, no pair twice), not its content.
  `collect` maps the answers back to the original ids and stores them in the earlier judges' format under
  `judge/fable_subagents/`. `summarize` uses the functions of `scripts/critique_overlap_scale.py` for the rates and the
  bootstrap intervals, and first checks that they give the stored numbers of the two earlier judges.

## Results

`summary.md` has the tables and `summary.json` every number. At the historical rule (a score of 30 or more):

| | GPT judge | Claude judge | Third judge | Two of three |
|---|---|---|---|---|
| Evaluator issues the model also raised | 61.1% | 34.9% | 45.4% | 45.8% |
| Evaluator issues the other evaluator also raised | 35.6% | 21.5% | 27.7% | 26.7% |
| Difference in points, with 95% interval | 25.6 [17.3, 34.9] | 13.4 [7.4, 19.9] | 17.7 [10.6, 25.3] | 19.1 [12.3, 26.8] |
| Placebo: evaluator issues matched to another paper's report | 2.4% | 0.9% | 0.7% | 0.9% |
| Papers in which the model's share is the higher one | 25 of 30 | 23 of 30 | 25 of 30 | 25 of 30 |

"Two of three" counts an issue as covered if at least two of the three judges do.

- **The direction holds.** Under the third judge the model's report raises 45% of an evaluator's issues and a second
  evaluator raises 28%. The interval of the difference excludes zero at all three rules: 17.7 points at a score of 30 or
  more, 12.8 at 45 or more, 15.2 with the label rule.
- **The level stays open.** The third judge lies between the two earlier ones, nearer to the Claude judge. At the
  historical rule all three put the model's share at 1.6 to 1.7 times the second evaluator's.
- **Where the two earlier judges disagree,** the third judge sides with the GPT judge on about four issues in ten (81
  of 193 in the model pairings, 39 of 103 in the evaluator pairings). Where both count an issue as covered it agrees on
  95% and 92%. Where neither does, it finds a match for 3% and 4%.
- **Agreement on single issues** in the model pairings: 85% with the Claude judge (kappa 0.69) and 81% with the GPT
  judge (kappa 0.62). The two earlier judges agree with each other on 72% (kappa 0.47).
- **No subagent stands apart, and there is no sign of drift.** Each of the ten subagents lies between the two earlier
  judges on its own pairings. From the first to the last third of a group the third judge's rate falls from 39% to 34%.
  The earlier judges, who saw each pairing alone, fall by more on the same pairings (56% to 43% and 31% to 27%), so the
  fall comes from the pairings.
- **How the subagents worked.** Each made exactly 20 tool calls, the number needed to read the instructions and nine
  tasks, write nine answers and run the format check once. They took 11 to 22 minutes and 191,000 to 255,000 tokens
  each, about 2.2 million tokens in all, as the session reported them.

## Limits

- **Same family.** The third judge is a Claude model, like the Claude judge (Sonnet 5.5) and like the model that wrote
  the issue lists (Opus 5.5). The lists carry no labels, but a judge may recognise a model's style. Agreement between
  the two Claude judges is therefore weaker evidence than agreement across families.
- **Nine pairings in one context.** The earlier judges saw each pairing in a call of its own. A subagent may judge a
  later task in the light of an earlier one. `summary.md` shows the rates by position in the group.
- **Not verifiable from the answers:** that a subagent judged by reading alone. Its transcript is not stored here.
  The count of tool calls leaves no call for a script or a search, which is a weaker check than a transcript. The
  reasoning effort was the session's and is not recorded.
- **No schema enforcement by an API.** The format check stands in for it.
- **Still AI judges.** Three judges that agree can share an error.

## Files

- `assignment.json`: the ten groups, the pairing behind each task and the hash of each prompt.
- `agent_instructions.md`: what each subagent was told.
- `judge/fable_subagents/`: one file per pairing, in the format of the earlier judges.
- `summary.json`, `summary.md`: rates and intervals for the three judges and for "two of three", agreement between
  the judges, the third judge's call where the earlier two disagree, and its calls on the human audit sample.
  The audit sample part is in `summary.json` only, so that a reviewer does not see it by accident.

To repeat the scoring: `python scripts/critique_overlap_third_judge.py summarize`. Tests:
`python -m unittest tests.test_critique_overlap_third_judge`.
