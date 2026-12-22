# InsightIQ

Where Data Meets Intelligence.

InsightIQ is a session-based data analysis application. It accepts a CSV or Excel workbook, previews a selected dataset, profiles columns, and reports deterministic data-quality findings. The project is being built milestone by milestone; capabilities are documented only after implementation and verification.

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

Milestone 6 adds a bounded, deterministic question workflow. It recognizes documented patterns such as `count rows by region`, `average revenue by region`, `top 5 region by count`, `monthly average revenue by order_date`, and `correlation between price and quantity`. Column names must match exactly (case-insensitive). Unsupported prompts are rejected; questions and dataset rows are not sent to an AI service. See the [Milestone 6 record](milestones/06-bounded-ask-your-data.md) for grammar, calculation rules, limitations, and verification evidence.

## Project status

- Milestone 1 (Understand and Plan): approved and pushed. See [milestone record](milestones/01-understand-and-plan.md).
- Milestone 2 (Project foundation and upload): approved and pushed. See [milestone record](milestones/02-foundation-and-upload.md).
- Milestone 3 (Profiling and quality investigation): approved and pushed. See [milestone record](milestones/03-profiling-and-quality.md).
- Milestone 4 (Controlled data cleaning): approved and pushed (`43198dc`). See [milestone record](milestones/04-controlled-cleaning.md).
- Milestone 5 (Deterministic analysis and visualizations): approved and pushed (`ab1e0ad`). See [milestone record](milestones/05-analysis-and-visualizations.md).
- Milestone 6 (Bounded Ask Your Data): approved and pushed (`3551d3d`). See [milestone record](milestones/06-bounded-ask-your-data.md).
- Proposed Milestones 7–12, including optional AI integration: [updated roadmap](milestones/roadmap-v2.md).

See [project requirements](docs/requirements.md), [architecture](docs/architecture.md), and [milestone index](milestones/README.md).
