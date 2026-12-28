# GPT-6.2 Sol, requested in Pro mode

Evaluations of all 60 papers from 27 December 2026, with the prompt, answer format and effort (high) of the runs with the other new models. `run_evaluation.py` is the script that was used.

**Not settled: whether Pro mode did its extra work for 59 of the 60 papers.** Do not report this run as Pro mode until it is.

- The test paper, Angrist et al. (2023), was sent at normal speed. OpenAI counted 2.9 times the paper's length as input, so Pro mode went over it several times.
- The other 59 papers were sent as background jobs with an 8-hour window, at a lower price. Each answer says `"mode": "pro"`, but OpenAI counted one reading of the paper and one answer, as in ordinary mode.
- Either Pro mode did not run in that window, or the count is too low. OpenAI had counted too little for Pro answers in background mode before and [said on 6 October 2026](https://community.openai.com/t/api-pro-background-true-no-cache-low-input-tokens/1396583) that this was fixed. Its documentation does not say whether Pro mode works with the 8-hour window.

The cost in the run registry (6.61 USD) follows from these counts. No page of the paper uses this run yet.
