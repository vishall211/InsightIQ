# Milestone 10 — Session report and exports

**Status:** Implemented and verified; user approved publication. Commit `c883d97` is local; push is blocked until GitHub authentication is available.
**Prerequisites:** Milestones 5 and 9 are approved and published; cleaning history and dataset version semantics are stable.

## Objective

Provide a downloadable, session-only report for the selected dataset version and its verified results.

## Scope

- Include dataset overview, quality findings and score, applied cleaning history, selected deterministic analysis, deterministic insights, and limitations.
- Build report sections from the same deterministic functions and result objects used by the application.
- Offer a readable Markdown export and structured JSON export. Evaluate PDF only after validating report content and dependency cost.
- Generate report bytes on demand in the active session; do not persist generated artifacts in application storage.
- Exclude raw source rows and source file bytes from report content. Include aggregate values and explicit denominators where relevant.
- Keep the report available for the current or uploaded-original version, matching the user's selected source.

## Technical requirements

- Put report data assembly and serialization in `src/insightiq/reporting/`; keep Streamlit download controls in `app.py`.
- Use typed/structured report data and deterministic ordering/formatting.
- Do not add runtime dependencies for Markdown or JSON generation.
- Ensure reset clears report-related application state; avoid retaining report buffers or source data beyond the Streamlit session.
- Escape Markdown-sensitive user-provided labels and values where required to prevent malformed or misleading sections.

## Acceptance criteria

- [x] Report overview, quality, cleaning history, selected profile/missingness analysis, insights, and limitations are present when applicable.
- [x] Report calculations are assembled from the same profile, missingness, quality, and insight engines used in the app for the selected source version and revision.
- [x] Empty or unsuitable sections render clearly without raising exceptions.
- [x] Markdown and JSON serialization produce valid UTF-8 output and contain aggregate results, not source row records or uploaded bytes.
- [x] Original and current working source versions are distinguished; working revision and applicable cleaning history are represented accurately.
- [x] Clearing the dataset removes the report source control and download buttons; no report buffer is retained in session state.
- [x] Unit and AppTest coverage validates content, source version, empty sections, export controls, and reset behavior.
- [x] Full tests, Ruff, formatting, lock validation, and diff checks pass.
- [x] PDF is deferred: validated Markdown/JSON content needs no additional runtime dependency, and no concrete PDF distribution requirement was identified.

## Planned verification

- Unit tests for report structure, escaping, deterministic serialization, source/revision labels, absent sections, and raw-row exclusion.
- AppTest for report source selection, download availability/content, and reset behavior.
- Compare generated report statistics, quality findings, insights, and selected analysis with engine/UI outputs on hand-checkable fixtures.
- Run all existing regression checks after integration.

## Deliverables

- Reporting module and Markdown/JSON exports.
- Overview report controls.
- Unit and workflow tests.
- A representative sanitized sample report or evidence file.
- Updated README, architecture, test strategy, milestone index, and this milestone record.

## Progress and review outcome

- 2027-01-01: Recorded scope and measurable acceptance criteria before implementation. Milestone 9's detailed record confirms user approval and publication; the top-level README and milestone index were stale and are corrected in this planning change.
- Added `src/insightiq/reporting/engine.py` with a structured report builder, strict JSON and Markdown serializers, scalar escaping, source/revision metadata, aggregate profile and missingness results, quality findings, cleaning history, deterministic insights, and a matching saved Ask Your Data answer when present.
- Added Overview controls for current/original report versions and on-demand Markdown and JSON downloads. Report buffers are created only for the download controls and are not stored in application session state. Clearing a dataset removes the controls.
- Added unit tests for aggregate-only output, version/revision metadata, cleaning history rules, zero-row and no-column sections, Markdown escaping, and strict JSON. Added AppTest coverage for source switching, download control availability, and reset.
- Generated [sample report evidence](../docs/evidence/m10-sample-report.md) from the included synthetic sample CSV. It represents 33,191 rows × 14 columns in 5,776 bytes and contains four deterministic findings; the artifact contains aggregate summaries, not source rows.
- Verification on 2027-01-01: full Pytest passed (148 tests); Ruff check passed; Ruff format check passed; project-local `uv lock --check` passed; `git diff --check` passed. The existing local Streamlit server remained live during development.
- Reverification after the user-reported Ask Your Data wording issue: the combined suite passed (154 tests); the local Streamlit health endpoint returned `ok`. The parser correction and its detailed evidence are recorded in [Milestone 6](06-bounded-ask-your-data.md).
- Publication review verification: 154 tests passed; Ruff check, Ruff format check, `uv lock --check`, and `git diff --check` passed. The local Streamlit app started on port 8503 and returned `ok` from `/_stcore/health`.
- No runtime dependency was added. PDF remains deferred because Markdown and JSON satisfy the reviewed report content with no additional dependency cost.
- Review outcome: user approved publication by requesting that all latest changes be pushed after the Ask fix and report documentation were reviewed. Commit `c883d97` is present locally. `git push origin main` failed because Git could not read a GitHub username (`Device not configured`); `git ls-remote origin refs/heads/main` still returned `dbb0f1c0e8f2394ad31e09409720abeab584b667`. No push is claimed. Milestone 11 remains gated on its own scope and review.
