# A person reads the sampled issue matches without the judges' calls (31 December 2026)

One reviewer so far: Valentin Klotzbücher, an author of the paper. The answers are his. Claude Code kept the record,
computed the comparison and wrote this note at his request. It is not in the paper.

## Why

The 30-paper issue comparison (`results/critique_overlap_scaled_2026-11-10/`) leaves it to AI judges to say which of an
evaluator's issues the model's report also raises. Three judges give three levels: 61%, 35% and 45% of evaluator issues
at a score of 30 or more (`results/critique_overlap_third_judge_2026-12-28/`). No person had checked a match. The
sample for such a check was fixed on 10 November 2026, drawn within each group by a seeded hash
(`results/match_audit/README.md`).

## What was done

- **Sample.** 40 of the 711 pairs of an evaluator issue and a model issue that one of the two first judges returned,
  in four groups by which of them proposes the pair at a score of 30 or more. And 10 of the 198 evaluator issues that
  neither of them paired with any model issue.
- **Blind.** The 50 items came in a fixed order that does not depend on their group. No score, label or reason of any
  judge was shown. For a pair the reviewer read the evaluator issue, a short quotation from the evaluation and the
  model issue, and answered same, partial, different or unsure, in the words the judges were given for exact, partial
  and related but distinct. For an unpaired issue the reviewer read it next to the model's whole list for the paper and
  answered none, unsure, or the model issue that raises it.
- **Two sittings.** Items 1 to 25 on 28 December in a chat with Claude Code, which printed them with
  `scripts/match_audit_blind.py show`. Items 26 to 50 on 31 December in the blind review of the audit page
  (`annotation/ui/` in `unjournal_tools_interfaces`), which shows the same items in the same order and lets the reviewer
  open more of the evaluation or of the model's report. Both gave the same definitions of the answers. Items 1 to 3
  were answered in both.
- **Record.** `data/human_issue_match_annotations/audit/audit_blind_vk.json`, made by `match_audit_blind.py merge` from
  the two files in `sittings/` next to it. The first answer to an item counts.
- **Marks.** Item 22 was answered after Claude Code had summarised passages for the reviewer in a way that leaned to
  one answer: it is marked as assisted. For items 30, 37 and 40 the reviewer opened more of the evaluation, for item 50
  more of the model's report. The judges saw none of that: they had the two lists of short issue texts only.

## The answers

| Group of the sample | Pairs in the run | Read | Same | Partial | Different |
|---|---|---|---|---|---|
| Both judges propose the pair | 253 | 12 | 7 | 4 | 1 |
| Only the GPT judge | 324 | 16 | 3 | 9 | 4 |
| Only the Claude judge | 14 | 6 | 2 | 3 | 1 |
| Neither: a judge returned it with a score below 30 | 120 | 6 | 0 | 3 | 3 |
| All pairs | 711 | 40 | 12 | 19 | 9 |
| Weighted to all pairs | | | 213 | 334 | 164 |

The reviewer accepts 31 of the 40 pairs as the same or partly the same concern. Weighted by the size of the groups
that is 547 of the 711 pairs (77%).

Of the 10 unpaired evaluator issues the reviewer finds a model issue that partly raises it for 2, is unsure about 1
and finds none for 7. The ten lists hold 115 model issues.

## Against the judges

A judge proposes a pair here if it labels the pair exact or partial. That rule compares like with like, because the
labels are defined in the reviewer's words.

| Judge | Of the pairs it proposes, the reviewer accepts | Weighted to all pairs (95% interval) | Of the pairs it does not propose, the reviewer accepts | Same call, weighted |
|---|---|---|---|---|
| GPT judge | 22 of 27 | 81.7% (63.7 to 91.4) | 9 of 13 | 72.7% |
| Claude judge | 13 of 14 | 98.8% (74.9 to 99.5) | 18 of 26 | 50.8% |
| Third judge | 15 of 16 | 93.2% (71.8 to 97.9) | 16 of 24 | 59.0% |
| At least two of the three | 16 of 17 | 93.6% (73.6 to 98.1) | 15 of 23 | 62.0% |

By score the picture is the same. At 30 or more: GPT judge 82.3% (23 of 28), Claude judge 91.2% (16 of 18), third
judge 84.6% (18 of 21). At 45 or more: GPT judge 81.7% (22 of 27), Claude judge 98.2% (7 of 8), third judge 92.0%
(12 of 13).

The reviewer's answer by each judge's label, as exact / partial / related but distinct / pair not returned:

