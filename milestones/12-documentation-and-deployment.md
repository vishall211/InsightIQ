# Milestone 12 — Documentation and deployment

**Status:** Local documentation and validation are approved and pushed (`247a01d`). Public Streamlit Community Cloud is selected; the app has not been deployed or checked there.
**Prerequisite:** Milestone 11 is approved and pushed (`aab6184`).

## Goal

Make InsightIQ easy to install and explain how the selected host will handle access, uploads, and the limits of what we have verified.

## Acceptance criteria

- [x] Document setup, dependencies, project structure, supported questions, optional AI, and local data handling in the README.
- [x] Select a host and decide whether the app will be public or private.
- [ ] Keep secrets out of Git and leave AI off in the hosted app.
- [x] Document the host's published resource and privacy information, the app's session and network behavior, and what remains unknown.
- [ ] Confirm that the host installs the locked dependencies and starts `src/insightiq/app.py` with Python 3.12.
- [ ] Deploy the public app and test the upload-to-report workflow, including reset.
- [ ] Record the live URL and deployment evidence, or document a specific blocker.

## Host and access choice

The selected host is [Streamlit Community Cloud](https://share.streamlit.io/), using the public `vishall211/InsightIQ` repository, the `main` branch, and `src/insightiq/app.py` as the entrypoint. Python 3.12 is the planned hosted version. Community Cloud currently supports the project's `uv.lock`, so the project does not need a second dependency file. See the [dependency guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) and [deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).

The user selected public access after reviewing the consequences: anyone may open the app and upload a file, and public apps may be indexed. Community Cloud documents a private-app option with a workspace limit, but that is not the selected mode. See its [sharing settings](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app) and [indexing information](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app/indexability).

## Data handling and host limits

Uploads are sent to Streamlit's infrastructure for processing. InsightIQ keeps data and analysis state in the active Streamlit session and does not intentionally save uploaded files or reports to durable app storage. This describes the app, not the host: its handling of process memory, logs, backups, and deletion has not been verified. We cannot promise a retention period or secure deletion. Use only synthetic data for the hosted check, and do not invite people to upload sensitive files.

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
| 12 | Documentation, package build, and local runtime checks | Local checks pass; hosted checks remain open |

## Local validation

Added [`dataset/insightiq_validation_sample.csv`](../dataset/insightiq_validation_sample.csv), an 8-row synthetic file with a duplicate row, missing and invalid dates, mixed numeric text, and category spelling variants. Tests check its exact quality findings, region counts, and monthly totals. The AppTest workflow uploads it, previews and approves a numeric conversion, confirms the original remains unchanged, asks a deterministic question, checks report controls, and clears the session. A separate two-session test confirms clearing one session leaves the other untouched.

The complete suite passed on all three tested runtimes after adding ingestion checks for UTF-8 BOM and cp1252 CSVs, quoted commas, blank headers, multiple visible Excel sheets, formulas without cached values, and oversized `.xlsx` files:

- Python 3.10.22 with Streamlit 1.65.0: **164 passed**.
- Python 3.11.18 with Streamlit 1.68.0: **164 passed**.
- Python 3.12.16 with Streamlit 1.68.0: **164 passed**.

The Python 3.10 run found that `datetime.UTC` is unavailable there. The benchmark now uses `datetime.timezone.utc`, with a regression test. Streamlit 1.65's AppTest does not retain manually assigned tab state across a button rerun, so that assertion is version-gated. In a real browser on Python 3.10, the app loaded the fixture, answered `count rows by region` with four groups, and kept Ask selected.

Ruff lint and formatting checks passed; `uv lock --check` resolved 64 packages and passed; `git diff --check` passed. The project wheel and source archive built from the available dependency cache, and the wheel contains the app entrypoint and core modules. The local Streamlit server returned HTTP 200. Near-limit processing measurements are recorded in [Milestone 11](11-end-to-end-verification.md); those are local observations, not hosted performance guarantees.

## Remaining work

The local changes are pushed in commit `247a01d`. Community Cloud still needs to build that revision with Python 3.12 and the committed lockfile. Leave AI unconfigured, check the public visibility setting, and run the upload, Ask, cleaning, report, and reset workflow using a synthetic fixture. Record the live URL and results here. No app has been deployed yet. The `git push` command confirmed that GitHub advanced `main` from `be38404` to `247a01d`; a later direct remote lookup failed because DNS could not resolve `github.com`.

## Review outcome

The user reviewed and approved the local documentation and validation changes for publication. Commit `247a01d` was pushed to `origin/main`. Deployment readiness still depends on the Cloud build and live host checks above.
