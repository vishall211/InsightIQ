# InsightIQ Updated Roadmap

**Status:** Roadmap approved by user. Milestones 1–12 are implemented and published. The public Streamlit Community Cloud demo is live; its tested behavior and remaining host limitations are recorded in the Milestone 12 deployment guide.

## Product boundaries

- Deterministic Python functions remain the authority for profiles, quality findings, cleaning, analysis, and reported values.
- Ask Your Data uses a bounded parser and deterministic calculations. Query text is never executed as code or SQL.

## Proposed milestones

### Milestone 5 — Deterministic analysis and visualizations

**Objective:** Provide useful, repeatable exploratory analysis on the original or approved working copy.

**Work:** Add descriptive statistics, distributions, missingness summaries, suitable correlations, categorical comparisons, and date trends. Add chart selection rules and source-version labels.

**Technical requirements:** Put calculations in a separate `analysis/` module with typed results; keep UI rendering separate. Use Plotly only for verified chart needs. Reuse profile/quality results within a session revision to avoid redundant full-frame work. State sample-size and suitability guards.

**Prerequisites:** Milestones 1–4 approved and pushed; agreement on metric definitions and whether charts use the original or current working copy by default.

**Testing and acceptance:** Hand-check calculations; cover empty, one-row, all-null, unsuitable, and representative sample cases. Chart data must match displayed values and name its data version. Record load, analysis, and memory observations on wide and long files near the 10 MiB upload limit.

**Deliverables:** Analysis module, EDA UI, chart rules, calculation tests, and performance evidence.

### Milestone 6 — Bounded Ask Your Data workflow

**Objective:** Support a documented subset of useful questions through validated analysis operations.

**Work:** Define supported question forms for aggregation/grouping, top/bottom categories, time aggregation, comparisons, and correlations. Provide answer evidence and chart links where suitable.

**Technical requirements:** Define a typed query-plan schema and an allow-list of operations, columns, grouping fields, and parameters. Initially implement a deterministic parser/rule path and clear unsupported/ambiguous outcomes. No arbitrary code or SQL execution.

**Prerequisites:** Milestone 5 approved; analysis functions are stable and tested.

**Testing and acceptance:** Supported examples produce hand-verified results; missing-column, ambiguous, malicious, and unsupported prompts are rejected safely. Explanations cannot change computed results.

**Deliverables:** Question UI, query-plan schema and validator, supported-question guide, and valid/rejected prompt tests.

### Milestone 7 — Model assistance removal

**Status:** Model-backed features and their project files were removed at the user's request. See [the removal record](07-model-assistance-removal.md). Ask Your Data continues to use the deterministic Milestone 6 parser.

### Milestone 8 — Dashboard UI/UX and themes

**Objective:** Replace the long default dashboard presentation with a clear, responsive interface that supports both first-time and experienced users.

**Work:** Organize the existing workflow into Overview, Explore, Ask, and Clean sections. Add Light, Dark, and System appearance choices. Keep chart styling consistent with explicit light and dark palettes. Preserve analytical, download, and cleaning controls.

**Technical requirements:** Keep the analytical modules and session data contract unchanged. Use Streamlit-native navigation and controls, accessible contrast, responsive layout styling, and no new runtime dependency. Theme selection remains session-scoped.

**Prerequisites:** Milestones 1–7 completed. Existing functionality and test fixtures serve as regression baselines.

**Testing and acceptance:** Verify all section labels and theme options. Exercise existing upload, analysis, question, automated cleaning, manual cleaning, preview, approval, undo, and download tests. Load the project sample CSV and confirm sections and charts render without exceptions. Record any limits in browser-level visual verification.

**Deliverables:** Refreshed dashboard UI, theme-aware chart palette, regression tests, and this milestone evidence record.

### Milestone 9 — Deterministic insights

**Objective:** Surface a small set of evidence-backed findings proactively.

**Work:** Implement bounded checks for notable distributions, missingness, associations, and time behavior where data supports them.

