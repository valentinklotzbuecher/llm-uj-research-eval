# A check of the evaluators' issue lists (28 December 2026)

AI-run check (Claude Code, at Valentin Klotzbücher's request). It is not in the paper.

## Why

The 30-paper critique overlap (`results/critique_overlap_scaled_2026-11-10/`) rests on lists of issues that Claude
Haiku 5.5 took from 61 published evaluations: 705 issues in all. Each issue carries a quote, and 690 of the 705 quotes
were found word for word in the evaluation. That shows that an issue points to something the evaluator wrote. It does
not show that the list is complete, or that an item says what the evaluator says. If the lists leave out many concerns,
the share of an evaluator's issues that the model or a second evaluator raises is a share of the wrong total.

## What was done

- **Sample.** 12 of the 61 evaluations, at most one per paper: the first 12 in the order of a seeded hash
  (`assignment.json` has the rule and the list). Together they have 142 listed issues.
- **Reader.** Claude Fable 5.2 (`claude-fable-5-2`), as four subagents of a Claude Code session on 28 December 2026,
  three evaluations each. The scripts call no API and need no key: the subagents ran inside the session and used its
  allowance, 7 to 18 minutes and 164,000 to 233,000 tokens each, about 0.8 million tokens in all, as the session
  reported them.
- **Task.** A subagent got the evaluation's text with the list below it and `reader_instructions.md`, which repeat what
  the first reader was told to list. For every listed issue it decided whether the issue is faithful to the evaluation
  (yes, partly, no). It named listed issues that repeat each other. It listed concerns that the evaluation raises and
  the list does not have, each with a quote.
- **Names.** Evaluators' names were taken out of the text before a subagent saw it, with the patterns of the first
  extraction, and again out of everything stored here. Evaluations are named by paper and E1 or E2 only.
- **Checks.** A script checked the format and that the quote of every missed concern is in the evaluation word for
  word. `collect` stores one file per evaluation under `checks/`; `summarize` counts.

## Results

`summary.json` has every number.

| | Count | Share |
|---|---|---|
| Listed issues read | 142 | |
| Faithful to the evaluation | 127 | 89.4% |
| Partly: the item adds, drops or changes something material | 10 | 7.0% |
| Not a concern that the evaluator raises | 5 | 3.5% |
| Listed issues that repeat another one in the same list | 14 | 9.9% |
| Concerns in the evaluations that the lists do not have | 9 | |

- The five items that are not concerns turn a neutral or approving remark into a criticism. One example: the
  evaluator says that it would be unfair to hold a non-systematic review to the standards of a systematic one, and the
  list has "does not follow reporting standards".
- Of the nine missed concerns the reader rated two as major, one as moderate, four as minor and two without a stated
  weight. Both major ones are in one evaluation and are parts of a re-ordering of the analysis that the evaluator
  proposes. Eight of the twelve evaluations have nothing missed.
- Counted this way, the lists hold 128 distinct concerns of the 137 that the second reader sees in the twelve
  evaluations (93%).

What this means for the comparison: the lists are a fair basis, with two small errors.

- Up to 19 of the 142 listed issues (13%) are a repeat or not a concern. The totals are therefore somewhat too large,
  and an issue that is not a concern cannot be matched by anyone. This applies to the model's report and to the second
  evaluator alike.
- About 7% of the concerns are missing from the lists. This works against the second evaluator only: a concern that is
  missing from one evaluator's list cannot match an issue of the other evaluator, while the model's list is complete by
  construction. The share that a second evaluator raises is then a little too low, by less than a tenth of its value
  if the sample is typical.

Both are small next to the gap between the judges (61% against 35% of an evaluator's issues).

## Limits

- **One reader, same family.** The second reader is a Claude model, like the first. A reader who is asked what a list
  misses tends to find something. The missed concerns are candidates, not established omissions.
- **A fifth of the evaluations.** 12 of 61, so the counts are rough.
- **No person has read these.** The check says where a person should look first.
- The reader saw the list while reading, so it did not make a second list of its own. Two independent lists, compared
  by a third reader, would be the stronger design.

## Files

- `assignment.json`: the sample and the hash of each task text.
- `reader_instructions.md`: what each subagent was told.
- `checks/<paper>__E<k>.json`: the reader's call on each listed issue, repeats, and missed concerns with quotes.
- `summary.json`: counts over the sample and per evaluation.

To repeat the counting: `python scripts/critique_overlap_list_check.py summarize`. Tests:
`python -m unittest tests.test_critique_overlap_list_check`.
