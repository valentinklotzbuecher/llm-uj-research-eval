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

### AI economics and governance stream

**Funded scope and current practice.** The grant provides for about 15 evaluation packages. The working assumption is roughly two human reports per paper or project (about 30 reports in total). Evaluators receive relevant AI critiques and error checks. The team does not share AI numeric ratings. Useful evaluations come first. Do not withhold or delay useful material solely to improve the study.

**Two ways agreement can arise.** A model may have seen an older public evaluation. Conversely, a critique supplied to an evaluator may shape both their comments and their rating. Freezing a forecast before submission still lets us test how well it predicts AI-assisted evaluations in practice. Agreement alone cannot establish independent judgment.

**Proposed observational comparison.** Keep the existing primary analyses unchanged. For new cases, use the existing workflow to record privately which critique version was offered and when, ideally from delivery records. Distinguish reported use, nonuse and unknown use from other AI assistance. Timestamp and freeze the model’s own assessment and separate forecast before human feedback. Record the paper, model and prompt versions, retrieval context, prior public reviews and whether the forecast used the shared critique. Average errors within project first. Comparisons with unshared outputs are descriptive because model quality, shared errors and selective sharing can affect agreement.

**What could 15 projects tell us?** Start with a decision. How often would AI need to miss a consequential error for human checking to justify its cost? Treat each project as a cluster. Roughly 30 reports and their individual critiques do not provide 30 independent paper comparisons. For paired comparisons, consistent differences with little residual variation can yield precise estimates even here. Frequentist precision depends on the quantity estimated, variance and dependence. Power also depends on the effect size of interest.

A few diagnostic observations can shift a posterior median substantially. A large shift and a narrow posterior are separate possibilities. Show how both depend on plausible priors and model assumptions. Even a precise estimate for these selected papers may transfer poorly to other fields or future models. Judge the evidence by whether it changes the decision. The analysis method remains open.

**Optional two-paper pilot, undecided.** If volunteers can record initial judgments before seeing critiques without disrupting review, check whether subsequent revisions change actionable advice. Use this to assess feasibility. A randomized study would require a separate decision.

### Before expanding the benchmark

- Read the [title-only memory test](https://llm-uj-research-eval.netlify.app/results_ratings#tbl-memory) alongside its [design and limitations](results/20261227_memory_test/README.md). Familiarity with a paper, recall of a published evaluation and an informed guess from the title can all produce agreement. Self-reported recall cannot settle exposure. The title and PDF prompts also differ.
- Have people read the paper and check [critique matches](results/match_audit/README.md) before interpreting coverage. Match accuracy, substantive correctness and practical usefulness require different judgments. Decide whether explicit forecasting belongs in a follow-up paper before expanding the current one.

### Coordinating work

Keep decisions and reproducible methods in GitHub. Use Notion for discussion and link back to the current source. Before a paid run, check open pull requests, recent remote commits and the run registry. Record who is running which model, settings, prompt and paper set in one shared place. Check again before merging for work that landed after review. Separate assistant sessions may have different local context.

## Branch inventory, 28 December 2026

Use `working-paper` for new work and as the base for pull requests. It is the
default branch on GitHub since the December 2026 cleanup.
The branch names below identify historical work, not a list of editions to sync.

| Branch | Purpose and disposition |
| --- | --- |
| `working-paper` | Maintained source and rendered book. Publish from here. |
| `gh-pages` | Generated by the Pages workflow. Never merge this output back. |
| `claude/intelligent-ptolemy-4q1vyx` | PR #5 merged the December comparisons and memory test. PR #6 merged GPT-6.2 Sol Pro (56 of 60 papers, Pro mode confirmed). Restarted from working-paper for the cloud notes and this cleanup. Can be deleted once merged. |
| `claude/stoic-bell-86d4s8` | Partial Astra run. PR #5 includes the original answers and finishes the run. Keep the old runner and configuration in history. |
| `main` | Earlier project site and cloud setup. The issue-comparison tool in working-paper also accepts the environment key and preserves results on dry runs. The notes for cloud sessions are now in `CLAUDE.md` and `AGENTS.md` there. The old annotation monitor stays historical. Keep this branch: it holds the history of `project` and `chatgpt-plan-headless-evals`. |
| `ai-governance-prioritization-2026-10-02` | October shortlist, synthesis and individual research briefs. Keep as provenance. Ongoing prioritization lives in uj-prioritization. |
| `codex/expand-response-checks` | Local paper-response screening snapshot already included. |
| `trial_cleanup` | Experimental file moves, archiving and earlier methods edits. Preserve history without replaying old deletions. |

Deleted on GitHub in the December 2026 cleanup, because their work is kept
elsewhere. The last commit is given so that a branch can be restored.

| Deleted branch | Last commit | Where its work is |
| --- | --- | --- |
| `project` | d3152b3 | In main's history: earlier proposal and site links. The live project site is deployed separately. |
| `chatgpt-plan-headless-evals` | 67a6cea | In main's history: the same snapshot as main before its December cloud setup change. |
| `main-sync-fix` | 60d3b84 | The harvester flag fix is in working-paper (516c8d4). Its PR #2 targeted the old default. |
| `codex/fix-project-signposting` | c56cb34 | Cross-site notices, merged with PR #4 (eb72ac1) and superseded by the current hosting plan. |
| `codex/concordance-terra-sol-three-paper` | ce2d7de | Concordance pilot, merged with PR #3. |
| `refactor/code-improvements` | b55346d | Earlier refactoring, fully in working-paper. |

Review of PR #5 used a temporary detached checkout to isolate local drafts.
The four overall rank correlations reproduced using the documented paper
aliases. The title-only diagnostic does not establish absence of contamination.
The Sol PDF run arrived after the memory-test draft and has uncertain mode.
Its exclusion is now explicit. In a repeated run of 28 December the token counts
confirm Pro mode; it is in Appendix A as GPT-6.2 Sol Pro. Similar panel agreement
does not prove equivalence.
Before drawing conclusions across models, independently check the memory
interpretation and how far GPT-5 Pro's compression generalizes.
