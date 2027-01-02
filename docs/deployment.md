# Deployment

## Status

Public Streamlit Community Cloud is the selected host. InsightIQ has been tested locally but has not been deployed. The current changes still need to be published before the Cloud build and live checks can run.

## Set up the app

The entrypoint is `src/insightiq/app.py`. The project declares dependencies in `pyproject.toml` and commits `uv.lock`, which Community Cloud currently supports. Use Python 3.12 for the hosted app; that is the version used in the local runtime check.

Once the changes are reviewed and pushed:

1. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) with the GitHub account that can access `vishall211/InsightIQ`.
2. Create an app from the `main` branch and set the entrypoint to `src/insightiq/app.py`.
3. Choose Python 3.12 in Advanced settings. The deterministic app does not need secrets.
4. Set the app to public.
5. Review the build logs, then run the checks below with a synthetic fixture.
6. Add the live URL and test results to this guide and the [Milestone 12 record](../milestones/12-documentation-and-deployment.md).

## Public access and uploaded data

The GitHub repository is public. Community Cloud's documentation says a public repository produces a public app by default, and public apps may appear in search results. Its sharing settings also describe a private option and a workspace limit for private apps. See [sharing settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app) and [app indexing](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app/indexability).

Anyone who opens the public app can upload a CSV or Excel file. Those files are sent to Streamlit's hosting infrastructure for processing. InsightIQ keeps the data in the active app session and does not intentionally save uploads or reports to durable app storage. We have not verified how the host handles process memory, logs, backups, or deletion, so do not invite people to upload sensitive data. The app cannot promise secure deletion or a host retention period.

Streamlit documents that Community Cloud apps may hibernate after 12 hours without traffic. Its published CPU and memory ranges are approximate and may change; measure the deployed app rather than treating them as guarantees. See [app management and resource limits](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app).

## AI and network behavior

Leave `INSIGHTIQ_AI_MODEL` unset on Community Cloud. Deterministic Ask Your Data works without AI. If AI is enabled, the current adapter only accepts a loopback Ollama address; on Cloud, that address refers to the hosted container, not your computer. The app has no remote model endpoint configured. The app makes no outbound model requests in deterministic mode. This code review does not establish the host's general outbound network behavior.

No hosted credentials are needed. Keep local `.env` files out of Git. If a future integration needs credentials, use the selected platform's secrets settings; do not put secrets in the repository. See [Community Cloud secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).

## Live checks

Use only the synthetic fixtures in `dataset/`:

- Upload a fixture and check its preview, profile, quality findings, and charts.
- Ask a supported question and confirm the answer and row counts.
- Preview and approve one cleaning operation, then undo it.
- Download Markdown and JSON reports.
- Clear the dataset and confirm the data and report controls disappear.
- Check the logs for accidental dataset values and record observed cold-start and upload behavior.

Review Streamlit's current [trust and security information](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/trust-and-security) and [privacy notice](https://streamlit.io/privacy-policy) before inviting anyone to use the app. These pages do not establish a specific retention period for uploaded datasets in a running app.
