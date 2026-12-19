# InsightIQ project instructions

## Product principles

- Build a reliable analytical engine first; interpretation follows verified calculations.
- Keep the first release modular and small enough to validate end to end.
- Do not claim behavior, test results, privacy guarantees, or deployment status without evidence.
- Ask for review and approval at each milestone boundary before moving to the next.

## Data and security

- Enforce the 10 MiB CSV/Excel upload limit before parsing.
- Dataset data and associated analytical state are session-only. Do not persist them, log their contents, or send them to an external service without explicit user consent.
- Preserve uploaded originals; cleaning runs only on a separate working copy and requires user approval.
- Never execute arbitrary user-provided or model-generated code or SQL.
- Treat findings as evidence-based candidates; explain rules, denominators, and limitations.

## Engineering

- Keep presentation, ingestion, profiling, quality, cleaning, analysis, questions, insights, reporting, and optional AI responsibilities separate.
- Prefer Python, Streamlit, Pandas, NumPy, Plotly, Pytest, Ruff, and uv where they fit. Add dependencies only for an identified need.
- Use focused functions, clear names, type hints where useful, and explicit error handling.
- Do not add tests unless requested by the user or required by an agreed milestone. Once testing work is authorized, prioritize deterministic unit and workflow tests for analytical behavior.
- Maintain docs and truthful evidence across Understand, Plan, Build, Test, Review, Document, Ship, and Automate.
- Maintain one detailed record per milestone in `milestones/`, with scope, acceptance criteria, progress, verification evidence, open issues, and review outcome. Update the milestone record and index throughout the work and at completion.
- After a milestone is completed and approved, create a meaningful Git commit for its deliverables and push it to the configured project remote. Never claim a push succeeded without verifying the remote result. If no remote is configured or pushing fails, report that blocker clearly; do not silently treat a local commit as a push.
