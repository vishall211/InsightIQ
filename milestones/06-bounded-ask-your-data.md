# Milestone 06 — Bounded Ask Your Data

**Status:** Implementation complete; awaiting user review.
**Stage mapping:** Build, Test, Review, and Document.
**Prerequisites:** Milestones 1–5 approved and pushed.

## Objective

Let users ask a documented subset of questions and receive reproducible answers backed by validated analysis operations.

## Supported question patterns

- Group counts: `count rows by region`.
- Grouped numeric summaries: `average revenue by region`, `median price by product`, `sum revenue by channel`, `minimum/maximum/mean/count <numeric> by <category>`.
- Top/bottom categories by count or a numeric summary: `top 5 region by count`, `bottom 3 product by average revenue` (the group and measure names must match dataset column names).
- Monthly trends: `monthly rows by order_date`, `monthly average revenue by order_date`.
- Pairwise correlation: `correlation between price and quantity`.
- Comparison synonym: `compare revenue by region` maps to grouped mean and is documented as such.

Column names resolve by case-insensitive exact match after trimming and removing one pair of surrounding quotes/backticks. Substring/fuzzy matching is not performed. If duplicate labels match, ask the user to disambiguate; missing columns produce a clear error. Query text is length-limited and never interpreted as code or SQL.

## Technical requirements

- Put parsing, typed query-plan schema, validation, and deterministic execution in `src/insightiq/questions/`.
- Plan operations are a closed set: grouped summary, top/bottom categories, monthly trend, and pairwise correlation. All referenced positions and aggregation options are checked against the selected dataset before execution.
- Calculations call existing deterministic analysis functions or similarly small pure functions. No arbitrary Python, SQL, shell, expression evaluation, or model call.
- Answers return structured result rows, a plain-language summary, calculation/method evidence, excluded-row counts where applicable, and limitations. Use result charts only where a clear category comparison or time trend applies.
- Question state and results stay in the active session and are tied to selected original/current working version; no query history is persisted.

## Acceptance criteria

- [x] Documented patterns parse to the expected typed plans and execute to hand-checked results.
- [x] Plans with unknown operations, out-of-range columns, incompatible types, invalid limits, or invalid aggregation are rejected before calculation.
- [x] Ambiguous duplicate column labels, missing column names, malformed text, unsupported questions, and code/SQL-like prompts receive safe, actionable responses.
- [x] Results state the selected data version, grouping/aggregation, denominator or valid row count, and exclusions/limitations.
- [x] Unsupported or ambiguous prompts return no fabricated values and cannot change dataset or cleaning state.
- [x] UI exposes the supported question examples and renders result tables/charts without app exceptions.
- [x] Unit and Streamlit workflow tests cover every operation family and rejection class.
- [x] Ruff, formatting, dependency lock validation, and the full test suite pass.

## Deliverables

- Typed deterministic question parser/planner/validator/executor.
- Ask Your Data UI and supported-question guide.
- Unit and workflow tests with hand-checkable answer fixtures.
- Updated architecture/README and this milestone record with actual verification evidence.

## Progress and evidence

- Scope and supported grammar recorded before implementation. No LLM or external inference is in Milestone 6.
- Implemented the parser, closed plan schema, plan validation, grouped/top-bottom/monthly/correlation execution, and session UI in `src/insightiq/questions/engine.py` and `src/insightiq/app.py`.
- Question results state original/current source, method, rows used/excluded, and limitations. Results are hidden if the selected source changes or a working-copy cleaning revision makes the result stale. Question actions do not mutate data.
- Added focused unit and Streamlit workflow coverage in `tests/test_questions.py`, including exact numerical results, invalid/malicious prompts, duplicate labels, and no-mutation behavior.

### Verification performed

- `.venv/bin/ruff format src/insightiq/questions src/insightiq/app.py tests/test_questions.py` — passed; no formatting changes remained.
- `.venv/bin/ruff check` — passed.
- `.venv/bin/pytest -q` — passed, **77 tests**.
- `UV_CACHE_DIR=/private/tmp/insightiq-uv-cache .venv/bin/uv lock --check` — passed (`Resolved 64 packages in 10ms`). The default cache path was not writable in the sandbox; the temporary cache path allowed the check. No dependencies were added or changed for this milestone.
- Hand-checked grouped counts and means, top results, monthly row/min/max/count results, and perfect positive correlation against a small deterministic fixture. Invalid date and missing numeric measure exclusions matched expected denominators.
- Confirmed mixed-type category labels remain distinct, count results are integers, edited questions hide stale answers, and clearing the dataset removes the submitted prompt.

## Current review notes

- This is bounded deterministic question answering, not general natural language understanding. Users need to use a documented pattern and exact column names. Ambiguous/unsupported prompts return a clear error.
- Monthly metrics use UTC calendar months. Correlation is Pearson and descriptive only. Group results are capped at 20 categories, and top/bottom limits are capped at 20.
- Lockfile validation passed with the project-local `uv` executable and a writable temporary cache path.

Acceptance items are complete. User approved publication conditionally on this verification pass; commit and push remain pending.

## Review outcome

Approved for publication after verification; commit and push are pending. Do not start Milestone 7 until the publication result is recorded and pushed.
