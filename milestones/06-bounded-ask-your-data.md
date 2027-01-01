# Milestone 06 — Bounded Ask Your Data

**Status:** Approved and pushed. Original milestone: `3551d3d`; phrasing correction: `38353f9`.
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
- Common deterministic phrasing variants: polite/question lead-ins such as `What is the ...?`, `Show me ...`, `per`, and `for each` are accepted for the same bounded patterns. A simple plural category reference such as `regions` can resolve to the unique `region` column only when there is no exact `regions` column. `total` maps to `sum`. Exact column matching remains preferred; substring matching is not performed.

Column names resolve by case-insensitive exact match after trimming and removing one pair of surrounding quotes/backticks. If there is no exact match, one simple plural-to-singular form is accepted only when it identifies one column; substring/fuzzy matching is not performed. If duplicate labels match, ask the user to disambiguate; missing columns produce a clear error. Query text is length-limited and never interpreted as code or SQL.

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
- 2027-01-01 post-approval correction: reproduced the fallback message for the natural phrasing `What are the top 5 regions by count?` while its concise documented pattern worked. Added deterministic normalization for common question lead-ins, `per`/`for each`, plural category names, and `total` as a sum synonym. Expanded the rejection message with concrete examples and clarified the supported variants in the UI.
- Added regression coverage for these paraphrases and exact plural-column precedence. The test formerly exercising this phrase through the optional AI path now uses a distinct wording to keep optional fallback coverage meaningful. Targeted verification passed: 51 tests across `tests/test_questions.py` and `tests/test_ai_question_resolution.py`; `tests/test_app.py` passed (11 tests). The current benchmark suite measures the deterministic parser at 11/14 supported intents; Milestone 7's stored report remains the historical 10/14 run. Full verification on 2027-01-01: 154 tests passed; Ruff check, Ruff format check, project-local `uv lock --check`, and `git diff --check` passed. The live Streamlit health endpoint returned `ok`.

### Verification performed

- User confirmed the natural-language question fallback now handles the reported question successfully. The correction was pushed to `origin/main`; remote verification confirmed the branch includes the current published history.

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

Acceptance items are complete. User approved publication conditionally on this verification pass.

## Review outcome

Approved by user after the full verification pass. Deliverables were committed as `3551d3d` and pushed to `origin/main`. Milestone 7 remains gated on the next user-approved milestone boundary.