**Technical requirements:** Findings derive from Milestone 5 calculations and use deterministic wording. Never infer causation from correlation.

**Prerequisites:** Milestone 5 approved; findings use the deterministic calculations.

**Testing and acceptance:** Each finding includes evidence, method, columns, and limitations. Include positive, negative, and unsuitable-data fixtures.

**Deliverables:** Insights module and UI, documented rule set, evidence examples, and tests.

### Milestone 10 — Session report and exports

**Objective:** Produce a downloadable summary of the current session’s selected dataset version and results.

**Work:** Report overview, quality findings, applied cleaning history, selected analysis, insights, and limitations. Keep cleaned CSV export and add PDF only if content and dependency cost are justified.

**Technical requirements:** Build reports from structured deterministic results; avoid unintended raw records and secrets; do not persist generated artifacts.

**Prerequisites:** Milestones 5 and 9 approved; cleaning history and dataset version semantics stable.

**Testing and acceptance:** Report calculations match the UI, missing sections render cleanly, download is valid, and reset clears application-owned report state.

**Deliverables:** Report builder, export UI, sample report, and content/download tests.

### Milestone 11 — End-to-end verification and release review

**Objective:** Resolve release-blocking correctness, security, privacy, performance, and usability issues.

**Work:** Verify the full upload-to-analysis-to-report flow, 10 MiB boundary behavior, invalid uploads, session reset, manual and automated cleaning, and deterministic question handling.

**Technical requirements:** Use representative narrow and wide data, measure peak memory and latency, review dependencies and secret handling, and record known limitations. Do not claim host-side deletion without evidence.

**Prerequisites:** Milestones 5–9 approved or explicitly scoped out.

**Testing and acceptance:** Critical automated tests pass; manual release checks are recorded; no unresolved critical issue remains; privacy and resource claims match observations.

**Deliverables:** Test/review report, issues and resolutions, performance evidence, and release checklist.

### Milestone 12 — Documentation and deployment

**Objective:** Make the verified product installable and demonstrable.

**Work:** Finalize setup and usage docs, architecture, supported questions, limitations, deployment configuration, and live demo checks.

**Technical requirements:** Keep secrets outside the repository. Verify host session isolation, temporary storage, resource limits, outbound network behavior, and privacy terms. Document host-side limits accurately.

**Prerequisites:** Milestone 11 approved; selected host reviewed.

**Testing and acceptance:** Clean setup succeeds; live representative workflow works; documented privacy and performance behavior matches observation.

**Deliverables:** Release documentation, deployed demo or explicit deployment blocker, sample artifacts, and Ship evidence.

### Milestone 13 — Checks and competition evidence automation

**Objective:** Make routine quality checks repeatable and maintain truthful evidence across the eight competition stages.

**Work:** Automate suitable lint, formatting, type or static checks if adopted, and tests. Organize evidence for Understand, Plan, Build, Test, Review, Document, Ship, and Automate.

**Technical requirements:** Keep workflows small and maintainable; do not fabricate Codex activity, screenshots, or test outcomes.

**Prerequisites:** Release checks and documentation are stable.

**Testing and acceptance:** Checks run cleanly from documented commands and CI; evidence points to real records and outputs; post-release work is prioritized.

**Deliverables:** CI workflow, maintenance instructions, evidence index, and post-release roadmap.

## Review gates and current next step

1. Milestones 1–9 are approved and pushed. Milestone 9 code is at `22b2e27`.
2. Milestone 10's session report implementation and evidence are complete, approved, and pushed as `4fef259`. Milestone 11's release review is pushed as `aab6184`. Milestone 12 deployment and hosted synthetic workflow are complete; see the [Milestone 12 record](12-documentation-and-deployment.md).
3. For each later milestone, record detailed scope and acceptance criteria before implementation; complete evidence and user review before committing and pushing its deliverables.

## Risks to carry forward

- The 10 MiB file cap does not constrain expanded DataFrame memory. Measure on representative near-limit data before claiming responsiveness.
