# GPT-6.2 Sol, requested in Pro mode but answered as in ordinary mode

Evaluations of all 60 papers from 27 December 2026, with the prompt, answer format and effort (high) of the runs with the other new models. `run_evaluation.py` is the script that was used.

**Do not report this run as Pro mode.** Pro mode goes over a paper several times and combines the results. OpenAI counted that for one paper only:

- The test paper, Angrist et al. (2023), was sent at normal speed. OpenAI counted 2.9 times the paper's length as input.
- The other 59 papers were sent as background jobs with an 8-hour window, at a lower price. Each answer says `"mode": "pro"`, but OpenAI counted one reading of the paper and one answer.
- OpenAI's usage page for the account shows the same. It has about 4.9 million tokens for this model on that day, which is one reading of each paper plus the answers. With Pro mode it would have been about 13 million.

OpenAI's documentation does not say whether Pro mode works with the 8-hour window. What happened on its side cannot be seen from here. It booked and charged ordinary use, so the 59 answers count as ordinary GPT-6.2 Sol at high effort.

`scripts/run_sol_pro.py` repeated the 59 papers at normal speed on 28 December, in a run of its own: `results/20261228_gpt-6.2-sol-pro-direct_modular_v2/`. The paper uses that run, not this one.

The cost in the run registry (6.61 USD) follows from the counted tokens.
