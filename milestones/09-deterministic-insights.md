# Milestone 09 — Deterministic insights

**Status:** Implemented, verified, approved, and published to `origin/main`.

## Objective

Show a short list of useful, evidence-backed findings for the selected dataset version. The calculations and wording must stay deterministic and traceable to existing analysis and quality methods.

## Proposed scope

### Finding families and rules

The first release will surface up to two findings per family, for a maximum of ten findings per selected dataset version.

1. **Missingness:** For every column with missing values, calculate missing count divided by total dataset rows. Show the two columns with the highest missing percentages. Include count, percentage, denominator, and column position. A zero-row dataset produces no percentage finding.
2. **Numeric outlier candidates:** Reuse the quality engine's Tukey 1.5×IQR rule. Require at least four finite numeric observations. Include candidate count, share of all rows, the rule, and the existing warning that candidates need context and must not be removed automatically. Show at most two columns by candidate share.
3. **Numeric associations:** Reuse Pearson results from the analysis engine. Require at least 30 paired finite observations and absolute correlation of at least 0.70. Show at most two pairs by absolute correlation. State the coefficient, paired row count, method, and that association does not establish cause.
4. **Category concentration:** Require at least 20 non-missing values and a leading category share of at least 80 percent of non-missing values. Exclude high-cardinality identifier-like columns using the existing quality rule. Show the leading category, its count and non-missing denominator, and the observed share. Treat concentration as descriptive, not a data defect.
5. **Monthly record volume:** Reuse the existing UTC monthly trend calculation in row-count mode. Require at least three observed months and a peak month at least 1.5 times the median count among observed months. Show the peak month, count, observed-month count, and comparison value. Do not infer seasonality, causes, or future behavior.

Rules are applied in the order above. Ties are broken by column position, then stable finding ID. The list is capped at two findings per family so the Overview remains scannable. No single combined "insight score" will rank findings across different methods.

### Evidence contract

Each finding will use a typed record with a stable ID, kind, title, deterministic plain-language summary, source version, column positions and display names, evidence values, denominator or paired count where applicable, method and threshold, and limitations. Keep source row values out of findings. Preserve positions so repeated column names remain distinguishable.

Insight generation must be a pure function. It will not mutate the original or working dataset. The UI will default to the current working copy and let the user switch to the uploaded original. A source change or accepted cleaning revision must refresh the findings for that version.

### AI boundary

Milestone 09 will not use a language model to write, rewrite, or augment insight claims. The UI wording will come from deterministic templates and structured evidence. This keeps the evidence boundary testable and prevents unsupported text from entering the finding list. Existing Milestone 07 AI question highlights remain subject to their current evidence validation and regression tests. No new AI call or dependency is planned for this milestone.

## Technical plan

- Add `src/insightiq/insights/engine.py` with typed finding records, the five bounded rules, and deterministic ordering.
- Reuse `quality.engine` and `analysis.engine` results where possible. Do not create a second definition of missingness, IQR outliers, Pearson correlation, or UTC monthly aggregation.
- Add the Insights section to Overview with an original/current source selector, short finding cards, visible evidence, and expandable method and limitations details.
- Cache findings only within the active Streamlit session and key them by upload generation, selected source version, and working revision. Do not log or persist findings.
- Keep empty and unsuitable-data states explicit. A dataset with no candidates should say that no findings met the documented rules.

## Prerequisites

- Milestones 05, 07, and 08 are approved and pushed.
- Existing analysis, quality, theme, and session-version behavior is available as the deterministic baseline.

## Acceptance criteria

- [x] Each of the five rule families has a documented threshold, denominator, method, caveat, and maximum result count.
- [x] Every emitted finding contains the evidence contract fields and is deterministic for fixed input, version, and revision.
- [x] All displayed counts, percentages, correlations, and monthly comparisons match hand-calculated fixtures.
- [x] Boundary tests cover each threshold at, above, and below the cutoff.
- [x] Tests cover empty, one-row, all-null, constant, unsuitable, duplicate-name, and non-finite-value cases where relevant.
- [x] Findings do not mutate the input dataframe. The finding contract contains aggregated evidence and no row records.
- [x] Original and current working versions produce findings for the selected version. Working revisions refresh cached findings. Switching versions does not mutate data.
- [x] The Overview shows evidence and limitations and has a clear no-findings state. Manual browser review at 390 × 844 confirmed readable finding cards and expanded evidence in Light and Dark themes.
- [x] No model-generated wording or unsupported claim appears in the insight list. Existing Milestone 07 AI tests pass.
- [x] The sample dataset completes the workflow with findings that match independent calculations.
- [x] Full Pytest, Ruff, formatting, and diff checks pass. No dependency was added.
- [x] The uv lock check passes using the project-local executable.

