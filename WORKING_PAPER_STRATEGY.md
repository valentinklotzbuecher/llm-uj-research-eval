# One maintained project version

Updated 7 September 2026 following David's request to avoid multiple maintained forks.

`working-paper` is the canonical maintained branch for the manuscript, analysis,
tools, and project documentation in this repository. This checkout should
normally stay on that branch. Earlier advice to maintain separate analysis
and prose branches is superseded.

- Integrate completed feature work into `working-paper`. Feature branches are
  temporary development aids, not separately maintained editions.
- Keep broader context, proposals, and exploratory appendices in the same
  source tree. Different audiences can have different navigation or generated
  views without independently maintained copies of the analysis.
- Treat `main`, `project`, and older feature branches as historical snapshots
  unless a specific outstanding change needs integrating. Preserve existing
  public URLs and annotations; archival availability does not require active
  maintenance of another source version.
- Keep research exclusions, prompts, and statistical fixes in this canonical
  source. Do not maintain divergent fixes across hosting branches.

See `HOSTING_PLAN.md` for the public destinations. GitHub Pages currently
deploys the prebuilt `_book/` directory from `working-paper`; source commits
must be rendered and checked before a publication update. Generated HTML and
PDF are release artifacts, not separate editable versions of the manuscript.

A local commit or merge does not publish changes. Push and deployment remain
separate actions. Branch deletion and changes to external hosting settings
are unnecessary for consolidating the source.

## Research questions

*AI-generated synthesis by OpenAI Codex, 28 December 2026. Proposed priorities for discussion. The current paper addresses the first question. The others need additional evidence.*

1. **How do models evaluate the same papers?** Compare their own ratings, severity, spread and choice of critiques with other models and with individual humans. Use human–human agreement on the same papers for context. Show uncertainty and concrete disagreements. Keep fine-grained field comparisons exploratory. The [tool comparison draft](docs/ai_review_tool_comparison_protocol.md) extends this question to different workflows.
2. **How well can a model predict what people will say?** The existing full-paper prompt asks for the model’s own assessment. On incoming papers, separately ask it to forecast a typical Unjournal evaluation. Freeze both outputs on the same inputs before human reports arrive. For example, compare each output’s absolute error against the same individual overall ratings, averaging within paper first. Include a simple historical baseline fixed in advance. Predicting people accurately does not establish that their judgments are correct.
3. **Which system helps whom, at what cost?** An author deciding what to revise and a research user deciding how much to rely on a claim may value different points. For each use, check which consequential insights a person with ordinary AI access contributes beyond a strong AI review, and which the AI contributes beyond the person. Distinguish points absent from the AI review from points the model failed to predict. A surprise could be an error. Verify it against the evidence and record the change in advice and the time required.

### Before expanding the benchmark

- Read the [title-only memory test](https://llm-uj-research-eval.netlify.app/results_ratings#tbl-memory) alongside its [design and limitations](results/20261227_memory_test/README.md). Familiarity with a paper, recall of a published evaluation and an informed guess from the title can all produce agreement. Self-reported recall cannot settle exposure. The title and PDF prompts also differ.
- For new cases, log prior public versions, available reviews, retrieval, model context and any exposure to the study outputs. Record ordinary AI assistance separately. A prospective forecast can target current practice, including AI use. Testing the effect of supplying a review requires a separate design.
- Have people read the paper and check [critique matches](results/match_audit/README.md) before interpreting coverage. Match accuracy, substantive correctness and practical usefulness require different judgments. Decide whether explicit forecasting belongs in a follow-up paper before expanding the current one.

### Coordinating work

Keep decisions and reproducible methods in GitHub. Use Notion for discussion and link back to the current source. Before a paid run, check open pull requests, recent remote commits and the run registry. Record who is running which model, settings, prompt and paper set in one shared place. Check again before merging for work that landed after review. Separate assistant sessions may have different local context.

## Branch inventory, 28 December 2026

Use `working-paper` for new work and as the base for pull requests. GitHub
still opens on `main` until an administrator changes the repository setting.
The branch names below identify historical work, not a list of editions to sync.

| Branch | Purpose and disposition |
| --- | --- |
| `working-paper` | Maintained source and rendered book. Publish from here. |
| `gh-pages` | Generated by the Pages workflow. Never merge this output back. |
| `claude/intelligent-ptolemy-4q1vyx` | PR #5 merged the December comparisons and memory test. The branch was then restarted from working-paper for the direct Sol run of 28 December (0d8eb13, now 0d3c0e0): Pro mode confirmed, 56 of 60 papers, in Appendix A as GPT-6.2 Sol Pro. |
| `claude/stoic-bell-86d4s8` | Partial Astra run. PR #5 includes the original answers and finishes the run. Keep the old runner and configuration in history. |
| `main` | Earlier project site and cloud setup. The issue-comparison tool now accepts the environment key and preserves results on dry runs. The old annotation monitor stays historical. |
| `project` | Earlier proposal and site links, also in main's history. The live project site is deployed separately. |
| `chatgpt-plan-headless-evals` | Same snapshot as main before its December cloud setup change. |
| `main-sync-fix` | PR #2 targets the old default. Its harvester flag fix is already in working-paper (516c8d4). |
| `ai-governance-prioritization-2026-10-02` | October shortlist, synthesis and individual research briefs. Keep as provenance. Ongoing prioritization lives in uj-prioritization. |
| `codex/fix-project-signposting` | Historical cross-site notices superseded by the current hosting plan. |
| `codex/concordance-terra-sol-three-paper` | Concordance pilot history already included in working-paper. |
| `codex/expand-response-checks` | Local paper-response screening snapshot already included. |
| `refactor/code-improvements` | Earlier refactoring already included. |
| `trial_cleanup` | Experimental file moves, archiving and earlier methods edits. Preserve history without replaying old deletions. |

Review of PR #5 used a temporary detached checkout to isolate local drafts.
The four overall rank correlations reproduced using the documented paper
aliases. The title-only diagnostic does not establish absence of contamination.
The Sol PDF run arrived after the memory-test draft and has uncertain mode.
Its exclusion is now explicit. In a repeated run of 28 December the token counts
confirm Pro mode; it is in Appendix A as GPT-6.2 Sol Pro. Similar panel agreement
does not prove equivalence.
Before drawing conclusions across models, independently check the memory
interpretation and how far GPT-5 Pro's compression generalizes.
