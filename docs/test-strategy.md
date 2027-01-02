# InsightIQ test strategy

## Repeat the release checks

Run `uv sync --locked --extra dev`, `uv pip check`, then `bash scripts/check.sh` from the repository root. For a focused run, append a test path or a pytest expression such as `-k cleaning`. The script always checks formatting and lint across the repository first.

[GitHub Actions](../.github/workflows/checks.yml) runs those commands on pushes, pull requests and manual dispatches. The matrix covers the minimum supported Python version (3.10) and the deployment version (3.12). Check both jobs for the exact commit before recording a CI result. Update the pinned actions against the [uv integration guide](https://docs.astral.sh/uv/guides/integration/github/) when maintaining the workflow.

The workflow uses synthetic fixtures. Browser checks and memory measurements are separate. Record their environment and results in the [submission review](evidence/submission-review.md).

## Test layers

- Unit tests: ingestion validation, type inference helpers, profile metrics, quality rules and score components, cleaning operations, analysis functions, query-plan validation, insight rules, report content.
- Integration tests: upload-to-profile; approval/rejection/undo; original-versus-working separation; question-to-calculation; report generation/downloads; session reset.
- Manual release checks: Streamlit interaction, keyboard and narrow-screen usability, representative workbook behavior, and deployed session/privacy behavior.

## Fixture matrix

Use small, hand-verifiable fixtures for numeric, categorical, and date fields; empty files and headers; nulls; duplicate rows and names; constant and high-cardinality fields; mixed types; invalid dates; category spelling variants; outliers; and one-row or zero-row tables. Ingestion tests cover UTF-8 BOM and cp1252 CSVs, quoted commas, malformed rows, valid and corrupt workbooks, multiple and hidden sheets, uncached formulas, and upload-size boundaries.

## Key invariants

1. Calculations are deterministic for fixed input and configuration.
2. Counts and percentages state their denominator and handle zero denominators.
3. Cleaning never mutates original data.
4. A rejected operation has no effect; undo restores the previous working state for supported operations.
5. Query plans cannot invoke arbitrary code or reference missing columns.
6. Unsupported questions return no invented values.
7. Dataset contents are not written to logs, persistent stores, or external services.
8. Session reset removes application-owned dataset state.
9. Report results agree with the corresponding in-app results.
10. Reports contain aggregate results and operation metadata, never source row records or uploaded bytes; clearing the dataset removes report controls.

## Performance checks

Record load, profile, and common analysis duration plus peak memory for representative files near 10 MiB. Set acceptance thresholds after measuring on the target development/deployment environment rather than inventing a universal number. Include at least one wide and one long dataset shape.

The Milestone 11 local reference run used synthetic CSV payloads of 10,484,732 bytes (218,431 × 6) and 10,484,480 bytes (11,700 × 128) on Python 3.12.16 / macOS arm64. See [the milestone record](../milestones/11-end-to-end-verification.md) for stage timings, process RSS caveats, and host limitations. These local measurements are observations, not deployment thresholds.
