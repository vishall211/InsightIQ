# InsightIQ architecture baseline

Status: Milestone 1 proposal. Prefer a modular monolith for the first release. This keeps deployment simple while preserving boundaries for future extraction.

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

## Proposed repository layout

```text
src/insightiq/
  app.py                 # Streamlit entry point
  config.py              # validated settings, no secrets in defaults
  domain/                 # dataset/version/finding/operation types
  ingestion/              # upload validation and CSV/Excel readers
  profiling/              # deterministic column profiles
  quality/                # checks, score components, finding model
  cleaning/               # recommendations and approved operations
  analysis/               # statistics and chart-ready results
  questions/              # intent parsing, allow-listed plans, result validation
  insights/               # bounded deterministic discovery rules
  reporting/              # PDF and tabular exports
  ai/                     # optional provider adapter, disabled by default
  ui/                     # Streamlit views and shared components
tests/
  unit/
  integration/
  fixtures/
docs/
  evidence/{understand,plan,build,test,review,document,ship,automate}/
```

## Technology choices

- Python + Streamlit: suitable for a focused single-user analysis workflow and fast iteration.
- Pandas + NumPy: primary in-memory tabular operations for the 10 MiB initial contract.
- Plotly: interactive charts with chart data computed by deterministic analysis functions.
- Pytest + Ruff: automated tests, linting, and formatting.
- `uv`: environment and lockfile management.
- DuckDB: defer unless a measured use case requires SQL querying or performance beyond Pandas; avoid duplicating calculation paths initially.
- Pandera: defer until declared schemas or reusable schema validation are a real requirement; inferred profiling is not the same as schema validation.
- SQLite: omit from first release because data and operation history must not persist. Revisit only for non-sensitive durable metadata with a separate privacy decision.
- scikit-learn: defer until a specific, validated ML feature is selected; statistical outlier flags and deterministic insights do not require it.
- AI provider SDK: optional, isolated adapter only; core app must function without it.

## Data ownership and isolation

Each Streamlit session owns a session-state object containing source bytes, parsed original, working copy, findings, operation history, and transient results. Modules receive explicit data objects and return results rather than storing global mutable data. No database or local upload directory is used. Reset clears session state. Avoid caching dataset content across sessions; any cache added later must be keyed and scoped with explicit privacy review.

The Ask Your Data path in Milestone 6 recognizes documented deterministic patterns and creates a typed plan containing column positions, a closed operation/aggregation, and a bounded result count. The optional Milestone 7 Ollama classifier runs only after that parser declines a question and only when a model is configured and the user enables the session checkbox. It is restricted to loopback and may receive the question and column names/types, computed answer aggregates, or minimized deterministic recommendation metadata. It never receives raw rows or file bytes. Proposed plans pass deterministic validation and question-grounding checks before execution. Model-selected answer highlights must identify an existing result row and any highest/lowest claim is checked against the result values. Cleaning guidance may only reorder existing deterministic suggestions and review notes. Disabled, offline, rejected, and malformed cases preserve deterministic behavior. Query text is never evaluated as code or SQL; answers and selected source version are held in the active session.

The Milestone 9 insight engine is a pure function over one selected dataset version. It emits a typed finding contract with a stable rule and finding ID, source version and revision, positional column references, aggregated evidence, method, threshold, and limitations. Findings are cached only in Streamlit session state by upload generation, source version, working revision, and rule version. The engine does not mutate the source dataframe or call an AI model. Its five rule families reuse the existing Pearson, UTC monthly trend, Tukey, profile, and high-cardinality definitions where applicable.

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

Deploy a stateless public demo with session-local state, no durable dataset store, and external AI disabled by default. Before choosing the host, verify session isolation, restart behavior, resource limits, outbound network behavior, secrets configuration, and privacy terms. Deployment target remains a release decision; Streamlit Community Cloud is the current candidate, not yet validated.
