# Milestone 02 — Project Foundation and Upload

**Status:** Approved, committed, and pushed.  
**Stage mapping:** Build, with Test and Document evidence.  
**Prerequisite:** Milestone 1 approved and pushed (`a062548`).

## Objective

Create the Python application foundation and a safe session-scoped upload workflow for CSV and Excel workbooks.

## Scope

- Establish package metadata, dependency configuration, ignore rules, and local run instructions.
- Validate CSV and `.xlsx` uploads up to 10 MiB before parsing.
- List visible Excel sheets and load one selected worksheet only.
- Preview the dataset, dimensions, inferred types, and distinct counts; allow downloading the original during the active session.
- Keep upload bytes and parsed data in Streamlit session state; support explicit clearing.
- Reject `.xls`, `.xlsm`, unsupported, empty, malformed, and corrupt inputs clearly.

## Acceptance criteria

- [x] Required project foundation files and package structure exist.
- [x] Upload validation enforces 10 MiB and supported extensions before parsing.
- [x] CSV parser handles UTF-8 BOM and cp1252 fallback without silently skipping bad lines.
- [x] Excel parser lists visible worksheets and reads only the selected `.xlsx` sheet.
- [x] UI previews data and shows row/column counts and inferred type information.
- [x] Original bytes and parsed frame are stored only in current Streamlit session state; explicit reset removes them.
- [x] Automated ingestion tests pass in an environment with declared dependencies installed.
- [x] Streamlit app renders and CSV upload/preview/session-reset workflow passes through Streamlit AppTest.

## Implementation record

- Added `pyproject.toml` with Python 3.10+, Streamlit, Pandas, OpenPyXL, and optional Pytest/Ruff development tools.
- Added ingestion module and Streamlit entry point. `.xls` is rejected; `.xlsm` is rejected to avoid macro-enabled files. Only visible worksheets are offered.
- Explicit reset clears app-owned dataset state and rotates the uploader widget key so the prior upload is dropped when Streamlit removes the old widget.
- Added a project Streamlit server upload ceiling of 11 MB to permit a full 10 MiB payload; the ingestion layer enforces the exact 10 MiB byte limit before invoking parsers.
- Added pre-parser content checks for the XLSX ZIP signature and binary/control bytes in CSV uploads.
- Added ingestion tests for size/extension validation, CSV parsing, visible-sheet selection, and corrupt workbooks.
- Updated README with installation/run instructions and current project status.
- Added executable `run.sh` menu for launching the GUI, running tests and lint/format checks, and setting up the development environment.
- A dependency lockfile was added during the later project audit; `uv lock --check` and `uv sync --locked --extra dev` both passed.

## Verification and limitations

- Project-local Python 3.12 environment installed the declared dependencies successfully after network access was approved.
- `pytest -q`: 6 tests passed, including CSV validation, malformed rows, Excel sheet selection, hidden-sheet rejection, corrupt workbook handling, and Streamlit CSV upload/preview/reset workflow.
- `ruff check src tests`: passed. `ruff format --check src tests`: passed.
- `bash -n run.sh` and launcher menu selection of lint, format, tests, and exit: passed; tests through the menu returned 6 passed.
- `python3.12 -m compileall -q src tests` and `git diff --check`: passed.
- Streamlit `AppTest` verified the title/uploader render, CSV upload, preview dimensions, session bytes, and reset clearing both dataset state and uploader state. The server process starts; an external curl health check could not connect to its socket in this environment, so no browser-based check is claimed.
- CSV smoke checks confirmed UTF-8 BOM, cp1252 fallback, size guard, malformed extra-field rejection, and binary-content rejection. This check exposed Pandas treating an extra CSV field as an implicit index; the loader now sets `index_col=False` and promotes `ParserWarning` to an error.
- The 10 MiB upload cap limits compressed input bytes, not expanded workbook memory. Pathological workbooks require later performance/security testing.
- Streamlit host infrastructure retention has not been independently verified; UI wording avoids promising host-level deletion.

## Review outcome

User said the milestone is working as expected and requested a menu launcher. Treated as approval of Milestone 2. Commit `d671f1a` was pushed to `origin/main`.

## Evidence

- Source: `src/insightiq/`
- Tests: `tests/test_ingestion.py`
- Run: `uv sync --extra dev && uv run pytest`
- App: `uv run streamlit run src/insightiq/app.py`
- Launcher: `./run.sh`
