# GPT-6.2 Sol in Pro mode

Evaluations from 28 and 29 December 2026, with the prompt, answer format and effort (high) of the runs with the other new models. In the paper this run is GPT-6.2 Sol Pro. `run_evaluation.py` is the script that was used, a copy of `scripts/run_sol_pro.py`.

- **Pro mode was at work.** For each paper, OpenAI counted 2.2 to 3.8 times the input tokens of a single reading, 2.7 times on average. In the run of the day before (`results/20261227_gpt-6.2-sol-pro_modular_v2/`) it counted a single reading for 59 of the 60 papers.
- **All 60 papers are rated.** The four with the most input tokens, Bilal and Känzig (2024), Clancy (2024), Hahn et al. (2025) and Kudymowa et al. (2023), were refused on 28 December because the credit of the OpenAI account had run out, and were added on 29 December. `failed/` holds the four refusals, which cost nothing.
- **The answer for Angrist et al. (2023)** is the test paper of the first run, the only one there that was answered in Pro mode.