## Planned tests

- Unit tests for every family, threshold boundary, deterministic tie ordering, evidence fields, duplicate labels, no-candidate cases, and input immutability.
- AppTest coverage for source selection, empty and populated insight lists, source-version correctness, revision refresh, and responsive content availability.
- Full sample-dataset verification against independent Pandas calculations for missingness, Tukey candidate counts, correlations, category concentration, and monthly peak thresholds.
- Existing Ask Your Data and M7 advisory tests remain regression coverage. M9 will not route findings through a model.

## Deliverables

- Deterministic insights engine and typed finding contract.
- Overview UI for selected-version findings, evidence, methods, and limitations.
- Rule and threshold documentation.
- Unit and app tests, plus sample-dataset accuracy evidence.
- Updated architecture and test-strategy documentation if implementation changes those descriptions.
- Completed milestone record with review outcome and verified publication details.

## Review outcome

User approval received. The implementation commit `22b2e27` was pushed to `origin/main`, and Git confirmed the remote branch advanced from `0d37d67` to `22b2e27`.

## Progress and verification

- Added the deterministic insights engine with a typed finding record, stable IDs, the five rule families, evidence, methods, thresholds, limitations, source version, and revision.
- Added a shared high-cardinality predicate in quality.engine so the concentration rule and quality findings use the same threshold.
- Reworked Pearson pair calculation to use vectorized pairwise finite-value matrices in bounded column blocks. Existing manual all-pairs results remain available, while the insight path filters by its threshold and keeps only its top two results.
- Added the Overview source selector and finding cards. Session cache keys include upload generation, source version, working revision, and insight rule version. Findings do not contain source rows. The leading category is included only as aggregate category evidence, as required by the rule.
- Added unit coverage for family thresholds, minimum sample sizes, duplicate labels, non-finite values, empty/all-null/constant data, ordering, result caps, vectorized correlation parity, and input immutability. Added an AppTest for source switching, working revision refresh, and dark theme rendering.
- Full verification on 2026-12-30: project Python Pytest passed (143 tests); Ruff check passed; Ruff format check passed; git diff whitespace check passed.
- Sample dataset verification: dataset/insightiq_sample.csv is 5,520,560 bytes and loads as 33,191 rows by 14 columns. It produced four findings. Independent Pandas calculations matched each missingness share, Tukey candidate count, and category concentration count/share. The sample produced no qualifying numeric association or monthly volume finding. See the sample evidence file.
- Project-local lock verification passed with UV_CACHE_DIR set to /private/tmp/insightiq-uv-cache and .venv/bin/uv lock --check. No dependency changed in this milestone.
- No deployment was part of Milestone 09. AppTest and manual browser checks covered Light and Dark themes. At a 390 × 844 viewport, sample findings and expanded evidence remained legible, including counts and percentages. A Light theme contrast issue on expanded evidence was found and fixed with theme-aware expander styles, then verified in both themes.

### Acceptance review

- [x] Rule families, denominators, methods, caveats, and result caps are documented.
- [x] Findings are deterministic, versioned, and do not mutate input.
- [x] Boundary and edge-case tests pass.
- [x] Original/current source selection and revision refresh pass AppTest.
- [x] Sample evidence matches independent calculations.
- [x] Full Pytest suite, Ruff check, Ruff format check, and diff whitespace check pass.
- [x] Project-local uv lock check passes.
- [x] Manual narrow-width browser review at 390 × 844 passed in Light and Dark themes. Expanded evidence colors follow the selected theme and sample evidence is formatted for readability.
- [x] User review and approval received.
- [x] Implementation commit `22b2e27` pushed to `origin/main`; Git confirmed the branch update.
