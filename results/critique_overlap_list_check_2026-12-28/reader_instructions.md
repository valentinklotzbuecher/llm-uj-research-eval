# Instructions: checking lists of issues against evaluations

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

{"listed": [{"id": "H01", "faithful": "yes", "note": ""}],
 "duplicates": [{"ids": ["H03", "H07"], "note": "both say that the sample is too small"}],
 "missed": [{"text": "...", "quote": "...", "importance": "moderate"}]}

"listed" has one entry for every listed issue, in the order of the list. "duplicates" and "missed"
may be empty lists.

## How to work

- Read the whole evaluation before you look at the list. Then go through the list item by item
  with the text open, and finally go through the evaluation once more, paragraph by paragraph,
  for concerns that the list does not have.
- Decide by reading. Do not use a script or a search to find or judge issues.
- Never write a person's name. Where the text shows [name], a name was taken out.
- When all files are done, run `python3 check.py <your folder>` and fix what it reports. It checks
  the format and that each quote is in the text. Do not change a judgment to satisfy it; if a
  quote is not found, copy it again exactly from the text.
- Open no file other than this one, your task files and your own output files. Do not look at any
  repository and do not search the web.
- Your final message says only that the folder is done and whether the check passed.
