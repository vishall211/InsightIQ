# InsightIQ

Most analysis starts with a file and a few unanswered questions: What is missing? Which values look unusual? What patterns are worth a closer look? We built InsightIQ to guide that work from the first upload to a clear, reviewable report.

Bring in a CSV or Excel workbook and start by learning what is inside it. Check the columns and quality findings, explore charts and supported questions, then review the insights the data can support. If something needs cleaning, preview the change and approve it only when the result looks right; the uploaded original stays untouched. When the analysis is ready, export an aggregate Markdown or JSON report. Your work stays in the active app session, and optional local AI remains off unless you choose to enable it.

At last, we have brought those pieces together in one project: InsightIQ, a workflow that takes a dataset from its first inspection to an evidence-backed report.

## Quick start

### Requirements

- Python 3.10 or newer
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/) for the locked environment

From the project folder, install the dependencies and start InsightIQ:

```bash
uv sync --locked --extra dev
uv run streamlit run src/insightiq/app.py
```

Open the local address printed by Streamlit, usually `http://localhost:8501`. `uv` creates a virtual environment in `.venv/` and installs the versions recorded in `uv.lock`.

You can also run `./run.sh`, then choose **Set up or update environment** and **Launch GUI**. The launcher includes shortcuts for tests, lint, and formatting checks. If the script is not executable yet, run `chmod +x run.sh` once.

### Common commands

```bash
uv run pytest
uv run ruff check src tests dataset/generate_sample.py
uv run ruff format --check src tests dataset/generate_sample.py
uv lock --check
```

## What it does

- Upload CSV or `.xlsx` files up to 10 MiB. For Excel workbooks, choose a visible worksheet.
- Review the data preview, inferred column types, profiles, and quality findings.
- Explore summaries, distributions, missing values, correlations, category comparisons, and monthly trends.
- Ask questions from the supported patterns. InsightIQ shows the calculation and the rows included or excluded; it explains when a question is not supported.
- Preview cleaning changes before approving them. The uploaded file stays unchanged, and supported operations can be undone.
- Read rule-based insights and download aggregate Markdown or JSON reports.
- Optionally enable local Ollama assistance. It is off by default and cannot calculate answers or apply cleaning changes.

Two synthetic CSV fixtures are included for manual exploration and verification. See [`dataset/README.md`](dataset/README.md) for their contents and intended use.

## Dependencies

Runtime dependencies are declared in `pyproject.toml` and locked in `uv.lock`:

| Package | Purpose |
| --- | --- |
| Python | Application runtime (3.10+) |
| Streamlit | Web UI and per-session application state |
| Pandas | CSV/Excel dataframes and tabular calculations |
| NumPy | Numerical helpers and typed statistic handling |
| openpyxl | Reading `.xlsx` workbooks |
| Plotly | Interactive charts |

The `dev` extra adds Pytest and Ruff. Hatchling builds the package. `uv` manages the virtual environment and lockfile; it is a setup tool, not a runtime dependency. Optional AI needs a separate Ollama installation and a compatible model. The rest of the app works without it.

## Optional local AI

AI is off unless you set `INSIGHTIQ_AI_MODEL` and turn it on in the app. To try the Qwen example, install Ollama, then run:

```bash
ollama pull qwen3:4b-instruct-2507-q4_K_M
export INSIGHTIQ_AI_MODEL=qwen3:4b-instruct-2507-q4_K_M
uv run streamlit run src/insightiq/app.py
```

Keep Ollama running in a separate terminal. In Windows PowerShell, set the variable with `$env:INSIGHTIQ_AI_MODEL="qwen3:4b-instruct-2507-q4_K_M"`. When enabled, the local adapter may send Ollama the question, column names and types, answer aggregates, and limited cleaning-recommendation details. It does not send file bytes or raw rows. Python still performs all calculations and applies cleaning only after approval. See [Milestone 7](milestones/07-ai-adapter-and-model-evaluation.md) for the evaluation and data boundary.

## How data is handled

InsightIQ keeps the uploaded data, working copy, question results, cleaning history, insights, and report content in the active Streamlit session. It does not write uploads or generated reports to an application database or upload folder. Clearing the dataset removes the app's session data. The 10 MiB limit is checked before parsing. A hosting provider may handle data in memory or logs under its own policies; InsightIQ cannot guarantee host-side deletion.

## Project structure

```text
src/insightiq/
  app.py                 Streamlit UI and session workflow
  ingestion/             Upload validation and CSV/Excel readers
  profiling/             Column profiles and summary metrics
  quality/               Defined quality checks and score
  cleaning/              Recommendations and approved operations
  analysis/              Deterministic statistics and chart-ready results
  questions/             Bounded question parsing and execution
  insights/              Evidence-backed deterministic findings
  reporting/             Structured report building and Markdown/JSON exports
  ai/                    Optional local model adapter and evaluation helpers
  ui/                    Shared chart styling
tests/                   Unit and Streamlit workflow tests
dataset/                 Sample data and its generator
benchmarks/              Fixed AI question evaluation cases
scripts/                 Local model evaluation commands
docs/                    Requirements, architecture, risks, test strategy, evidence
milestones/              Scope, review status, and evidence for each milestone
run.sh                   Interactive local setup and developer task launcher
pyproject.toml           Python metadata and dependency declarations
uv.lock                  Reproducible resolved dependency versions
```

## Documentation

- [Requirements](docs/requirements.md) — product contract and release boundaries
- [Architecture](docs/architecture.md) — module responsibilities and data flow
- [Test strategy](docs/test-strategy.md) — fixtures and verification layers
- [Risks](docs/risks.md) — known risks and mitigations
- [Deployment guide](docs/deployment.md) — selected host, setup steps, data handling, and remaining release checks
- [Milestone index](milestones/README.md) — progress and review outcomes
- [Updated roadmap](milestones/roadmap-v2.md) — planned work and approval gates

## Current project status

Milestones 1–11 are implemented, approved, and published. Milestone 12 adds the setup and deployment guide, a synthetic validation dataset, and checks across Python 3.10, 3.11, and 3.12. InsightIQ is now running on [Streamlit Community Cloud](https://insightsiq.streamlit.app/). The hosted upload, analysis, cleaning, report, and reset flow has been checked with synthetic data. The [deployment guide](docs/deployment.md) explains what was checked and what remains unknown about the hosting platform.

## License

See [LICENSE](LICENSE).
