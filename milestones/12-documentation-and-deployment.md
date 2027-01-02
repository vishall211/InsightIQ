# Milestone 12 — Documentation and deployment

**Status:** Deployed and live-checked at [insightsiq.streamlit.app](https://insightsiq.streamlit.app/). Local documentation and three-version validation were pushed before deployment; this record includes the Cloud build and synthetic end-to-end results.
**Prerequisite:** Milestone 11 is approved and pushed (`aab6184`).

## Goal

Make InsightIQ easy to install and explain how the selected host will handle access, uploads, and the limits of what we have verified.

## Acceptance criteria

- [x] Document setup, dependencies, project structure, supported questions, optional AI, and local data handling in the README.
- [x] Select a host and decide whether the app will be public or private.
- [x] Keep secrets out of Git and leave AI off in the hosted app.
- [x] Document the host's published resource and privacy information, the app's session and network behavior, and what remains unknown.
- [x] Confirm that the host installs the locked dependencies and starts `src/insightiq/app.py` with Python 3.12.
- [x] Deploy the public app and test the upload-to-report workflow, including reset.
- [x] Record the live URL and deployment evidence, or document a specific blocker.

## Host and access choice

The app is live at [https://insightsiq.streamlit.app/](https://insightsiq.streamlit.app/), using the public `vishall211/InsightIQ` repository, `main`, and `src/insightiq/app.py`. Python 3.12 was selected. The Cloud build log shows dependencies syncing from the committed `uv.lock` and the Streamlit server starting. The log notes that both `uv.lock` and Poetry project metadata were detected, then chooses `uv-sync`; deployment succeeded. See the [dependency guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) and [deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).

The user selected public access after reviewing the consequences: anyone may open the app and upload a file, and public apps may be indexed. Community Cloud documents a private-app option with a workspace limit, but that is not the selected mode. See its [sharing settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app) and [indexing information](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app/indexability).

## Data handling and host limits

Uploads are sent to Streamlit's infrastructure for processing. InsightIQ keeps data and analysis state in the active Streamlit session and does not intentionally save uploaded files or reports to durable app storage. We confirmed a fresh browser session started without the test dataset, while a separate session retained it. This does not establish the host's handling of process memory, logs, backups, or deletion. We cannot promise a retention period or secure deletion. The hosted test used synthetic data; do not invite people to upload sensitive files.

Community Cloud says apps may hibernate after 12 hours without traffic. Its published CPU and memory ranges are approximate and can change; check actual behavior after deployment. Review Streamlit's current [trust and security information](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/trust-and-security) and [privacy notice](https://streamlit.io/privacy-policy) before inviting users.

In deterministic mode, InsightIQ makes no outbound model requests. The optional Ollama adapter is off unless a model is configured and the user enables it in the app; it only accepts loopback HTTP. In a Cloud app, loopback points to the hosted container, not the developer's computer, so the local Ollama service is unavailable. No remote model provider is configured. This code review does not establish Community Cloud's general network-egress behavior.

No credentials are needed for the current app. Local `.env` files are excluded from Git. If a future integration needs credentials, use the host's [secrets settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).

## Coverage across the milestones

| Milestones | Evidence checked | Result |
|---|---|---|
| 01 | Approved scope, requirements, and risk record | Planning record reviewed |
| 02–03 | Ingestion, profiling, and quality tests; synthetic fixtures | CSV/Excel, upload limits, profiles, and findings pass |
| 04–05 | Cleaning and analysis tests; AppTest workflows | Preview, approval, undo, calculations, and correlation edge cases pass |
| 06–08 | Question, AI, and UI tests; local browser check | Supported/rejected questions, AI-off behavior, themes, and Ask navigation pass |
| 09–10 | Insight and report tests | Finding evidence and aggregate-only report exports pass |
| 11 | Full workflow, boundary checks, and near-limit measurements | Existing release evidence reviewed; current suite passes |
| 12 | Documentation, package build, local runtime checks, Cloud build, and live workflow | Local checks and synthetic hosted workflow passed; host retention and screen-reader behavior remain unverified |

## Local validation

Added [`dataset/insightiq_validation_sample.csv`](../dataset/insightiq_validation_sample.csv), an 8-row synthetic file with a duplicate row, missing and invalid dates, mixed numeric text, and category spelling variants. Tests check its exact quality findings, region counts, and monthly totals. The AppTest workflow uploads it, previews and approves a numeric conversion, confirms the original remains unchanged, asks a deterministic question, checks report controls, and clears the session. A separate two-session test confirms clearing one session leaves the other untouched.

The complete suite passed on all three tested runtimes after adding ingestion checks for UTF-8 BOM and cp1252 CSVs, quoted commas, blank headers, multiple visible Excel sheets, formulas without cached values, and oversized `.xlsx` files:

- Python 3.10.22 with Streamlit 1.65.0: **164 passed**.
- Python 3.11.18 with Streamlit 1.68.0: **164 passed**.
- Python 3.12.16 with Streamlit 1.68.0: **164 passed**.

The Python 3.10 run found that `datetime.UTC` is unavailable there. The benchmark now uses `datetime.timezone.utc`, with a regression test. Streamlit 1.65's AppTest does not retain manually assigned tab state across a button rerun, so that assertion is version-gated. In a real browser on Python 3.10, the app loaded the fixture, answered `count rows by region` with four groups, and kept Ask selected.

Ruff lint and formatting checks passed; `uv lock --check` resolved 64 packages and passed; `git diff --check` passed. The project wheel and source archive built from the available dependency cache, and the wheel contains the app entrypoint and core modules. The local Streamlit server returned HTTP 200. Near-limit processing measurements are recorded in [Milestone 11](11-end-to-end-verification.md); those are local observations, not hosted performance guarantees.

## Hosted deployment evidence

The public app is [https://insightsiq.streamlit.app/](https://insightsiq.streamlit.app/). The Cloud build log identified the repository, `main` branch, and entrypoint; synced dependencies with `uv-sync` from `uv.lock`; and reported the app server listening on port 8501. Advanced settings used Python 3.12 and no secrets. The UI confirmed AI was off because no model was configured.

Using the synthetic fixture, the live test checked preview and profile, quality findings, charts, grouped Ask results, monthly and numeric analysis, duplicate-removal preview and approval, undo, Markdown and JSON report downloads, and dataset reset. A second app session opened without the fixture. The report JSON included aggregate profile values, including single-occurrence category values, but not full source rows or upload bytes. The app's report is therefore not necessarily free of user-provided text.

Keyboard smoke coverage included Upload with Space, loading the fixture, tab navigation, and asking a question. A screen-reader audit was not performed. Host retention/deletion/log behavior, service guarantees, general network egress, and long-term behavior remain unverified. See [deployment notes](../docs/deployment.md) for details.

## Review outcome

The user reviewed and approved the local documentation and validation changes for publication, then explicitly approved proceeding with public deployment. The app and synthetic live workflow are now verified. The updated deployment evidence and remaining host limitations are documented here and in the deployment guide.
