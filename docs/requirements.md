# InsightIQ first-release requirements

Status: First-release planning baseline, updated with the Milestone 9 insight contract. Later changes should be recorded as decisions rather than silently changing scope.

## Product outcome

InsightIQ helps a user move from a local dataset to a defensible analysis. Deterministic code performs calculations. Explanations and optional language-model assistance never replace or invent calculated results. Users approve meaningful data changes.

## Users and primary workflow

The first release targets an individual analyst, researcher, student, or business user exploring one dataset at a time. The primary workflow is:

1. Upload CSV or Excel workbook (maximum 10 MB).
2. For Excel, select one worksheet for the current analysis.
3. Inspect dataset preview and profile.
4. Review data-quality findings and recommendations.
5. Apply or reject supported cleaning operations on a working copy.
6. Explore statistics and suitable visualizations.
7. Ask supported natural-language questions and inspect evidence.
8. Review automated findings and download a report or dataset.

## Data contract and session lifecycle

- Accepted formats: `.csv`, `.xlsx`, `.xls`. Excel support requires a maintained reader library; `.xls` is included only if its parser can be supported safely and reliably, otherwise it is rejected with a clear message. `.xlsm` is excluded initially.
- Maximum upload size: 10 MiB (10 × 1024 × 1024 bytes), checked before parsing.
- CSV: detect common UTF-8 encodings, report decoding or parsing failures, and do not silently discard malformed rows. Preserve source column names; disambiguate duplicate names internally while reporting the issue.
- Excel: enumerate visible worksheets and analyze one selected sheet at a time. Do not execute formulas or macros. Formula cells are read as cached values where available; missing cached values remain missing. Hidden sheets are not offered by default.
- No fixed row or column cap is asserted before performance measurement. Parsing must be bounded by file size, fail gracefully on resource pressure, and show progress where practical.
- Keep source bytes, parsed original, working copy, profiles, operation history, and generated report data in the active application session. Do not write them to application-managed disk, database, logs, telemetry, or external AI services by default.
- Clear all session-owned dataset state on explicit reset and when the session ends. The UI must explain that session lifetime depends on the hosting platform and must not promise immediate physical erasure from host infrastructure.
- External AI is disabled unless configured and explicitly enabled by the user. Before any data is sent, explain what fields/context are transmitted and request consent. Do not send raw rows by default; use minimized schema/question context.

## Functional requirements

### Upload and understanding

- Reject unsupported, oversized, empty, corrupt, and unparseable uploads with actionable errors.
- Show selected file/sheet, rows, columns, memory estimate where available, dataset preview, inferred types, and candidate numeric, categorical, date, and identifier columns.
- Allow download of the original file while active.

### Profiling and quality

- Numeric profile: non-null count, missing count/share, mean, median, standard deviation, min, max, quartiles, and distinct count.
- Categorical profile: non-null count, missing count/share, distinct count, frequent values and frequencies, and rare-value candidates.
- Date profile: parseable/missing counts, earliest/latest values, and observed time coverage. Time gaps are reported only when a regular interval can be inferred and labeled as an inferred gap check.
- Detect missing values, exact duplicate rows, duplicate source column names, constant columns, high-cardinality columns, likely type/date parsing problems, category near-duplicates (suggestions only), and statistical outlier candidates.
- Every finding includes issue, field/column, affected row count, affected percentage and denominator, severity, explanation, recommended action, rule/method, and limitations.
- Score quality from published deterministic components and weights. Show component scores and coverage; label it a heuristic and avoid comparisons across unrelated datasets.

### Cleaning

- Keep immutable original and separate working copy.
- Initial operations: remove exact duplicate rows; fill missing values with explicitly selected strategies; convert types/parse dates with preview; standardize categories only after user review of proposed mapping.
- Every recommendation states rationale, affected rows, expected impact, and reversibility.
- Require user approval before applying; allow reject and undo for supported operations; record ordered operation parameters and before/after row/column/missingness summaries in session memory.
- Never remove outliers or suspicious records automatically. Export the cleaned working dataset.

### Analysis, questions, and insights

- Provide descriptive statistics, distributions, missingness views, pairwise correlations for suitable numeric data, categorical comparisons, and time trends for usable date fields.
- Charts must correspond to a defined calculation, have clear labels, and be omitted when data is unsuitable.
- Ask Your Data supports only validated operations: aggregation/grouping, top/bottom categories, time aggregation, comparisons, and correlations from recognized question patterns. Unsupported or ambiguous questions trigger clarification or a clear limitation response.
- Analytical plans resolve to allow-listed operations and column references. No arbitrary Python, SQL, shell, or expression execution.
- Each answer shows calculation, filters/grouping, values and relevant caveats. LLM may parse/rephrase only; deterministic code computes and validates results.
- Automated insights use a documented bounded rule set. Each finding includes title, evidence, columns, method, implication phrased cautiously, and limitations. Correlation is not presented as causation.
- Milestone 9 insight thresholds are fixed and visible in findings: missingness reports the two highest nonzero shares over total rows; Tukey outlier candidates require at least four finite numeric observations; Pearson associations require at least 30 paired finite values and |r| ≥ 0.70; category concentration requires at least 20 non-missing values and a leading share ≥ 80% while excluding identifier-like high-cardinality fields; monthly row volume requires at least three observed UTC months and a peak ≥ 1.5 times their median count. Each family returns at most two findings. The Overview can analyze the uploaded original or current working version. Model-generated insight claims are not used.

### Reports and exports

- Download original and cleaned data while the session is active.
- Produce a shareable session report containing overview, quality findings, applied operations, selected analysis, key evidence-backed insights, and limitations. Markdown and JSON are supported exports; PDF is deferred unless a concrete need justifies the added dependency and content validation.
- Reports must reflect the currently selected original/working version and must not claim unsupported conclusions.

## Non-functional and operational requirements

- Python modular architecture; type hints and focused functions; pinned, justified dependencies; Ruff and Pytest.
- Core analytics work without an external AI key or network access.
- No secrets in source control; no sensitive data in logs; dependency and upload parsing risks reviewed.
- Public repository includes README, AGENTS.md, .gitignore, pyproject.toml, .env.example, LICENSE, src/, tests/, and docs/.
- Deployment is a public demo, not a multi-tenant production service. Hosting must be evaluated for session isolation, ephemeral storage, resource limits, privacy disclosures, and secrets handling before release.
- Accessibility and responsive layout: readable labels, keyboard-usable controls, clear empty/loading/error states, and usable narrow layouts.

## Explicitly out of scope for first release

Accounts, team collaboration, durable dataset storage, database connectors, scheduled jobs, multi-dataset comparisons, cross-sheet joins, arbitrary natural-language analytics, unrestricted autonomous cleaning, predictive modeling, and claims of enterprise-scale performance.

## Release acceptance gates

1. CSV and supported Excel workbook can complete upload through report/export within the size limit.
2. Invalid inputs fail safely and explain the issue.
3. Original data remains unchanged after cleaning; approval, rejection, undo, and export behave as specified.
4. Key quality and analytical calculations match hand-verified fixtures, including missing, duplicate, malformed, empty, and unusual-value cases.
5. Supported natural-language answers and insights are backed by displayed deterministic evidence; unsupported prompts do not fabricate results.
6. Session reset removes application-owned references to data; no persistent dataset storage or content logging is present.
7. Documentation, deployment, tests, and the eight-stage evidence pack are complete and truthful.
