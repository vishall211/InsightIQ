# Milestone 11 — End-to-end verification and release review

**Status:** Verification complete, user-approved, and pushed (`aab6184`).
**Prerequisites:** Milestones 5 and 9 approved; Milestone 10 approved and pushed.

## Objective

Verify the full upload-to-report workflow and identify release-blocking correctness, privacy, security, resource, and usability issues before deployment work.

## Scope and acceptance criteria

- [x] Exercise CSV upload, worksheet selection for Excel, preview/profile/quality, Explore, Ask, cleaning preview/approval/undo, report controls, and session reset.
- [x] Verify exact 10 MiB input is accepted by upload validation and 10 MiB + 1 byte is rejected before parsing; unsupported type, empty, malformed CSV, and corrupt workbook errors are covered.
- [x] Verify original data remains unchanged through cleaning and report output contains aggregates/metadata only, with no source rows or uploaded bytes.
- [x] Verify model-off behavior uses deterministic question parsing when a model is configured but disabled; no classifier call is constructed for that session path.
- [x] Measure load, profile/quality/insight/report duration and peak resident memory for representative long and wide CSV payloads near 10 MiB; record observations and limits below.
- [x] Review dependency and secret configuration, upload handling, session state reset, log behavior, and optional AI context boundaries.
- [x] Record manual UI checks, accessibility limitations, and checks that require a deployed environment.
- [x] Run the complete automated test suite, Ruff lint/format checks, lock validation, and diff checks after fixes.
- [x] No unresolved critical issue remains; record non-blocking limits and mitigations.

## Verification plan

1. Re-run the deterministic unit and Streamlit workflow suite.
2. Run explicit upload boundary and representative invalid-input checks.
3. Run one end-to-end synthetic CSV session through questions, approved cleaning, report generation, and reset; check original/working separation and row-free report content.
4. Exercise the optional AI-disabled path with a configured model name but disabled checkbox and confirm the deterministic answer path is selected without network access.
5. Measure near-limit long and wide data locally with runtime and process peak RSS; record machine/runtime context and exact payload sizes.
6. Inspect app UI labels, interaction order, and known accessibility constraints; do not claim cross-browser/deployed verification.

## Deliverables

- This milestone review record with actual results.
- Fixes and regression checks for any release blocker found.
- Performance and resource observations for the two near-limit shapes.
- Updated risk/limitations and a release checklist for Milestone 12.

## Progress and evidence

- Recorded the scope and measurable acceptance criteria before additional verification.
- Added a combined AppTest workflow covering upload, approved duplicate removal, original/working separation, a question answered while optional local AI is configured but disabled, report controls, and reset. Added user-facing malformed CSV coverage and explicit exact-limit upload validation. Removed the unused `OPENAI_API_KEY` example from `.env.example`; this release exposes no hosted AI provider and requires no API key.
- Targeted verification: 20 tests passed across `tests/test_app.py` and `tests/test_ingestion.py`.
- Full verification: 156 tests passed in 10.25 seconds; Ruff check passed; Ruff format check passed for 41 files; `uv lock --check` resolved 64 packages and passed; `git diff --check` passed.
- Live browser verification using the included 5.5 MiB sample: loaded 33,191 rows × 14 columns; Overview, Ask, Clean, quality, insights, and report controls rendered. The natural question `What are the top 5 regions by count?` returned five groups, used 32,420 rows, excluded 771, and retained the Ask tab. Clearing the dataset returned the app to the upload-only state and removed all report/data controls.
- Near-limit synthetic processing measurements on Python 3.12.16, macOS 27.3.1 arm64:

  | Shape | CSV bytes | Rows × columns | DataFrame deep size | Load | Profile + quality + insights | Report serialization | Process peak RSS |
  | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
  | Long | 10,484,732 | 218,431 × 6 | 42,594,177 B | 0.281 s | 0.651 s | 0.166 s | 267.2 MiB |
  | Wide | 10,484,480 | 11,700 × 128 | 11,980,932 B | 0.279 s | 0.335 s | 0.072 s | 267.2 MiB |

  Peak RSS is the one-shot Python process high-water mark, including interpreter/imports, input construction, and analysis; it is not an isolated DataFrame or deployed Streamlit server measurement. Combined pipeline time was approximately 1.10 s long and 0.69 s wide on this machine. These are local observations, not service-level guarantees.
- Privacy/security review: only `.env.example` is tracked; `.env` remains ignored. No dataset-content logging or durable application storage was found. Uploads are limited by bytes before parsing; `openpyxl` uses cached values (`data_only=True`) and does not execute workbook macros. Optional model requests target local Ollama only when explicitly configured and enabled; AI-off uses deterministic parsing. Static HTML passed to Streamlit is limited to app-owned theme/title markup.
- Accessibility/manual limits: browser accessibility snapshots exposed named controls and tab roles for upload, navigation, question input, cleaning, and report downloads. A screen-reader audit, exhaustive keyboard-only pass, and cross-browser check were not performed. No deployment host exists in this milestone, so host-side session isolation, storage, network, terms, and resource behavior remain unverified and must be assessed before making hosting claims.
- No release-blocking correctness or privacy issue was found in the tested local scope.

## Release checks continued in Milestone 12

- [x] Select Streamlit Community Cloud, review its published privacy and resource information, and check that a fresh app session starts without another session's dataset. Host memory, logs, backups, deletion timing, general network egress, and resource guarantees remain unverified.
- [x] Deploy with optional AI disabled; the live app showed no configured model.
- [ ] Complete a screen-reader audit and broader cross-browser accessibility checks. A keyboard smoke check covered upload, loading, navigation, and Ask submission; details are in the [deployment guide](../docs/deployment.md).
- [x] Run the synthetic upload-to-report workflow on the deployed app, including cleaning approval and undo, report downloads, and reset.
- [x] Keep `.env` and host secrets out of Git; no hosted secrets were needed for this app.

## Review outcome

User approved this review. Commit `aab6184` was pushed to `origin/main`, and `git ls-remote origin refs/heads/main` verified the same commit. The user later selected public Streamlit Community Cloud with AI off and approved deployment. Milestone 12 records the live checks and their limits.
