# Milestone 03 — Dataset Profiling and Quality Investigation

**Status:** Approved, committed, and pushed; follow-up audit fixes verified.
**Stage mapping:** Build, Test, Review, and Document.  
**Prerequisite:** Milestone 2 approved and pushed (`d671f1a`).

## Objective

Give users a reproducible profile of the selected dataset and a transparent, rule-based quality report with a clearly qualified score.

## Scope

- Profile numeric, categorical, and date-like columns with counts, missingness, distribution summaries, and distinct counts.
- Detect missing values, duplicate rows and source headers, constants, high cardinality, likely type/date parse failures, category variants, and IQR outlier candidates.
- Give each finding affected rows, denominator, percentage, severity, explanation, method, recommendation, and limitations.
- Show the data-quality score and component coverage with its rules visible in the UI.
- Keep calculations deterministic and dataset data session-only.

## Initial rule definitions

- Finding severity by affected share: informational when a check is descriptive only; low for `<10%`, medium for `10%` to `<50%`, high for `>=50%`. Duplicate-row findings use duplicate rows as numerator over total rows.
- Missingness: per-column null count / total rows. Zero-row inputs have no percentage.
- Duplicates: exact full-row matches after the first occurrence; report duplicate rows / total rows.
- Constant columns: at most one distinct non-null value among non-empty columns.
- High cardinality: at least 50 distinct non-null values and distinct/non-null ratio `>=0.90`; candidate only, since identifiers may be valid.
- Type parsing: for object/string columns, test numeric and datetime conversion without replacing data; report candidate parsing issue when a conversion succeeds for `>=50%` and `<95%` of non-null cells. Do not automatically infer that the attempted type is intended.
- Category variants: suggest values that collapse to the same Unicode NFKC + trim + casefold representation while retaining different original spellings. No automatic correction.
- Outlier candidates: Tukey 1.5×IQR fences for numeric columns with at least four finite observations; do not label as errors. Report per-column candidates.
- Quality score: weighted mean on 0–100 of completeness (35%), row uniqueness (20%), type parse integrity (20%), category consistency (10%), and outlier share (15%). Completeness is the unweighted mean of per-column non-missing shares; row uniqueness is one minus duplicate-row share; type integrity is the mean parse-valid share for numeric columns and text columns where at least half the values parse as numeric or dates (text uses the higher numeric/date parse rate); category consistency is one minus normalized variant excess divided by non-null cell count; outlier share is one minus the mean Tukey-candidate row share across eligible numeric columns. Components are displayed. Components with no applicable observations are marked not applicable and remaining weights are renormalized. Score is a diagnostic heuristic, not a universal or cross-dataset ranking.

## Acceptance criteria

- [x] Profiles cover numeric, categorical, and date-like columns and handle all-null, empty, and one-row frames.
- [x] Every specified quality check is deterministic and returns the required evidence fields.
- [x] Duplicate source headers are detected even when Pandas disambiguates their names while parsing.
- [x] Quality score components, weights, applicability, and limitations are documented and visible.
- [x] UI displays profile and issue findings without changing dataset contents.
- [x] Tests cover normal and edge-case fixtures with hand-checkable outputs.
- [x] Ruff, tests, and app-level workflow checks pass.
- [x] A roughly 5 MiB sample dataset exercises the implemented upload/profile/quality workflow and is checked by an automated fixture test.

## Review outcome

Approved by user in this review request. Commit `6a27589` was pushed to `origin/main`.

## Implementation and verification record

The deterministic profile/quality modules and app display are implemented. Tests cover numeric/categorical/date profiles, missingness, duplicate rows and CSV/XLSX source headers, constants, high-cardinality candidates, mixed types, category variants, outlier candidates, score weights, and empty/single-row inputs.

## Verification and limitations

- The sample CSV is 5,520,560 bytes (5.3 MiB), 33,191 rows × 14 parsed columns, with 191 exact duplicate rows and repeated source `region` headers. The ingestion/quality pipeline detects the injected missingness, type issues, category variants, constant/high-cardinality fields, and outlier candidates.
- Streamlit AppTest uploaded the sample and rendered profile and quality results in 4.54 seconds with the test timeout set to 30 seconds. The default 3-second AppTest timeout was too short; this is a development-machine observation, not a production latency guarantee.
- `pytest -q`: 15 tests passed, including the Streamlit upload/profile/quality/reset workflow and the large sample fixture.
- `ruff check src tests dataset/generate_sample.py`: passed. `ruff format --check src tests dataset/generate_sample.py`: passed.
- `python3.12 -m compileall -q src tests` and `git diff --check`: passed.
- Profiling and quality checks are deterministic and do not modify the dataset.
- Category variants and outliers are suggestions only; they do not establish data defects or justify automatic changes.
- Review corrections: ordinary categorical text no longer reduces type-integrity score; variant affected-row counts now count rows using the flagged spellings rather than distinct spellings; non-finite numeric values are reported explicitly.
- Final review adjustment: constant columns are informational candidates rather than automatically high-severity row issues.
- Dependency reproducibility improvement: added `uv.lock`; `uv lock --check` and locked sync pass.
- Browser check: locally loaded the 5.5 MiB sample through Streamlit, confirmed 33,191 rows and visible quality score, then cleared the session dataset.
- The sample dataset exercises the currently implemented upload, profiling, and quality functionality. Cleaning, EDA, natural-language queries, and reports remain future milestones and cannot be validated by the current app yet.