| Reviewer | GPT judge | Claude judge | Third judge |
|---|---|---|---|
| same (12) | 3 / 7 / 0 / 2 | 2 / 5 / 2 / 3 | 2 / 6 / 2 / 2 |
| partial (19) | 2 / 10 / 3 / 4 | 1 / 5 / 7 / 6 | 1 / 6 / 7 / 5 |
| different (9) | 0 / 5 / 1 / 3 | 0 / 1 / 3 / 5 | 0 / 1 / 4 / 4 |

What the answers imply for all 705 evaluator issues, if every pair is accepted at the rate of its group and an
unpaired issue at the rate of the ten lists (2 of 9, the unsure one left out): the model's report raises between
63.5% and 66.2% of them as the same or partly the same concern (95% intervals 52.0 to 74.4 and 55.9 to 76.6). The
first value lets an issue's best pair decide, the second takes its pairs as independent. Under the same rule the
judges give 56.7% (GPT), 28.2% (Claude) and 36.6% (third). Counting only the reviewer's "same", it is 25.1% to 27.7%
(16.9 to 38.1 and 19.5 to 41.5). This is a rough extrapolation from 6 to 16 answers a group, not a count.

## Reading

- **What a judge proposes mostly holds.** The reviewer rejects 5 of the GPT judge's 27 sampled matches, 1 of the Claude
  judge's 14 and 1 of the third judge's 16.
- **The reviewer accepts more than any judge proposes.** Most of the difference is in pairs that the reviewer calls
  partial and a judge calls related but distinct or does not return. The reviewer draws the line between "partly the
  same concern" and "the same topic" lower than the judges do, and furthest from the two Claude judges.
- **For the level** this reading sits at the GPT judge's or above it. About one in five of the GPT judge's matches is
  not accepted, and about as many accepted pairs are not proposed by it (102 against 92 of 711, weighted). By this
  reading the two Claude judges understate the overlap.
- **The level depends on what counts.** With partial matches it is near two thirds of the evaluator issues, with
  "same" alone near a quarter. The judges disagree with each other about the same line.
- **Single pairs.** Reviewer and judge often differ on a given pair: the call is the same on 26, 21 and 23 of the 40
  pairs. The sample holds many pairs on which the judges disagree, so the weighted column is the fairer figure.
  `python scripts/match_audit.py score` gives Cohen's kappa in the sample, unweighted and at a score of 30 or more:
  0.12 with the GPT judge and 0.16 with the Claude judge. Kappa is low when one side accepts most pairs, as the
  reviewer does here.

## What it does not show

- **One reviewer**, who is an author and knows the question. The reviewer knew which text was the model's. No second
  reviewer's answers are stored here yet. With a second file in `data/human_issue_match_annotations/audit/`,
  `python scripts/match_audit.py score` also reports the agreement between reviewers.
- **Few items.** 6 pairs in two of the groups. The intervals allow for that (a rate after 9 of 9 is not taken as
  certain). They do not allow for another reader drawing the line elsewhere.
- **Only the model against an evaluator.** The sample has no pair of two evaluators' issues. It says nothing about the
  comparison of the model with a second evaluator, which is the comparison the paper reports.
- **No unrelated pairs.** Every sampled pair was returned by a judge, so how often the reviewer would accept a pair
  that no judge linked was not measured with pairs. The ten lists give a hint: 2 of 115 model issues.
- **Another task than the judges'.** A judge matched two whole lists. The reviewer read one pair at a time, with the
  quotation. Two texts side by side may invite a reader to find common ground. On the page the reviewer accepted 18 of
  21 pairs, in the chat 13 of 19. The mix of groups does not explain that, and with 40 pairs it can be chance.
- **The issue texts are taken as given.** Item 19's evaluator issue is one of the five that the list check of
  28 December found not to be a concern of the evaluator (`results/critique_overlap_list_check_2026-12-28/`). The
  reviewer called the pair the same, which is true of the two texts.

## How much hangs on single answers

- **Without the five marked answers** (22, 30, 37, 40, 50) the weighted shares are 84.2% for the GPT judge, 98.6% for
  the Claude judge and 92.7% for the third judge.
- **Item 22.** Recorded as none. The reviewer's first reading was a partial match with one model issue. Counted so,
  3 of the 10 unpaired issues have a match. Each of these ten answers moves the implied share of all issues by about
  3 points.
- **Items answered twice.** Items 1 and 3 got the same answer in both sittings. Item 2 was "same" in the first and
  "partial" in the second, a match both times.

## Files

- `summary.json`: every number above. `python scripts/match_audit_blind.py summary --reviewer vk --out <this folder>`
  writes it again.
- `items.md`: each of the 50 items with the reviewer's answer next to the three judges' labels and scores. It shows the
  judges' calls: a reviewer who has not answered all items yet does not read it.
- `python scripts/match_audit_blind.py report --reviewer vk`, with `--threshold 45`, `--rule label` or
  `--without assisted,more_context,model_context`, prints one comparison.
