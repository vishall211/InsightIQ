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

```

## Implemented repository layout

```text
src/insightiq/
  app.py                 # Streamlit entry point and session workflow
  dates.py               # shared UTC conversion for date objects and text
  ingestion/             # upload validation and CSV/Excel readers
  profiling/             # deterministic column profiles
  quality/               # quality checks and score
  cleaning/              # recommendations and approved operations
  analysis/              # statistics and chart-ready results
  questions/             # bounded question parsing and execution
  insights/              # deterministic finding rules
  reporting/             # structured reports and Markdown/JSON exports
  ui/                    # shared chart styling
tests/                   # unit and Streamlit workflow tests
dataset/                 # sample CSV and generator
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
- DuckDB: defer unless a measured use case requires SQL querying or performance beyond Pandas; avoid duplicating calculation paths initially.
- Pandera: defer until declared schemas or reusable schema validation are a real requirement; inferred profiling is not the same as schema validation.
- SQLite: omit from first release because data and operation history must not persist. Revisit only for non-sensitive durable metadata with a separate privacy decision.
- scikit-learn: defer until a specific, validated ML feature is selected; statistical outlier flags and deterministic insights do not require it.

## Data ownership and isolation

Each Streamlit session owns a session-state object containing source bytes, parsed original, working copy, findings, operation history, and transient results. Modules receive explicit data objects and return results rather than storing global mutable data. No database or local upload directory is used. Reset clears session state. Avoid caching dataset content across sessions; any cache added later must be keyed and scoped with explicit privacy review.

The Ask Your Data path recognizes documented deterministic patterns and creates a typed plan containing column positions, a closed operation/aggregation, and a bounded result count. Unsupported or ambiguous questions are rejected with a helpful message. Query text is never evaluated as code or SQL; answers and selected source version are held in the active session.

The Milestone 9 insight engine is a pure function over one selected dataset version. It emits a typed finding contract with a stable rule and finding ID, source version and revision, positional column references, aggregated evidence, method, threshold, and limitations. Findings are cached only in Streamlit session state by upload generation, source version, working revision, and rule version. The engine does not mutate the source dataframe or call an AI model. Its five rule families reuse the existing Pearson, UTC monthly trend, Tukey, profile, and high-cardinality definitions where applicable.

The reporting engine builds a report for the selected data version as the dashboard renders. Markdown and JSON download bytes are prepared in memory. Reports include the quality score, component weights, findings, analysis and insights. A saved answer is included only for the matching version and revision. Cleaning history applies only to the working copy. Reports omit full source rows but can include filenames, questions, category labels and cleaning values. PDF remains deferred.

The UI converts mixed object columns to text on a separate display copy before rendering data grids. This avoids Streamlit conversion diagnostics that can print cell contents. The original and working frames retain their analytical types.

The hosting platform may maintain infrastructure logs or temporary process memory outside application control. Verify platform behavior and disclose this accurately; do not describe this model as guaranteed secure deletion.

## Security boundaries

- Treat uploads as hostile input. Check size before parser invocation, restrict formats, use maintained parsers, avoid macro/formula execution, and catch parser exceptions.
- Do not expose general-purpose evaluators. Query plans contain only operation enums, validated column names, and typed parameters.
- Do not send session data to external services.
- Redact secrets and avoid logging filenames/content where unnecessary.
- Pin dependencies and review parser advisories before release.

## Performance and scale

The 10 MiB file cap is the initial resource boundary, not a guarantee for every pathological workbook. Measure load, profile, and analysis latency/memory with representative CSV and Excel files near the limit. Use vectorized Pandas operations; avoid repeated full-frame copies; show progress for expensive steps. Fail with a useful message on resource exhaustion. Do not claim larger-scale support without measurements.

## Deployment posture

InsightIQ is deployed as a public demo on Streamlit Community Cloud, with session-local state, no durable dataset store, and no external inference integration. A synthetic live check confirmed a separate app session opened without another session's dataset. Host-side memory, logs, backups, deletion timing, resource guarantees, and general network egress remain outside the checks completed so far; see the [deployment guide](deployment.md).
