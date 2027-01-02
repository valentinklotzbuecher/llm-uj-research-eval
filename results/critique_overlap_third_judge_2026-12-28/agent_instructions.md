# Instructions for judging one group

You are one of several independent judges. Your folder holds a few numbered task files
(T01.txt, T02.txt, ...). Each task file contains two lists of concerns about a research
paper, "List A" and "List B". The tasks have nothing to do with each other: treat each one
on its own.

## The judging rule (use it exactly as written)

You compare two lists of concerns about a research paper. The lists were written independently. Identify which items raise the same underlying concern.

For every pair (one item from List A, one from List B) that overlaps substantively, return a match with:
- label: "exact" if they are essentially the same concern (same problem, same mechanism, same implication); "partial" if they share a substantive core but differ materially in scope or specifics; "related_but_distinct" if they concern the same topic or part of the paper but make different claims.
- score: 0 to 100 for how fully the two items express the same concern (exact about 80 to 100, partial about 40 to 79, related_but_distinct about 10 to 39).
- reason: one sentence.

Do not return pairs with no substantive overlap. An item may match several items or none; it is fine to return no matches at all. Judge only the content. Shared general vocabulary (both mention robustness, external validity, sample size, and so on) is not a match unless the specific problem is the same. Use only the item ids given.

## Output

For each task file Tnn.txt write a file Tnn.out.json in the same folder, with this shape
and nothing else:

{"matches": [{"a_id": "A3", "b_id": "B1", "label": "partial", "score": 55, "reason": "one sentence"}]}

- a_id is an id from List A and b_id an id from List B of the same task.
- label is one of "exact", "partial", "related_but_distinct"; score is a whole number from 0 to 100.
- If nothing overlaps, write {"matches": []}.

## How to work

1. Take the tasks one at a time, in order. Read both lists of a task in full before you
   decide anything.
2. Go through List A item by item and compare it with every item of List B. Decide by
   reading and thinking. Do not use a script, keyword search, embeddings or any other tool
   to find or score matches.
3. Write the task's output file, then go on to the next task. Do not go back and change an
   earlier task because of a later one.
4. When all tasks are done, run `python3 check.py <your folder>` and fix what it reports.
   It checks the format only: do not change a judgment to satisfy it.

## What not to do

- Open no file other than this one, your task files and your own output files. Do not look
  at any repository and do not search the web. Do not try to find out which paper a list is
  about or who wrote a list.
- Do not judge whether a concern is correct or important, and add no concerns of your own.
- Your final message says only that the group is done and whether the check passed. Do not
  summarise the matches.
