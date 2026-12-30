# InsightIQ

Where Data Meets Intelligence.

InsightIQ is a session-based data analysis application. It accepts a CSV or Excel workbook, previews a selected dataset, profiles columns, and reports deterministic data-quality findings and evidence-backed insights. The project is being built milestone by milestone; capabilities are documented only after implementation and verification.

## Run locally

Requires Python 3.10 or newer and [uv](https://docs.astral.sh/uv/).

```bash
chmod +x run.sh
./run.sh
```

Choose GUI, tests, lint, formatting checks, or environment setup from the menu. You can still launch the GUI directly with `uv run streamlit run src/insightiq/app.py`.
The committed `uv.lock` pins the resolved dependency set; the setup option uses `uv sync --locked` to keep installs aligned with it.

The upload workflow supports CSV and `.xlsx` files up to 10 MiB. For Excel, it lists visible worksheets and loads only the selected sheet. Dataset data is held in the active Streamlit session; it is not written to an application database or upload directory. Hosting infrastructure may have its own transient retention behavior.

## Ask your data

Milestone 6 provides bounded, deterministic question patterns, including `count rows by region`, `average revenue by region`, `top 5 region by count`, monthly trends, and correlations. An optional Milestone 7 local Qwen adapter can interpret other phrasing, select a verified result highlight, and prioritize existing deterministic cleaning recommendations. It is disabled by default. Configure `INSIGHTIQ_AI_MODEL` (for example, `qwen3:4b-instruct-2507-q4_K_M`) and enable the session checkbox to use it. The local model can receive the question, column names/types, computed answer aggregates, and minimized recommendation metadata. It never receives raw rows or file bytes, and its output cannot calculate answers or create cleaning operations. See [Milestone 6](milestones/06-bounded-ask-your-data.md) and [Milestone 7](milestones/07-ai-adapter-and-model-evaluation.md) for the contracts and evidence.

To enable the optional fallback, install Ollama separately, pull the selected model with `ollama pull qwen3:4b-instruct-2507-q4_K_M`, start Ollama, then set `INSIGHTIQ_AI_MODEL=qwen3:4b-instruct-2507-q4_K_M` before launching InsightIQ. Without that setting, the app uses the M6 deterministic workflow only. Local inference adds model memory and latency requirements; it is not needed to run the app.

## Automated insights

The Overview generates a bounded list of deterministic findings for the uploaded original or current working version. Rules cover missingness, Tukey outlier candidates, strong Pearson associations, category concentration, and monthly record volume. Each finding shows evidence, method, threshold, and limitations. Findings are calculated in the active session, and no model writes or changes their wording. See [Milestone 9](milestones/09-deterministic-insights.md) for the rule contract and verification evidence.

## Project status

- Milestone 1 (Understand and Plan): approved and pushed. See [milestone record](milestones/01-understand-and-plan.md).
- Milestone 2 (Project foundation and upload): approved and pushed. See [milestone record](milestones/02-foundation-and-upload.md).
- Milestone 3 (Profiling and quality investigation): approved and pushed. See [milestone record](milestones/03-profiling-and-quality.md).
- Milestone 4 (Controlled data cleaning): approved and pushed (`43198dc`). See [milestone record](milestones/04-controlled-cleaning.md).
- Milestone 5 (Deterministic analysis and visualizations): approved and pushed (`ab1e0ad`). See [milestone record](milestones/05-analysis-and-visualizations.md).
- Milestone 6 (Bounded Ask Your Data): approved and pushed (`3551d3d`). See [milestone record](milestones/06-bounded-ask-your-data.md).
- Milestone 7 (Optional AI adapter and model evaluation): approved and pushed (`5cb59fa`). See [milestone record](milestones/07-ai-adapter-and-model-evaluation.md), [model evaluation report](docs/evidence/m7-model-evaluation.json), and [advisory smoke evidence](docs/evidence/m7-ai-advisory-smoke.json).
- Milestone 8 (Dashboard UI/UX and themes): approved and pushed (0932c30). See [milestone record](milestones/08-dashboard-ui-ux.md).
- Milestone 9 (Deterministic insights): implementation and automated verification are complete and awaiting user review. See [milestone record](milestones/09-deterministic-insights.md) and [sample evidence](docs/evidence/m9-sample-insights.json).
- Proposed Milestones 10–13: [updated roadmap](milestones/roadmap-v2.md).

See [project requirements](docs/requirements.md), [architecture](docs/architecture.md), and [milestone index](milestones/README.md).
