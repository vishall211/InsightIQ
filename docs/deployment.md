# Deployment

## Status

InsightIQ is deployed on [Streamlit Community Cloud](https://insightsiq.streamlit.app/) from `vishall211/InsightIQ`, branch `main`, entrypoint `src/insightiq/app.py`. The app is public. It was launched with Python 3.12, no secrets, and optional AI left off. The live checks below used only the synthetic fixture in `dataset/`.

## Build configuration

The entrypoint is `src/insightiq/app.py`. The project declares dependencies in `pyproject.toml` and commits `uv.lock`, which Community Cloud currently supports. Use Python 3.12 for the hosted app; that is the version used in the local runtime check.

The current Cloud settings use the `main` branch and `src/insightiq/app.py` entrypoint with Python 3.12. The build log shows Community Cloud syncing dependencies from the committed `uv.lock` and starting the Streamlit server. It also reports that both `uv.lock` and the Poetry project metadata are present, then selects its `uv-sync` installer. The app started successfully; this is a notice, not a failed build.

## Public access and uploaded data

The GitHub repository is public. Community Cloud's documentation says a public repository produces a public app by default, and public apps may appear in search results. Its sharing settings also describe a private option and a workspace limit for private apps. See [sharing settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app) and [app indexing](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app/indexability).

Anyone who opens the public app can upload a CSV or Excel file. Those files are sent to Streamlit's hosting infrastructure for processing. InsightIQ keeps the data in the active app session and does not intentionally save uploads or reports to durable app storage. We have not verified how the host handles process memory, logs, backups, or deletion, so do not invite people to upload sensitive data. The app cannot promise secure deletion or a host retention period.

Streamlit documents that Community Cloud apps may hibernate after 12 hours without traffic. Its published CPU and memory ranges are approximate and may change; measure the deployed app rather than treating them as guarantees. See [app management and resource limits](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app).

## AI and network behavior

Leave `INSIGHTIQ_AI_MODEL` unset on Community Cloud. Deterministic Ask Your Data works without AI. If AI is enabled, the current adapter only accepts a loopback Ollama address; on Cloud, that address refers to the hosted container, not your computer. The app has no remote model endpoint configured. The app makes no outbound model requests in deterministic mode. This code review does not establish the host's general outbound network behavior.

No hosted credentials are needed. Keep local `.env` files out of Git. If a future integration needs credentials, use the selected platform's secrets settings; do not put secrets in the repository. See [Community Cloud secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).

## Live checks

The deployed workflow was exercised with [`insightiq_validation_sample.csv`](../dataset/insightiq_validation_sample.csv):

- The app loaded 8 rows and 5 columns; the preview, profile, quality findings, and charts rendered.
- `count rows by region` returned four groups, with 8 rows used and none excluded.
- The numeric and monthly trend views, missing-data view, and group comparison rendered.
- Removing exact duplicate rows previewed 8 → 7 rows. Approval applied the change; Undo restored all 8 rows.
- Markdown and JSON session reports downloaded successfully. The JSON contained profile and frequency aggregates, including singleton category values; it did not contain the fixture's full source rows or uploaded bytes. Treat report files as data and share them carefully.
- Clear dataset returned the first test session to the upload screen. A separate fresh browser session also opened without the fixture, while the original test session still held its data.
- A keyboard smoke check covered upload activation with Space, dataset loading, tab navigation, and Ask submission. A screen-reader audit and broad cross-browser accessibility review were not performed.

The live page showed optional AI off because `INSIGHTIQ_AI_MODEL` is not configured. The build log recorded dependency installation from `uv.lock` and successful server startup. These checks establish the observed app behavior during this test, not a host guarantee. We did not verify process-memory lifetime, infrastructure logs, backups, deletion timing, service-level resource limits, or general network egress. Do not use this public demo for sensitive datasets. Review Streamlit's current [trust and security information](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/trust-and-security) and [privacy notice](https://streamlit.io/privacy-policy) before inviting others.
