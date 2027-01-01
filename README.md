# InsightIQ

InsightIQ is a session-based data exploration app built with Streamlit. Upload a CSV or Excel workbook, inspect its structure and quality, explore deterministic analyses and insights, ask supported questions, apply reviewed cleaning operations, and export a session report.

## Quick start

### Requirements

- Python 3.10 or newer
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/) for the locked environment

From the project folder, install the development environment and start the app:

```bash
uv sync --locked --extra dev
uv run streamlit run src/insightiq/app.py
```

Open the local URL printed by Streamlit (usually `http://localhost:8501`). `uv` creates and manages the project virtual environment in `.venv/`. The committed `uv.lock` keeps dependency versions consistent.

Alternatively, run `./run.sh` and choose **Set up or update environment** followed by **Launch GUI**. The launcher also offers tests, lint, and formatting checks. If needed, make it executable once with `chmod +x run.sh`.

### Common commands

```bash
uv run pytest
uv run ruff check src tests dataset/generate_sample.py
uv run ruff format --check src tests dataset/generate_sample.py
uv lock --check
```

## What it does

- Loads CSV and `.xlsx` files up to 10 MiB. Excel uploads list visible worksheets for selection.
- Previews data, dimensions, inferred types, column profiles, and defined quality checks.
- Provides deterministic statistics, distributions, missingness summaries, correlations, category comparisons, and date trends.
- Answers a documented set of Ask Your Data questions with validated operations and calculation evidence. Unsupported or ambiguous requests return an explanation instead of a guessed answer.
- Offers optional local Ollama assistance for intent interpretation and advisory guidance. AI is off by default; deterministic Python remains responsible for calculations and cleaning.
- Keeps the uploaded original and a separate working copy. Cleaning actions require approval, are recorded in session history, and support undo for defined operations.
- Shows evidence-backed deterministic insights and offers aggregate Markdown and JSON session reports.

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

The `dev` extra adds Pytest for automated tests and Ruff for linting and formatting. Hatchling builds the Python package. `uv` creates the virtual environment and resolves the lockfile; it is a developer tool, not an application runtime dependency. Optional AI requires a separately installed Ollama service and a compatible local model; it is not needed for core features.

## Optional local AI

AI is disabled unless `INSIGHTIQ_AI_MODEL` is set and the session option is enabled in the app. To use the documented Qwen example, install Ollama separately, then:

```bash
ollama pull qwen3:4b-instruct-2507-q4_K_M
export INSIGHTIQ_AI_MODEL=qwen3:4b-instruct-2507-q4_K_M
uv run streamlit run src/insightiq/app.py
```

Start Ollama in its own terminal if it is not already running. On Windows PowerShell, set the environment variable with `$env:INSIGHTIQ_AI_MODEL="qwen3:4b-instruct-2507-q4_K_M"`. The optional local adapter can receive the question, column names and types, computed answer aggregates, and minimized recommendation metadata. It does not receive uploaded file bytes or raw rows, and it cannot calculate answers or apply cleaning. See [Milestone 7](milestones/07-ai-adapter-and-model-evaluation.md) for the exact boundary and evaluation evidence.

## Data and privacy behavior

Uploaded data, working copies, question results, cleaning history, insights, and report content are held in the active Streamlit session. InsightIQ does not write uploaded data or generated reports to an application database or upload directory. Clearing the dataset resets application-owned data state. The upload size limit is checked before parsing. Hosting infrastructure may have its own transient memory, logs, or retention behavior; no host-side deletion guarantee is claimed.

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
- [Milestone index](milestones/README.md) — progress and review outcomes
- [Updated roadmap](milestones/roadmap-v2.md) — planned work and approval gates

## Current project status

Milestones 1–10 are implemented, approved, and published. The latest updates correct natural phrasing and navigation state in Ask Your Data, and add session-only Markdown and JSON reports. See the [milestone records](milestones/README.md) for verification evidence and publication status.

## License

See [LICENSE](LICENSE).
