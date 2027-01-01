# Milestone 08 — Dashboard UI/UX and themes

**Status:** Approved. Original milestone was pushed as `0932c30`; the navigation-state correction is committed locally in `38353f9` and awaits authenticated push.

## Objective

Replace the long, default Streamlit presentation with a professional, clear interface while preserving existing data, analysis, AI opt-in, and cleaning workflows.

## Scope

- Add Overview, Explore, Ask, and Clean dashboard sections.
- Add System, Light, and Dark appearance choices in the sidebar.
- Add responsive spacing, styled metric cards, clearer section hierarchy, and consistent controls.
- Apply light and dark palettes to Plotly charts.
- Preserve existing session-only data behavior and all existing operations.

## Acceptance criteria

- Theme selector offers System, Light, and Dark and defaults to System.
- Dashboard exposes Overview, Explore, Ask, and Clean after data is loaded.
- Theme selection does not raise errors.
- Existing workflows remain covered by regression tests.
- The sample dataset loads, displays dashboard sections, and renders charts without application exceptions.
- No new runtime dependency is introduced.

## Progress and implementation

- [x] Added sidebar appearance selector and application theme styling.
- [x] Added top-level dashboard navigation while retaining the Explore sub-tabs.
- [x] Added a dark Plotly palette and passed the selected palette into chart styling.
- [x] Increased section navigation sizing and spacing, with a two-column layout on small screens.
- [x] Styled data tables, messages, controls, upload dropzone, and primary actions to follow the selected theme.
- [x] Aligned related original-file actions and the Ask input/submit controls. Download and undo actions share a row when both are available.
- [x] Added a regression test for theme choices and top-level sections.
- [x] Post-approval correction: top-level tabs now track their selected label across Streamlit reruns, so submitting an Ask question keeps the Ask section open.
- [x] User review and approval received.
- [x] Commit created as `0932c300ed4735c6e7b0f4fc05e749d3ea2bb06f`.
- [x] Push verified. `origin/main` points to `0932c300ed4735c6e7b0f4fc05e749d3ea2bb06f`.

## Verification evidence

- `pytest -q`: 126 passed.
- `ruff check src/insightiq/app.py src/insightiq/ui/charts.py tests/test_app.py`: passed.
- Sample `dataset/insightiq_sample.csv`: 5,520,560 bytes and 33,191 rows loaded in AppTest. Overview, Explore, Ask, and Clean were present, four charts rendered, and there were no app exceptions. AppTest needed a 60-second timeout for this 5.3 MB fixture because its default timeout is 3 seconds.
- `git diff --check`: passed.
- Browser inspection covered Overview, Explore, Ask, and Clean in Light and Dark modes. There were no browser console errors. System appearance followed the machine's dark preference.
- At a 390 px viewport, section navigation used two columns with 52 px tab targets and summary metrics stacked. The Ask action aligned with the input at desktop width and stacked below it on mobile.
- The file-drop area, alert surfaces, radio selection color, primary buttons, and data cells were checked for theme contrast. The dark primary action uses dark text for contrast against cyan.
- The 5.5 MB sample CSV loaded in AppTest with 33,191 rows and 14 columns. Four charts rendered, all dashboard sections were present, and no app exceptions occurred. AppTest needed a 60-second timeout for this fixture because its default timeout is 3 seconds.
- 2027-01-01 post-approval correction: reproduced the Ask form's return to Overview after submission. Added keyed `st.tabs` state with `on_change="rerun"` and an AppTest regression assertion that the selected Ask section remains active after answer submission. Current Streamlit is 1.68.0; the tab state API requires 1.55+, so the declared minimum was raised from 1.50 to 1.55 and the lock metadata was refreshed. The full suite passed (154 tests), Ruff and format checks passed, and `uv lock --check` passed.
- User confirmed the Ask submission now stays on the Ask section. The correction is included in local commit `38353f9` and awaits authenticated push.

## Open issues and limitations

- Browser checks used one local browser. Cross-browser rendering was not tested.
- Streamlit's dataframe renderer retains its host-theme column header colors while themed cell colors follow the app choice. This remains readable, though Light mode can show a dark column header on light cells.
- Visual screenshots were inspected during the session but were not saved as repository artifacts.

## Review outcome

User approved Milestone 08. Commit `0932c300ed4735c6e7b0f4fc05e749d3ea2bb06f` was pushed to `origin/main`. `git ls-remote origin refs/heads/main` verified the same commit.
