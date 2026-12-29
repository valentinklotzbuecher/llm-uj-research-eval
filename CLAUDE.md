# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a research project that uses LLMs to evaluate academic research papers based on The Unjournal's metrics, and compares the results to human evaluations. The project is built as a Quarto book combining R (for data analysis/visualization) and Python (for LLM API calls and evaluation pipeline).

**Live site:** https://llm-uj-research-eval.netlify.app

**Funding context:** The project is actively seeking funding through grant proposals. The `proposal.qmd` chapter contains a detailed proposal for Coefficient Giving's "AI for Forecasting and Sound Reasoning" RFP. Grant reviewers are directed to this chapter via a signpost callout on the landing page.

### Dual Hosting Setup

The project maintains two hosted versions from different branches:

| Branch | Host | URL | Purpose |
|--------|------|-----|---------|
| `main` | Netlify | https://llm-uj-research-eval.netlify.app | Full project site with all chapters, appendices, proposal |
| `working-paper` | GitHub Pages | https://valentinklotzbuecher.github.io/llm-uj-research-eval/ | Concise self-contained research paper (Introduction, Methods, Results, Discussion) |

**Key differences:**
- **main branch**: Multi-chapter Quarto book with extensive appendices, code visibility, grant proposal
- **working-paper branch**: Streamlined 4-chapter paper structure, Hypothes.is annotations enabled, PDF output

**Cross-linking:** The Netlify site (main) includes a callout and sidebar link to the GitHub Pages working paper.

**Hypothes.is annotations:** The working-paper site has `hypothesis: true` enabled for collaborative annotation. Annotations are tagged with `migrated` and `todo` for tracking unresolved feedback.

## Environment Setup

This project uses **both R and Python** in a mixed environment:

### Python Environment (via conda)

```bash
# Create/update the conda environment
conda env create -f environment.yml  # first time
conda env update -n qpy311 -f environment.yml  # update existing

# Activate
conda activate qpy311

# Tell Quarto which Python to use
export QUARTO_PYTHON="$(which python)"
```

The conda environment `qpy311` includes Python 3.11, OpenAI client, pdfplumber, pandas, numpy, and Jupyter components.

### R Environment (via renv)

```r
# In RStudio or R console
install.packages("renv")
renv::restore()
```

The R packages are managed in `renv.lock`. Key dependencies include ggplot2, dplyr, tidyr, and related tidyverse packages.

### API Keys

- OpenAI API key must be in `key/openai_key.txt` (git-ignored)
- The Python code reads this file automatically on startup

### Claude Code cloud sessions

Cloud sessions should use the `llm-uj-research-eval` environment. Its setup script installs everything under `/opt/uj`: R 4.2.3 with the `renv.lock` versions (plus `reticulate`, which the Python chunks in `results_critiques.qmd` need), Quarto, a Python 3.11 venv, and the Codex CLI. The environment variables `QUARTO_PYTHON`, `RENV_PATHS_LIBRARY` and `LANG` point the tools there, so do not run `renv::restore()` or create a `.venv`.

- Python: `$QUARTO_PYTHON script.py`. Render: `quarto render file.qmd --to html`. A full render takes several minutes, mostly on `appendix_llm_traces.qmd`; run it in the background.
- `OPENAI_API_KEY` is a placeholder there. The real key is a network secret for `api.openai.com`, which the proxy adds to each request. Do not replace it or create `key/openai_key.txt`.

