# Draft: title, abstract and introduction for a descriptive paper

28 December 2026, with the result of the human check added on 31 December. **AI-written draft** (Claude Code, at
Valentin Klotzbücher's request), for Valentin and David to edit.
The numbers from Appendix A are those of 31 December, after GPT-6.2 Sol Pro had rated all 60 papers: the five models now
share 54 papers with evaluations, where they shared 50 on 28 December.
Nothing in the published paper has changed: this file is a proposal, and `index.qmd` and `_quarto.yml` are as they were.
The frame is not agreed between the authors yet.

## The frame in short

- The paper describes how a model's evaluation of a paper differs from the evaluators' evaluation of the same paper. It
  does not claim that a model can replace an evaluator: 55 papers are too few for that, and the papers were public before
  the models were trained.
- **Primary outcome:** the difference between a model's rating and the evaluators' rating of the same paper, criterion by
  criterion. Agreement with the evaluators and the comparison of issues are second.
- No single main model. GPT-5 Pro, which OpenAI has shut down, stands next to the four models of December 2026. The other
  five models stay in Appendix A.
- What needs new evaluations, or asks evaluators or authors something, belongs to a follow-up project ("what does an
  expert add beyond the model").

## Title

The main title is known and linked, so I would keep its words and change what follows them.

1. **Just Ask the Model? LLM and Expert Evaluations of the Same Research Papers** (my suggestion: the question mark turns
   the title from advice into a question, which is what the paper now answers, and the rest says plainly what is compared)
2. Just Ask the Model: How One-Shot LLM Evaluations of Research Differ from Paid Expert Evaluations (says that the paper
   is about differences; longer)
3. Just Ask the Model: A Descriptive Comparison of One-Shot LLM Evaluations and Structured Expert Evaluations (plainest)
4. Same Papers, Different Scales: LLM and Expert Ratings of Research (states the clearest result; drops the known title
   and leaves out the critiques)

The name of the PDF follows the title, so its address changes with any of these.

## Abstract

AI tools that write referee-style feedback are already in use, yet little is known about how their judgments relate to
those of expert evaluators of the same work. We describe what happens when a frontier language model is simply asked.
Each model receives a paper and the rubric of The Unjournal, an open evaluation platform for economics and
social-science research, in a single prompt. It returns what The Unjournal's paid evaluators provide: percentile ratings
on seven criteria with 90% intervals, journal-tier predictions and a written critique. We compare five models from two
developers with the evaluators on 55 papers with published evaluations. Three patterns stand out. First, the level of
the ratings depends on the model: with the same prompt, one model rates the papers 6 percentile points above the
evaluators on average, and four later models 6 to 13 points below. The later models are stricter than the evaluators on
claims, methods, communication and open science, and close to them on a paper's contribution and relevance. Second, the
models order the papers much alike (rank correlations of 0.77 to 0.97), far more than two evaluators do (0.34). Measured
against an evaluator, a model's order and a second evaluator's order cannot be told apart in this sample; the comparison
is imprecise, and the models reach much of their agreement from a paper's title alone. Third, a model's critique raises
more of an evaluator's concerns than a second evaluator's critique does, according to three automated judges. The papers
were public before the models were trained, and so were nearly all evaluations for the four later models. The results
therefore describe how model evaluations differ from expert evaluations. They do not show that a model can stand in for
an expert.

## Introduction

Paragraphs 1 to 3 are the current ones, except for the last sentence of paragraph 2. Paragraphs 4 to 12 are new or
rewritten. Citation keys and footnotes are those of `index.qmd`, so the text can be moved there as it is. The callouts
at the top and bottom of `index.qmd` are not part of this draft (see "What else would change").

Peer review is under strain. Reviewers are hard to find, turnaround times are lengthening, and the system costs an
estimated $1.5 billion per year in the United States alone [@aczel2021billion]. At the same time, generative AI lowers
the cost of producing polished manuscripts; in at least some fields, editors report submission growth that exceeds
reviewer capacity, and explicitly link this trend to LLM-assisted writing [@spitzer2026submission]. This combination
creates demand for automated support in editorial and pre-submission workflows.

Commercial AI reviewer products such as Refine [@refineFAQ] and QED Science [@qedScience2026] already market automated
referee-like feedback directly to authors, while disclaiming that they substitute for human peer review. Their internal
architectures are not publicly documented. Other tools are open. IsItCredible, run by The Catalogue of Errors Ltd, sold
automated "Reviewer 2" reports before retiring its hosted service, and has released that pipeline and its prompts as
open-source code [@isitcredible; @isitcredibleReviewer2]. OpenAIReview [@openAIReview2026] is an open-source pipeline
whose "progressive" method reads a paper in sequence while keeping a running summary of its definitions, equations, and
key claims, at roughly $4 per paper. Meanwhile, publishers are formalizing policies that restrict reviewer use of
general-purpose AI tools[^index-elsevier] while permitting controlled in-house applications for screening tasks
[@elsevierAIPolicy2025; @leung2026policies]. Our study adds a description of the simplest possible setup: what a single
prompt to a frontier model, with no bespoke pipeline, returns for papers that paid experts have evaluated on the same
rubric, and how its ratings and the issues it raises differ from theirs.

*(Paragraph 3, "These developments make the evidentiary gap salient …", with its footnote: unchanged.)*

We therefore ask a descriptive question: when a frontier model is given the same paper and the same rubric as paid
expert evaluators, how do its ratings and its critique differ from theirs?[^index-priorities] We do not test whether a
model can replace an evaluator. That would need many more papers than we have, and papers that the models cannot have
seen. What our setting does allow is a like-for-like description. Both sides answer the same structured questions about
the same papers, so differences in level, in spread and in the order of the papers can be read off criterion by
criterion. The disagreement between two human evaluators of the same paper gives these differences a scale.

The Unjournal setting is well suited to this. It commissions paid expert evaluations using a structured rubric covering
seven percentile criteria with 90% credible intervals plus journal-tier predictions, and publishes the resulting
packages openly rather than making binary accept/reject decisions, which may increase reviewer effort through
accountability and transparency. The resulting ratings and critiques still exhibit substantial inter-rater
variation;[^index-irr] accordingly, we treat human evaluations as a high-quality but noisy reference signal, not ground
truth. The evaluations in our sample were written between 2023 and early 2026, before any of the four newest models we
test was released.

Our approach is minimal by design. Each model receives the PDF of a paper and a fixed prompt that mirrors the
evaluators' rubric. It returns a midpoint and a 90% interval for each of the seven criteria, two journal-tier
predictions and a written assessment. There is no iteration, retrieval augmentation, tool use, or multi-step agentic
loop. This provides a baseline for testing more elaborate evaluation procedures. Structured measurement
tools,[^index-gabriel] steps that verify each flagged problem,[^index-verify] and [prompt-sensitivity
controls]{title="Running the same task under neutral and differently framed prompts, and checking whether the outputs
shift."}[^index-prompt] could improve performance, but added complexity could also amplify shared errors or introduce
new biases. Their incremental value requires comparison on held-out papers.

We ran ten models on up to 60 economics and social-science working papers, 55 of which have published evaluations. The
main text follows five of them. GPT-5 Pro was run in January 2026 and has since been shut down by OpenAI. GPT-6.3 Astra,
GPT-6.2 Sol in Pro mode, Claude Opus 5.6 and Claude Fable 5.2 were run in December 2026 with the same prompt and schema.
Fifty-four papers have ratings from evaluators and from all five models. [Appendix A](results_ratings.qmd) reports the other
five models.

Three patterns stand out. First, the level of the ratings depends on the model. With the same prompt, GPT-5 Pro rates
the papers 6 percentile points above the evaluators' mean on average, and the four later models rate them 6 to 13 points
below it. The later models are stricter than the evaluators on how a paper is executed and presented: on claims,
methods, communication and open science their mean ratings are 7 to 24 points lower. On what a paper contributes they
are close to the evaluators, within about 5 points on advancing knowledge and on global relevance. GPT-5 Pro compresses
its ratings toward the middle of the scale; the later models do not. A rating of 70 thus has no fixed meaning across
models, or between a model and an evaluator, until it has been calibrated.

Second, the models order the papers much alike. Rank correlations between any two of the five models are 0.77 to 0.97;
between two evaluators of the same paper the correlation is 0.34 (95% CI 0.06 to 0.57). Each model's correlation with
the evaluators' mean is 0.53 to 0.60. Adjusted to a single evaluator as the target, which is the fair comparison with a
second evaluator, the estimate for GPT-5 Pro is 0.49, and the interval for its difference from the human pair is wide
and includes zero (−0.10 to 0.37). We therefore cannot say whether a model orders papers more or less like an evaluator
than a second evaluator does. Nor can we say how much of the agreement comes from reading the paper: asked for a rating
from the title alone, the four later models already reach rank correlations of 0.34 to 0.51 with the evaluators' mean,
against 0.53 to 0.60 with the PDF.

Third, a model's critique overlaps with an evaluator's critique more than a second evaluator's does. On 30 papers, a
one-shot report by Claude Opus 5.5 raised 35%, 45% or 61% of an individual evaluator's issues, depending on which of
three automated judges decides what counts as the same issue. A second evaluator raised 22%, 28% or 36% of the same
issues. The judges disagree on the level and agree on the comparison: each puts the model's share at 1.6 to 1.7 times
the second evaluator's. A placebo that pairs the evaluations of one paper with the model's report on another gives 1% to
2%. The judges are language models, and two of the three come from the developer of the model that wrote the reports.
One of the authors therefore read a sample of 40 pairs and 10 unmatched issues without seeing the judges' calls. That
reading accepts most of what each judge proposes (22 of 27, 13 of 14 and 15 of 16 sampled matches). It also accepts
many pairs that a judge calls related but distinct or leaves out. It implies that the report raises about two thirds
of an evaluator's issues at least in part (52% to 77%), and about a quarter if only matches without reservation count.
The sample has no pairs of two evaluators' issues, so the check speaks to the level and not to the comparison with a
second evaluator. Whether the issues that only the model raises are right, and whether the issues that only an
evaluator raises matter more, is not assessed here.

These results describe how model evaluations differ from expert evaluations on papers that both could know. The papers,
and all but two of the evaluation packages, were public before the four later models were trained. Asked what they
remember, the models rarely claim to recall an evaluation, at most 3 of 58, but the two Claude models say that they know
almost all of the papers. Each model rated each paper once, so variation between runs is not measured. The papers are
those that The Unjournal chose to evaluate, not a random draw from the literature.

What follows for use is modest. Ratings from different models, or from a model and a human panel, should not be pooled
or compared without calibration, and a model's rating should not be read as an evaluator's rating in a different voice.
A claim about what a model can add to expert evaluation, or take over from it, needs a prospective design: model
evaluations stored before the human ones exist, for papers posted after the model's training cutoff. The Unjournal's
pipeline of future evaluations allows this. The journal-tier predictions are a first instance: they can be checked
against where a paper is eventually published,[^index-1] which is known for 9 of the 47 papers with predictions from
both sides so far.

## What else would change

Not done; listed so that the size of the change is clear.

- **`_quarto.yml`:** title, abstract and the one-line description.
- **`results.qmd`:** the main table and figures show the five models on the 54 common papers, with the difference from the
  evaluators by criterion first. The comparison against a single evaluator replaces the comparison of the mean absolute
  error (8.6 against 12.2 points), which uses different targets: rating every paper 75 comes as close to an evaluator as a
  second evaluator does (12.3 against 12.0 points). The 12-paper issue comparison leaves the main text.
- **The issue comparison is an analysis of its own:** it uses Claude Opus 5.5 with a prompt that asks for a list of key
  issues, on 30 papers. None of the five rating models wrote those lists: the answers of the December rating runs hold no
  separate list of issues. The text should say so where the comparison is introduced.
- **`discussion.qmd`:** the first paragraph is rewritten. Compression is no longer "the most consistent pattern": it holds
  for GPT-5 Pro only.
- **Appendix A:** the checks of 28 December would be added (below).
- **Book:** the Codex pilot, the persistent-misses diagnostic, the paper-response analysis and the context page on other AI
  review tools would move to the project site or to the follow-up project. This is David's material, so it is his call.
- **Callouts in `index.qmd`:** "What the date above means" stays. The tip on issues can stay under the introduction. The
  related-work note and the author-engagement note would move with the pages they point to.

## Where the numbers come from

| Statement | Source |
|---|---|
| 60 papers, 55 with evaluations, 54 rated by all five models | Appendix A, Table A.3 and its text |
| GPT-5 Pro 6 points above the evaluators' mean, later models 6 to 13 below | Appendix A, Table A.3 ("Bias": +6.1; −5.7, −9.5, −10.7, −12.8) |
| 7 to 24 points lower on four criteria, within about 5 on two | Appendix A, text under Table A.3 |
| Rank correlations between models 0.77 to 0.97 | Appendix A, text above Table A.3 |
| Two evaluators 0.34 (0.06 to 0.57); GPT-5 Pro 0.49 adjusted, difference −0.10 to 0.37 | Results, main agreement table and its text |
| Models with the evaluators' mean 0.53 to 0.60 | Appendix A, Table A.3 |
| Title alone 0.34 to 0.51, with the PDF 0.53 to 0.60 | Appendix A, text under the memory table |
| Issues: 35%, 45% or 61%; 22%, 28% or 36%; placebo 1% to 2% | `results/critique_overlap_scaled_2026-11-10/summary.md` for the first and the third value, `results/critique_overlap_third_judge_2026-12-28/summary.md` for the second |
| One author's reading: 22 of 27, 13 of 14 and 15 of 16 matches accepted; about two thirds (52% to 77%); about a quarter | `results/critique_overlap_human_audit_2026-12-31/README.md`: the judges' label rule; the two shares are a rough extrapolation from the sample (63.5% to 66.2% and 25.1% to 27.7%, with the outer ends of their intervals) |
| All but two evaluation packages public before the later models' cutoffs | Appendix A, "Exposure to the human ratings" |
| At most 3 of 58 evaluations recalled; Claude models know 56 and 57 of 58 papers | `results/20261227_memory_test/summary.txt` |
| 9 of 47 journal outcomes known | Results, journal-tier section |
| Evaluations written between 2023 and early 2026 | New on 28 December: first evaluation published between March 2023 and October 2025 for the 45 papers with a date in `data/critique_eligibility_manifest.csv`; ratings entered until January 2026 |

New checks of 28 December, computed once with ad-hoc code and not yet in the paper. They would become chunks of Appendix A.
They have not been run again since GPT-6.2 Sol Pro got its last four papers on 29 December, and the second one includes
that model:

- GPT-5 Pro agrees with the evaluators' mean on papers whose first evaluation was published after its training cutoff
  (rank correlation 0.58, 21 papers) as much as on the earlier ones (0.53, 24 papers). The intervals are wide.
- The four later models agree less with the later evaluations (0.50 to 0.56) than with the earlier ones (0.60 to 0.70).
- For the two Claude models, the rating from the title alone and the rating with the PDF order the papers almost alike
  (rank correlation 0.85).
- Rating every paper 75 is off by 12.3 points from a single evaluator; a second evaluator is off by 12.0.

Two further checks of 28 December are stored with their scripts and results. Subagents of a Claude Code session ran
them, so they are AI checks:

- **A third judge** for the issue comparison, Claude Fable 5.2 on the same blinded lists
  (`results/critique_overlap_third_judge_2026-12-28/`). The model's report raises 45% of an evaluator's issues and a
  second evaluator 28%, a difference of 18 points (11 to 25). The model's share is the higher one in 25 of 30 papers.
  Where the two earlier judges disagree, the third sides with the more generous one on about four issues in ten.
- **A second reading of 12 of the 61 evaluations** against the issue lists taken from them
  (`results/critique_overlap_list_check_2026-12-28/`). Of 142 listed issues, 127 are faithful to the evaluation, 10
  partly and 5 are not concerns of the evaluator. 14 repeat another listed issue. The reader found 9 concerns that the
  lists do not have, 2 of them major. The lists are a fair basis for the comparison.

The check by a person followed on 28 and 31 December (`results/critique_overlap_human_audit_2026-12-31/`):

- **One author's reading of the 50 sampled items without the judges' calls.** Of the 40 pairs, 12 are the same concern
  to the reviewer, 19 partly and 9 are different. Under the judges' label rule the reviewer accepts 22 of the GPT
  judge's 27 sampled matches, 13 of the Claude judge's 14 and 15 of the third judge's 16. The reviewer also accepts 9
  of 13, 18 of 26 and 16 of 24 pairs that these judges do not propose, mostly as partial. For 2 of the 10 evaluator
  issues that no judge had paired, the reviewer finds a model issue that partly raises it. So the judges' matches are
  seldom spurious, and where partial ends is the open line: the reviewer draws it lower than every judge. A second
  reviewer's answers are not stored yet.
