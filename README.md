# InsightIQ

Most analysis starts with a file and a few unanswered questions: What is missing? Which values look unusual? What patterns are worth a closer look? InsightIQ guides that work from the first upload to a clear, reviewable report with deterministic analysis.

Bring in a CSV or Excel workbook and start by learning what is inside it. Check the columns and quality findings, explore charts and supported questions, then review the insights the data can support. If something needs cleaning, preview the change and approve it only when the result looks right; the uploaded original stays untouched. When the analysis is ready, export an aggregate Markdown or JSON report. Your work stays in the active app session, and the analysis runs without external inference services.

At last, we have brought those pieces together in one project: InsightIQ, a workflow that takes a dataset from its first inspection to an evidence-backed report.

## Quick start

### Requirements

- Python 3.10 or newer
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/) for the locked environment

From the project folder, install the dependencies and start InsightIQ:

```bash
uv sync --locked --extra dev
uv run --locked --extra dev streamlit run src/insightiq/app.py
```

Open the local address printed by Streamlit, usually `http://localhost:8501`. `uv` creates a virtual environment in `.venv/` and installs the versions recorded in `uv.lock`.

You can also run `./run.sh`, then choose **Set up or update environment** and **Launch GUI**. The launcher includes shortcuts for tests, lint, and formatting checks. If the script is not executable yet, run `chmod +x run.sh` once.

### Common commands

After setup, run `bash scripts/check.sh` for lint, formatting and the full test suite.
To run checks individually, use the commands below.

```bash
uv run --locked --extra dev pytest
uv run --locked --extra dev ruff check .
uv run --locked --extra dev ruff format --check .
uv lock --check
```

## What it does

- Upload CSV or `.xlsx` files up to 10 MiB. For Excel workbooks, choose a visible worksheet.
- Review the data preview, inferred column types, profiles, and quality findings.
- Explore summaries, distributions, missing values, correlations, category comparisons, and monthly trends.
- Ask questions from the supported patterns. InsightIQ shows the calculation and the rows included or excluded; it explains when a question is not supported.
- Preview cleaning changes before approving them. The uploaded file stays unchanged, and supported operations can be undone.
- Read rule-based insights and download aggregate Markdown or JSON reports.

Two synthetic CSV fixtures are included for manual exploration and verification. See [`dataset/README.md`](dataset/README.md) for their contents and intended use.

Monthly trends use UTC and show only months with observations. A missing date in a row and a month with no recorded activity mean different things. InsightIQ accepts date text and Excel dates. Convert raw serial numbers or Unix timestamps to dates before upload so the app doesn't have to guess their units.

Ask preserves exact totals for integer columns. When a result is too large for a browser chart to display precisely, read the table instead. Decimal columns use floating-point arithmetic. In the correlation view, a blank cell means there are too few paired observations or too little variation to calculate a coefficient.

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

The `dev` extra adds Pytest and Ruff. Hatchling builds the package. `uv` manages the virtual environment and lockfile; it is a setup tool, not a runtime dependency. Ask Your Data uses a bounded parser and deterministic calculations.

## How data is handled

Use synthetic data for the public demo. Files you upload there travel to the Streamlit host. Run InsightIQ locally for private work. Before sharing a report, check the filename, question text, cleaning values and category labels. Even a category that appears only once can be visible in the exported summaries.

InsightIQ keeps the uploaded data, working copy, question results, cleaning history, insights, and report content in the active Streamlit session. It does not write uploads or generated reports to an application database or upload folder. Clearing the dataset removes the app's session data. The 10 MiB limit is checked before parsing. A hosting provider may handle data in memory or logs under its own policies; InsightIQ cannot guarantee host-side deletion.

## Project structure

```text
src/insightiq/
  app.py                 Streamlit UI and session workflow
  dates.py               Calendar date parsing shared across features
  ingestion/             Upload validation and CSV/Excel readers
  profiling/             Column profiles and summary metrics
  quality/               Defined quality checks and score
  cleaning/              Recommendations and approved operations
  analysis/              Deterministic statistics and chart-ready results
  questions/             Bounded question parsing and execution
  insights/              Evidence-backed deterministic findings
  reporting/             Structured report building and Markdown/JSON exports
  ui/                    Shared chart styling
tests/                   Unit and Streamlit workflow tests
scripts/                 Local checks and performance measurements
.github/workflows/       Automated checks for pushes and pull requests
dataset/                 Sample data and its generator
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

Try the [public demo](https://insightsiq.streamlit.app/) with a synthetic sample. The [submission review](docs/evidence/submission-review.md) separates local test results from checks on the public version. The [deployment guide](docs/deployment.md) explains what was checked and what remains unknown about the hosting platform.

## License

See [LICENSE](LICENSE).