**Calling GPT Astra** (`gpt-6.3-astra`; [model page](https://developers.openai.com/api/docs/models/gpt-6.3-astra)):

- *API credits:* set `OPENAI_MODEL=gpt-6.3-astra` and a new `UJ_RUN_ID` for the `methods.qmd` pipeline, or pass `--model gpt-6.3-astra` to `tools/compare_issues_llm.py`. The focal-paper chunks use the hard-coded `FOCAL_MODEL`.
- *Headless Codex, API credits:* does not work with the current OpenAI organization. OpenAI refuses Codex on keys from organizations enrolled in the monthly API credits benefit (`codex_byok_restricted_by_api_credit_promo`, seen December 2026).
- *Headless Codex, ChatGPT plan:* run `codex login --device-auth` once per new session (the user opens the link and enters the code), then `codex exec -s read-only "prompt" < /dev/null` without `CODEX_API_KEY`. Not yet tested.

`compare_issues_llm.py` replaces `results/key_issues_comparison_results.json` on every real run, even with `--paper`. Copy the existing results elsewhere first.

Batch runs over all papers cost real money: confirm the scale with the user first. On `gpt-6.3-astra`, all 60 papers cost about $48, or $0.80 each on average.
The 2026-12-24 Astra set is complete: combined CSVs and the comparison script (`combine_and_compare.py`) are in `results/20261224_gpt-6.3-astra_modular_v2_60paper/`. For a resumable batch runner to adapt, see `run_evaluation.py` in the matching `_remaining49` directory.

## Building and Rendering

### Render the full site

```bash
quarto render
```

Output goes to `_book/` directory.

### Render a single document

```bash
quarto render index.qmd
quarto render methods.qmd
quarto render results.qmd
```

### Check your setup

```bash
quarto check
```

### Preview during development

```bash
quarto preview
```

## Project Architecture

### Document Structure

The Quarto book is organized into chapters:

- **index.qmd**: Landing page with introduction, motivation, related work, team info, and budget overview. Includes a signpost callout directing grant reviewers to the proposal chapter.
- **methods.qmd**: Data sources, LLM evaluation pipeline, system prompts, JSON schema
- **results_ratings.qmd**: Quantitative analysis comparing LLM vs human ratings (correlations, agreement metrics, calibration)
- **results_critiques.qmd**: Qualitative comparison of LLM key issues vs human expert critiques (side-by-side display)
- **proposal.qmd**: Grant proposal for Coefficient Giving's "AI for Forecasting and Sound Reasoning" RFP. Contains project scope, methodology, team details, budget scenarios, timeline, and deliverables. This is the primary document for grant reviewers.
- **references.qmd**: Bibliography

**Appendices:**
- **appendix_llm_traces.qmd**: Full assessment summaries and reasoning traces from LLM evaluations
- **paper_response_analysis.qmd**: Separate analysis tracking whether authors updated papers in response to Unjournal evaluations (not part of main LLM evaluation discussion)

**UI Conventions:**
- Use `::: {.callout-note collapse="true"}` for secondary content that should be collapsed by default (e.g., detailed parameter tables, risk assessments, advisor lists)
- Use `::: {.callout-tip}` for navigation signposts (e.g., directing grant reviewers to the proposal)
- Use `::: {.callout-warning}` for work-in-progress notices

Configuration: `_quarto.yml`

### Data Flow and Directory Structure

**IMPORTANT: Data directory organization:**

- **`data/`**: Production LLM evaluation results (large runs, ~50 papers)
  - `metrics_long.csv` - Primary data file used by `results.qmd` and `slides_vk/index.qmd` (gpt-4, baseline_sept_2024)
  - `combined_long.csv` - All metrics combined (gpt-4, baseline_sept_2024)
  - `tiers_long.csv` - Journal tier predictions (gpt-4, baseline_sept_2024)
  - `metrics_long_gpt-5.csv`, `combined_long_gpt-5.csv`, `tiers_long_gpt-5.csv` - GPT-5 comparison run (gpt5_oct_2024)
  - Pre-computed human evaluation data (`.rds` and `.csv` files)
  - `unjournal_evaluations/` - Markdown exports of Unjournal evaluations (synced weekly via GitHub Actions)

- **`results/`**: New/test runs and metadata tracking
  - `llm_runs_metadata.csv` - Master tracking file for all evaluation runs
  - `jobs_index.csv` - Active job status tracking
  - `{run_id}/` - Isolated directories for tracked runs (see Tracking System below)

- **`papers/`**: Input PDF files for evaluation

**Standard data flow:**

1. **Input**: PDFs of research papers in `papers/` directory
2. **Processing**: Python code in `methods.qmd` uploads PDFs to OpenAI API and gets structured JSON evaluations
3. **Storage**: Evaluation results saved to `results/` or `results/{run_id}/` as CSV files:
   - `combined_long.csv`: All metrics in long format
   - `metrics_long.csv`: Percentile ratings (0-100 scale)
   - `tiers_long.csv`: Journal tier predictions (0-5 scale)
   - `json/`: Individual paper response files
4. **Analysis**: R code chunks in `results.qmd` read CSVs from `data/` directory (production data)

### Key Python Components (in methods.qmd)

The LLM evaluation pipeline includes:

- **File Upload & Caching**: Content-hashed file IDs stored in `cache/file_ids.json` to avoid re-uploading PDFs
- **Rate Limiting**: `TokenPacer` class manages TPM (tokens per minute) and RPM (requests per minute) limits with exponential backoff
- **Structured Output**: JSON Schema enforcement via OpenAI's structured outputs API
- **Retry Logic**: `call_with_retries()` handles 429 rate limits and transient errors
- **Schema**: `COMBINED_SCHEMA` defines all metrics (7 percentile ratings + 2 tier predictions), each with midpoint/bounds and rationale

**Metrics evaluated:**
- Percentile (0-100): overall, claims_evidence, methods, advancing_knowledge, logic_communication, open_science, global_relevance
- Tiers (0-5): tier_should, tier_will

### System Prompts

**Current approach:** The active system prompt is defined directly in `methods.qmd` as `SYSTEM_PROMPT_COMBINED` and is injected into the API call.

**Prompt modularization system:** The `prompts/` directory contains a modular prompt management system:

- **`prompts/components/`**: Reusable prompt components (guidelines, calibration instructions, schema definitions, metric definitions)
- **`prompts/versions/`**: Complete versioned prompts (v1_baseline_sept2024, v2_ignore_authors, v3_assessment_first, v4_assessment_expanded)
- **`prompts/builder.py`**: Utilities for composing prompts from components
- **`prompts/README.md`**: Complete documentation of the modular system

This system enables:
- Version control of prompts with clear lineage
- Reusable components across versions
- Easier A/B testing and experimentation
- Clear documentation of what changed between versions

**See `prompts/README.md` for detailed usage instructions.**

### LLM Evaluation Run Tracking System

**Purpose:** Track all LLM evaluation runs with complete metadata including model, prompt version, papers evaluated, and output locations. Ensures reproducibility and enables systematic comparison between different prompts/models.

**Key files:**
- `track_llm_run.py` - CLI tool for managing evaluation runs
- `results/llm_runs_metadata.csv` - Master tracking file (one row per run)

**Tracked metadata fields:**
- `run_id`: Unique identifier (format: `YYYYMMDD_model_promptversion`)
- `date`, `model`, `prompt_version`, `prompt_description`
- `prompt_file`: Location of prompt text or reference to source (e.g., `methods.qmd:SYSTEM_PROMPT_COMBINED`)
- `num_papers`, `papers_evaluated`: Paper count and comma-separated list
- `output_combined_long`, `output_metrics_long`, `output_tiers_long`, `output_json_dir`: Output file paths
- `notes`: Additional context about the run
- `status`: `in_progress`, `completed`, or `failed`

**CLI commands:**

```bash
# Start a new run (creates directory structure and metadata entry)
python track_llm_run.py start \
  --model gpt-5-pro \
  --prompt-version v3_diagnostic \
  --description "Testing diagnostic assessment approach" \
  --notes "Selected 10 papers with strong methodological critiques" \
  --prompt-file my_prompt.txt  # Copy prompt to run directory
  # OR
  --prompt-source "methods.qmd:line_312"  # Reference prompt location

# Complete a run (mark as done, record papers evaluated)
python track_llm_run.py complete 20251104_gpt-5-pro_v3_diagnostic \
  --papers "Paper1,Paper2,Paper3" \
  --notes "All evaluations completed successfully"

# List all runs
python track_llm_run.py list
python track_llm_run.py list --status completed

# Show detailed run information
python track_llm_run.py show 20251104_gpt-5-pro_v3_diagnostic
```

**Directory structure for tracked runs:**

```
results/
├── llm_runs_metadata.csv                    # Master tracking file
├── {run_id}/                                # Isolated run directory
│   ├── run_config.json                      # Run configuration & timestamps
│   ├── system_prompt.txt                    # Prompt text (if --prompt-file used)
│   ├── combined_long.csv                    # All metrics
│   ├── metrics_long.csv                     # Percentile ratings
│   ├── tiers_long.csv                       # Journal tiers
│   └── json/                                # Individual paper responses
│       ├── Paper1.response.json
│       └── Paper2.response.json
```

**Integration with methods.qmd pipeline:**

The pipeline in `methods.qmd` writes outputs to `results/` by default. To use tracking:

1. **Before running evaluation**: Start a tracked run
   ```bash
   python track_llm_run.py start --model gpt-5-pro --prompt-version test_v1 \
     --description "Testing new prompt" --prompt-source "methods.qmd:SYSTEM_PROMPT_COMBINED"
   ```

2. **Modify output paths** in `methods.qmd` Python chunks to write to `results/{run_id}/` instead of `results/`
   ```python
   RUN_ID = "20251104_gpt-5-pro_test_v1"  # From track_llm_run.py start
   OUT = pathlib.Path("results") / RUN_ID
   ```

3. **After evaluation completes**: Mark run as complete
   ```bash
   python track_llm_run.py complete 20251104_gpt-5-pro_test_v1 \
     --papers "Paper1,Paper2,Paper3"
   ```

**Promoting results to production:**

When a tracked run is ready to use in `results.qmd`:
1. Copy the run's CSV files to `data/` directory
2. Update file references in `results.qmd` if needed (currently uses `data/metrics_long.csv`)
3. Document the promotion in the run's notes field

**Current tracked runs:**

See `results/llm_runs_metadata.csv` for complete history. Major runs include:
- `baseline_sept_2024`: Initial baseline (~50 papers, gpt-4) → `data/combined_long.csv`, `data/metrics_long.csv`
- `gpt5_oct_2024`: GPT-5 comparison run (~50 papers) → `data/combined_long_gpt-5.csv`, `data/metrics_long_gpt-5.csv`
- `improved_prompt_oct28_2024`: Diagnostic assessment approach (2 papers, test run, gpt-5)
- `20251104_gpt-5_systematic_10paper_v1`: 10-paper systematic evaluation (in_progress)

### Configuration Parameters

Global parameters are set in `setup_params.R`:

```r
model_choice <- "gpt-5"
data_path <- "data/"
results_path <- "results/"
papers_path <- "papers/"
n_papers <- length(list.files(papers_path, pattern = "\\.pdf$"))
```

This file is sourced at the top of each `.qmd` document.

### Paper Response Analysis Pipeline

The `paper_change_analysis/` directory contains a separate analysis pipeline:

**Purpose:** Track whether authors updated papers in response to Unjournal evaluations

**Key scripts:**
- `scripts/analyze_paper_changes.py`: Main pipeline that:
  - Matches papers between "before" (evaluation-time) and "after" (latest) versions
  - Extracts text from PDFs using pdfplumber
  - Computes line-level diffs to identify changes
  - Matches papers to evaluations using title extraction from markdown files
- `scripts/generate_potential_matches.py`: Helper to create manual matching workflow
- `scripts/llm_change_attribution.py`: (Optional) LLM analysis to assess if changes reflect evaluator feedback

**Location:** `side_projects/paper_change_analysis/`

**Data inputs:**
- `papers/` and `more_papers/`: Before versions (at evaluation time)
- `latest_papers_post_UJ/`: After versions (latest available)
- `latest_papers_post_UJ/metadata.csv`: Paper titles and metadata
- `data/unjournal_evaluations/*.md`: Evaluation files with paper titles (synced weekly via GitHub Actions)

**Data outputs:**
- `change_analysis_results.json`: Full results with line counts, text changes, evaluation matches
- `change_analysis_summary.csv`: Summary statistics
- `extracted_texts/`: Cached PDF text extractions

**Key technique:** Evaluation matching uses regex to extract paper titles from markdown files (e.g., `Evaluation 1 of "Paper Title"`) and fuzzy matches against metadata titles.

### Side Projects

The `side_projects/` directory contains separate analysis pipelines and utilities:

- **`paper_change_analysis/`**: Pipeline to track whether authors updated papers in response to Unjournal evaluations (see separate section below)
- **`openalex_work_finding_citers/`**: Scripts for identifying citing papers using OpenAlex API
- Other experimental analyses not part of the main LLM evaluation pipeline

These are not part of the main evaluation or analysis pipelines.

### Issue Annotation Tool (Manual Concordance Labeling)

**Purpose:** Browser-based UI for manually labeling the concordance between human expert critiques and LLM-identified key issues. Enables systematic assessment of coverage, precision, and alignment.

**Location:** `tools/issue_annotation_ui/`

**Key files:**
- `tools/build_issue_annotation_data.py` - Data builder that parses human critiques and LLM responses
- `tools/issue_annotation_ui/index.html` - Main annotation interface
- `tools/issue_annotation_ui/app.js` - Application logic with localStorage persistence
- `tools/issue_annotation_ui/data.json` - Generated annotation dataset
- `tools/issue_annotation_ui/README.md` - Quick reference

**Workflow:**

1. **Generate annotation data:**
   ```bash
   python3 tools/build_issue_annotation_data.py
   ```
   This parses `results/key_issues_comparison.json` and LLM response JSONs, extracts individual human issues with severity labels, and outputs `data.json` and `data.js`.

2. **Open the UI:**
   Open `tools/issue_annotation_ui/index.html` in a browser (no server required).

3. **Annotate each human issue:**
   - Select a paper from the dropdown
   - For each human-identified issue:
     - Set **match score** (0-1): How well do LLM issues capture this concern?
     - Set **confidence** (0-1): How certain are you of this assessment?
     - Check **"Context not shared with LLM"** if the human critique references information the LLM didn't have access to
     - **Link to LLM issues**: Check boxes for which LLM issues correspond to this human issue
     - Add **discussion notes** explaining your reasoning

4. **Export annotations:**
   - Download as JSON or CSV for analysis
   - Annotations are auto-saved to browser localStorage

**Data schema:**

Human issues are parsed from Coda critiques with heuristic extraction:
- Severity labels normalized to: `necessary`, `optional`, `unsure`
- Evaluator attributions (E1, E2, DR) preserved in issue text
- Enumerated lists and sentence boundaries used as delimiters

**Export fields:**
- `annotator`, `paper_id`, `paper_title`
- `human_issue_id`, `human_issue_text`, `severity`
- `match_score`, `match_confidence`, `context_not_shared`
- `linked_llm_issue_ids` (comma-separated)
- `discussion`

**Integration with analysis:**

Exported annotations can be used in `results_critiques.qmd` to compute:
- Coverage: % of human issues with match_score > threshold
- Precision: Via linked LLM issues analysis
- Inter-rater reliability: If multiple annotators label the same papers

### LLM Critique Comparison Tool

**Purpose:** Use GPT 5.2 Pro to perform detailed issue-by-issue matching between human expert critiques and LLM-identified key issues. This provides more accurate semantic matching than embedding-based cosine similarity.

**Location:** `tools/compare_issues_llm.py`

**Input/Output:**
- **Input:** `results/key_issues_comparison.json` (paper mappings with human critiques and LLM issues)
- **Output:** `results/key_issues_comparison_results.json` (detailed comparison results)

**Commands:**

```bash
# Run the full comparison (requires OpenAI API key with credits)
python tools/compare_issues_llm.py

# Process a single paper (useful for testing)
python tools/compare_issues_llm.py --paper Benabou_et_al._2023

# Dry run - parse and format without calling API
python tools/compare_issues_llm.py --dry-run

# Use a different model
python tools/compare_issues_llm.py --model gpt-4o
```

**Output format:**

The script produces detailed JSON with:
- `matched_pairs`: Each human issue with matching LLM issue(s), including:
  - `label`: Short description of the shared concern (5-10 words)
  - `match_quality`: 0-100% score
  - `match_explanation`: Brief explanation of the match
  - `detailed_discussion`: Longer analysis comparing how human and LLM framed the issue
- `unmatched_human`: Human issues not captured by LLM, with explanation
- `unmatched_llm`: LLM issues that don't match human concerns, with explanation
- `coverage_pct`: % of human issues with any LLM match (match_quality >= 30%)
- `precision_pct`: % of LLM issues that match something substantive

**Requirements:**
- OpenAI API key in `key/openai_key.txt` with sufficient credits
- Default model: `gpt-5.2-pro` (configurable via `--model` flag)

## Common Development Tasks

### To evaluate new papers

**Option A: Quick evaluation (no tracking):**
1. Add PDF files to `papers/` directory
2. Run the Python evaluation code in `methods.qmd` (look for chunks labeled `llm-submit` and `llm-status-collect`)
3. Results will be saved to `results/*.csv`
4. Re-render `results.qmd` to see updated comparisons

**Option B: Tracked evaluation run (recommended for production):**
1. Add PDF files to `papers/` directory
2. Start a tracked run:
   ```bash
   python track_llm_run.py start \
     --model gpt-5-pro \
     --prompt-version my_version \
     --description "Description of this run" \
     --prompt-source "methods.qmd:SYSTEM_PROMPT_COMBINED"
   ```
3. Note the generated `run_id` (e.g., `20251104_gpt-5-pro_my_version`)
4. Modify `OUT` path in `methods.qmd` Python chunks to use the run directory:
   ```python
   OUT = pathlib.Path("results") / "20251104_gpt-5-pro_my_version"
   ```
5. Run the evaluation chunks in `methods.qmd`
6. Complete the run:
   ```bash
   python track_llm_run.py complete 20251104_gpt-5-pro_my_version \
     --papers "$(ls papers/*.pdf | xargs -n1 basename | sed 's/.pdf//' | paste -sd ',' -)"
   ```
7. If results are production-ready, copy to `data/` directory and update `results.qmd` references

### To modify evaluation criteria

1. Edit `SYSTEM_PROMPT_COMBINED` in `methods.qmd` to change instructions
2. Edit `COMBINED_SCHEMA` to add/remove metrics or change bounds
3. Update `METRICS` list if adding/removing percentile metrics
4. Update the flattening logic in the batch evaluation code if schema structure changes

### To adjust rate limits

Set environment variables before running:

```bash
export UJ_TPM=30000  # tokens per minute
export UJ_RPM=50     # requests per minute
export UJ_MODEL="gpt-5"  # model name
```

Or modify the defaults in `methods.qmd` where `TokenPacer` is instantiated.

### To work with human evaluation data

Human ratings are pre-processed R data files in `data/`:
- `all_ratings.rds`: Human evaluator ratings
- `all_jtiers.rds`: Journal tier predictions from humans

These are loaded in R chunks and joined with LLM evaluation CSVs.

### To run paper response analysis

```bash
conda activate qpy311  # or qpy311_arm on Apple Silicon
python side_projects/paper_change_analysis/scripts/analyze_paper_changes.py
```

This analyzes changes between paper versions and matches them to evaluations. Results are saved to `side_projects/paper_change_analysis/change_analysis_results.json` and rendered in the appendix.

## Important Notes

- **PREFER QUARTO CHUNKS OVER STANDALONE SCRIPTS**: When adding new Python/R analysis code, put it in a Quarto chunk inside the relevant `.qmd` file (usually `methods.qmd`) rather than creating standalone scripts in `tools/` or elsewhere. This ensures:
  1. Code is visible and documented in the rendered website
  2. Results can be executed by running `quarto render`
  3. The workflow stays consistent (Valentin runs chunks, not scripts)
  Only create standalone scripts for truly reusable utilities that don't need to appear in the book.
- **Caching**: Quarto uses aggressive caching (`freeze: auto` in `_quarto.yml`). Delete `_freeze/` if you need fresh execution.
- **Code execution**: Python and R chunks have `eval: true/false` flags. Check these if code isn't running.
- **PDF handling**: The pipeline sends PDFs directly to the API (native multimodal input), preserving figures and tables. No text extraction step.
- **JSON parsing**: The code has fallback logic to extract JSON from markdown code fences if the model wraps output incorrectly.
- **Reproducibility**: File IDs are cached by content hash. Re-running on the same PDF reuses the uploaded file.
- **Python rendering environment**: The `paper_response_analysis.qmd` appendix requires jupyter/nbformat/ipykernel packages. These are in `environment.yml` but if rendering fails with "ModuleNotFoundError: No module named 'nbformat'", run `conda env update -n qpy311_arm -f environment.yml` (or your environment name). Set `QUARTO_PYTHON` to point to the correct environment's python before rendering.
- **Content separation**: Keep discussion.qmd focused on the main LLM evaluation project only. Paper response analysis content belongs exclusively in the appendix (paper_response_analysis.qmd).

## Git Workflow

This is a collaborative research project. Current branch: `main`.

When committing:
- Follow the existing commit message style (see `git log`)
- LLM evaluations can be expensive to regenerate; be careful with changes to `methods.qmd` that would invalidate results
- Large PDFs are tracked in git (see `papers/` directory)

## Deployment

The project uses dual hosting:

### Netlify (main branch)
- **URL:** https://llm-uj-research-eval.netlify.app
- **Trigger:** Pushes to `main` branch
- **Process:** Netlify runs `quarto render` and deploys `_book/` contents
- **Notes:**
  - `embed-resources: true` embeds all assets as base64 (larger but self-contained files)
  - Hypothesis disabled on main (conflicts with embed-resources)
  - Large HTML files (>100MB) cannot be pushed to GitHub; Netlify renders from source

### GitHub Pages (working-paper branch)
- **URL:** https://valentinklotzbuecher.github.io/llm-uj-research-eval/
- **Trigger:** GitHub Actions workflow on push to `working-paper` branch
- **Workflow:** `.github/workflows/gh-pages.yml`
- **Notes:**
  - `hypothesis: true` enabled for collaborative annotation
  - Renders both HTML and PDF
  - Self-contained research paper format (4 chapters)
  - Annotations tagged `migrated` and `todo` track unresolved feedback from earlier review

## Automated Data Sync

**GitHub Actions workflow:** `.github/workflows/sync-unjournal-evaluations.yml`

**Purpose:** Automatically sync Unjournal evaluation markdown files from the [unjournaldata](https://github.com/unjournal/unjournaldata) repository.

**Schedule:** Weekly (Mondays at 6 AM UTC) or manual trigger

**What it does:**
1. Clones the unjournaldata repository
2. Runs the PubPub harvester to fetch latest evaluation exports
3. Syncs markdown files to `data/unjournal_evaluations/`
4. Commits and pushes changes if any new evaluations are found

This keeps the evaluation data fresh for the paper response analysis and other uses.

## Key Dependencies

**Python:** openai, pdfplumber, pandas, numpy, tiktoken, jupyter-cache
**R:** tidyverse ecosystem, renv for package management
**Build:** Quarto (requires recent version with multi-engine support)

## Architecture Insights

- **Two-language architecture**: Python handles API calls and structured data extraction; R handles statistical analysis and visualization. This is bridged via CSV files.
- **Structured outputs**: The JSON Schema approach ensures every paper gets rated on identical metrics with enforced types and bounds, making comparisons clean.
- **Rate limiting design**: The `TokenPacer` class proactively sleeps before calls based on token history, avoiding 429 errors rather than just reacting to them.
- **Credible intervals**: Both LLM and human evaluators provide 90% credible intervals (lower_bound, midpoint, upper_bound) to quantify uncertainty.
- **Ground truth**: Journal tier predictions have verifiable outcomes (where the paper actually publishes), enabling model calibration analysis.
