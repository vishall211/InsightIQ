# Milestone 04 — Controlled Data Cleaning

**Status:** Approved and pushed (`43198dc`).
**Stage mapping:** Build, Test, Review, and Document.  
**Prerequisite:** Milestone 3 approved and pushed (`6a27589`).

## Objective

Provide a small, explainable set of cleaning operations that users preview and approve on a working copy while preserving the uploaded original.

## Scope and operation rules

- Supported actions: exact duplicate removal, missing-value fill, numeric/date parsing, and explicit one-category-to-another mapping.
- Each proposed operation is computed on a new working frame. Show affected rows/cells and before/after null and row counts before approval.
- Require an explicit approve action; reject discards the preview.
- Keep an in-session operation history with parameters and before/after summaries. Undo restores the previous working frame.
- Never remove outlier candidates automatically.
- Export the cleaned frame as CSV while the session is active; original download remains available.
- Keep original and all cleaning state in Streamlit session state only.
- Automatically prepare deterministic recommendations from current quality findings and conservative data rules. Recommendations are rule based and stay within the application session.
- Users may deselect individual suggestions, preview the remaining combined plan, apply the whole plan in one approval, or discard it. Automated and manual controls remain available.
- Category spelling recommendations use Unicode normalization, trim, and case folding to identify variants; the most frequent spelling is proposed as canonical. Exact duplicates created by accepted normalization are detected later in the simulated plan.
- Fill recommendations use numeric median, datetime mode, or low-cardinality text mode only when missingness is at most 50%. Outliers and high-missingness/high-cardinality fields remain review-only.

## Acceptance criteria

- [x] Every operation is deterministic, returns a new frame, and leaves the input frame unchanged.
- [x] Invalid strategies, missing columns, impossible mappings, and all-null mode operations produce clear errors.
- [x] Preview shows an impact summary and does not change the working frame.
- [x] Applying requires approval, updates only the working copy, and records the operation.
- [x] Reject leaves working data unchanged; undo restores previous data and history.
- [x] Original download/dataframe remain unchanged after one or more operations.
- [x] Cleaned CSV download matches the approved working copy.
- [x] Automated suggestions explain each operation and identify review-only findings; no session data is sent to external services.
- [x] A selected multi-operation plan is previewed sequentially and applied as one history entry only after explicit approval.
- [x] Unit and Streamlit workflow tests cover manual and automated preview, rejection/discard, application, undo, and original preservation.
- [x] Ruff, tests, and app checks pass.

## Implementation and verification

- Added `src/insightiq/cleaning/engine.py` with preview-only implementations for duplicate removal, missing-value fill, number/date parsing, explicit category mapping, and CSV serialization.
- Added session-local original/working frames, approval/rejection controls, operation history, undo, before/after summaries, and cleaned CSV download in the UI.
- Added `src/insightiq/cleaning/recommendations.py` for explainable deterministic suggestions, and `preview_plan` for sequential simulation on an isolated frame.
- Added combined preview, per-suggestion selection, single-action approval, discard, and one-step undo for automated plans. The original manual operation controls remain available.
- Added coverage for recommendations, sequencing, category normalization that creates duplicates, automated discard/apply/undo, and existing manual approve/reject/undo paths.
- `.venv/bin/pytest -q`: 29 tests passed, including unit and Streamlit workflow coverage.
- `.venv/bin/ruff check src tests` and `.venv/bin/ruff format src tests` pass.
- No outliers are removed automatically. Recommendations remain heuristics and require user review; category equivalence cannot be proven from spelling alone.
- Parsing failures are disclosed as values coerced to missing before approval.
- Full sample workflow verification: loaded `dataset/insightiq_sample.csv` (5,520,560 bytes; 33,191 rows × 14 columns), generated a 20-operation recommendation plan, and previewed 4,757 → 1,941 missing cells while removing 191 exact duplicates. The remaining missing values were all in high-cardinality `customer_id`, which was withheld for review. Apply preserved the original frame and source bytes; undo restored the original working copy.
- Manual sample workflow verification: previewed and approved median fill for 562 missing `discount_rate` values. The preview left the working copy unchanged before approval; the uploaded original remained unchanged after application.
- Sample AppTest requires a longer timeout than Streamlit's default 3 seconds. A Streamlit Arrow conversion warning was observed while rendering mixed-type cleaning-history records; this warning was resolved in Milestone 5 by flattening the history display while preserving its stored state.

## Progress notes

- 2026-12-21: Added automated recommendation and combined-preview workflow at user request. First workflow test exposed that category normalization can create exact duplicates; recommendation sequencing now checks for those duplicates after normalization and before missing-value fill.

## Review outcome

Approved by user on 2026-12-21. Commit and verified push details are recorded below. Milestone 5 planning may proceed; implementation remains subject to its own review boundary.

- Commit: `43198dca5b5f6ca305c9f4891f4e0fa9618c20fb` (`43198dc`).
- Remote push: verified on `origin/main`; `git ls-remote` returned the same commit hash.
