# Memory test, 27 December 2026

What do the newer models remember of The Unjournal's evaluations? GPT-6.3 Astra, GPT-6.2 Sol, Claude Opus 5.6 and
Claude Fable 5.2 were asked with only the title of a paper, without the PDF and without internet access.

- `<model>.jsonl`: all 174 answers of a model, one per line. `recall` asks what the model remembers of The Unjournal's
  evaluation, for 58 evaluated papers and 58 that were considered but not evaluated. `opinion` asks for the model's own
  rating of the evaluated papers and does not mention The Unjournal.
- `summary.txt`: the result and how to read it.

The questions, the choice of the papers and the formulas are in `scripts/memory_test.py`. Run it without an option to print
the result from these files; it then sends nothing. Appendix A of the paper computes its table from the same files. Its intervals can
differ by 0.01 from those in `summary.txt`, because the random draws differ.

What the models say they remember can be wrong. Before publication, the answers were checked for the names of evaluators.
