# InsightIQ architecture baseline

Status: Current architecture reference. InsightIQ uses a modular monolith so the first release stays straightforward to run while preserving boundaries for future extraction.

## Components and data flow

```text
Streamlit UI
  -> session workflow/controller
    -> ingestion and format validation
    -> dataset model (original + working version)
    -> profiling and quality rules
    -> cleaning planner/executor + session operation history
    -> analysis functions
    -> bounded question parser -> typed allow-listed plan -> deterministic analysis functions
    -> deterministic insight rules
    -> report/export builders

Optional AI adapter: question interpretation/explanation only, behind consent and configuration.
```

## Implemented repository layout

```text
src/insightiq/
  app.py                 # Streamlit entry point and session workflow
  ingestion/             # upload validation and CSV/Excel readers
  profiling/             # deterministic column profiles
  quality/               # quality checks and score
  cleaning/              # recommendations and approved operations
  analysis/              # statistics and chart-ready results
  questions/             # bounded question parsing and execution
  insights/              # deterministic finding rules
  reporting/             # structured reports and Markdown/JSON exports
  ai/                    # optional local adapter and evaluation helpers
  ui/                    # shared chart styling
tests/                   # unit and Streamlit workflow tests
dataset/                 # sample CSV and generator
benchmarks/              # fixed AI question cases
scripts/                 # local model evaluation commands
docs/                    # requirements, architecture, risks, test strategy, evidence
milestones/              # milestone scope, review status, and evidence
```

## Dependencies and technology choices

- Python 3.10+: application runtime.
- Streamlit: UI and per-session application state.
- Pandas + NumPy: in-memory tabular operations for the 10 MiB upload contract.
- openpyxl: `.xlsx` parsing.
- Plotly: interactive charts whose data comes from deterministic analysis functions.
- Pytest + Ruff: development-only automated tests, linting, and formatting.
- Hatchling: Python package build backend.
- `uv`: development environment and lockfile management; `uv.lock` pins the resolved environment.
- Ollama: optional separately installed local model runtime, not required by the application dependencies.
- DuckDB: defer unless a measured use case requires SQL querying or performance beyond Pandas; avoid duplicating calculation paths initially.
- Pandera: defer until declared schemas or reusable schema validation are a real requirement; inferred profiling is not the same as schema validation.
- SQLite: omit from first release because data and operation history must not persist. Revisit only for non-sensitive durable metadata with a separate privacy decision.
- scikit-learn: defer until a specific, validated ML feature is selected; statistical outlier flags and deterministic insights do not require it.
- AI provider SDK: optional, isolated adapter only; core app must function without it.

## Data ownership and isolation

Each Streamlit session owns a session-state object containing source bytes, parsed original, working copy, findings, operation history, and transient results. Modules receive explicit data objects and return results rather than storing global mutable data. No database or local upload directory is used. Reset clears session state. Avoid caching dataset content across sessions; any cache added later must be keyed and scoped with explicit privacy review.

The Ask Your Data path in Milestone 6 recognizes documented deterministic patterns and creates a typed plan containing column positions, a closed operation/aggregation, and a bounded result count. The optional Milestone 7 Ollama classifier runs only after that parser declines a question and only when a model is configured and the user enables the session checkbox. It is restricted to loopback and may receive the question and column names/types, computed answer aggregates, or minimized deterministic recommendation metadata. It never receives raw rows or file bytes. Proposed plans pass deterministic validation and question-grounding checks before execution. Model-selected answer highlights must identify an existing result row and any highest/lowest claim is checked against the result values. Cleaning guidance may only reorder existing deterministic suggestions and review notes. Disabled, offline, rejected, and malformed cases preserve deterministic behavior. Query text is never evaluated as code or SQL; answers and selected source version are held in the active session.

The Milestone 9 insight engine is a pure function over one selected dataset version. It emits a typed finding contract with a stable rule and finding ID, source version and revision, positional column references, aggregated evidence, method, threshold, and limitations. Findings are cached only in Streamlit session state by upload generation, source version, working revision, and rule version. The engine does not mutate the source dataframe or call an AI model. Its five rule families reuse the existing Pearson, UTC monthly trend, Tukey, profile, and high-cardinality definitions where applicable.

The Milestone 10 reporting engine builds a row-free structured report from one selected version and deterministic profile, missingness, quality, and insight outputs. A matching saved deterministic Ask Your Data result may be included as aggregate output. Markdown and JSON bytes are created on demand for download; InsightIQ does not persist generated report files. Cleaning history is included only for the current working version. PDF remains deferred until there is a demonstrated content or distribution need that justifies another dependency.

The hosting platform may maintain infrastructure logs or temporary process memory outside application control. Verify platform behavior and disclose this accurately; do not describe this model as guaranteed secure deletion.

## Security boundaries

- Treat uploads as hostile input. Check size before parser invocation, restrict formats, use maintained parsers, avoid macro/formula execution, and catch parser exceptions.
- Do not expose general-purpose evaluators. Query plans contain only operation enums, validated column names, and typed parameters.
- Minimize external model context and require explicit per-session consent before transmission.
- Redact secrets and avoid logging filenames/content where unnecessary.
- Pin dependencies and review parser advisories before release.

## Performance and scale

The 10 MiB file cap is the initial resource boundary, not a guarantee for every pathological workbook. Measure load, profile, and analysis latency/memory with representative CSV and Excel files near the limit. Use vectorized Pandas operations; avoid repeated full-frame copies; show progress for expensive steps. Fail with a useful message on resource exhaustion. Do not claim larger-scale support without measurements.

## Deployment posture

InsightIQ is deployed as a public demo on Streamlit Community Cloud, with session-local state, no durable dataset store, and external AI disabled by default. A synthetic live check confirmed a separate app session opened without another session's dataset. Host-side memory, logs, backups, deletion timing, resource guarantees, and general network egress remain outside the checks completed so far; see the [deployment guide](deployment.md).
