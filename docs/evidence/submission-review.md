# Submission review

The revised brief places insights, reporting, end-to-end review and deployment at 8–11. Their original records are 9–12 because the project also has a dashboard milestone at 8. The revised automation requirement is tracked here. Model assistance was retired by request, so there is no current model benchmark.

## Local acceptance checks by revised milestone

The local review passed 136 tests on Python 3.10.22 (18.96 s) and 3.12.16 (15.24 s). Earlier counts below describe intermediate checks. The project owner approved publication and hosted verification. See [GitHub Actions](https://github.com/vishall211/InsightIQ/actions/workflows/checks.yml) for results by commit.

| Brief | Evidence and scope |
| --- | --- |
| 1. Plan | Requirements, architecture, risks and test strategy are linked below. |
| 2. Upload | `test_ingestion.py` covers encodings, exact size limits, malformed files, duplicate headers and visible sheets. |
| 3. Quality | `test_quality.py` checks profiles, score arithmetic, severity boundaries and mixed dates. |
| 4. Cleaning | `test_cleaning.py` and `test_app.py` cover plans, previews, rejection, approval, export and undo. |
| 5. Explore | `test_analysis.py` checks distributions, missingness, comparisons, correlations and UTC trends. Local measurements follow. |
| 6. Ask | `test_questions.py` covers allowed plans, ambiguous names, refusals, result values and navigation. |
| 7. Optional models | Retired by user decision. No model evaluation is claimed for this release. |
| 8. Insights | `test_insights.py` checks all five families, eligibility thresholds, ordering and limits. |
| 9. Reports | `test_reporting.py` checks both versions, strict JSON, Markdown and aggregate values. |
| 10. Release review | `test_app.py` covers the dashboard, CSV and Excel workflows, session isolation, replacement and reset. |
| 11. Deployment | The public demo check below predates the local fixes. Provider retention and resource guarantees remain unknown. |
| 12. Automation | Both local suites passed. The GitHub workflow repeats the checks for Python 3.10 and 3.12. |

## Evidence by stage

| Stage | What to inspect |
| --- | --- |
| Understand | [Data contract and user journeys](../requirements.md) |
| Plan | [Module boundaries](../architecture.md), [risks](../risks.md) and [test strategy](../test-strategy.md) |
| Build | [Source](../../src/insightiq/) and [synthetic datasets](../../dataset/README.md) |
| Test | [Tests](../../tests/) and fresh installation results below |
| Review | Scoring, cleaning, date handling and performance observations below |
| Document | [Setup and user guide](../../README.md) and [milestone records](../../milestones/README.md) |
| Ship | [Deployment record](../deployment.md) and public demo check below |
| Automate | [Local checks](../../scripts/check.sh) and [workflow](../../.github/workflows/checks.yml) |

## Fresh installation

A temporary copy of the tracked files and proposed additions excluded ignored files, including the existing environment. On macOS, uv built the project with Python 3.12.16 and the locked development dependencies from the local package cache. All 43 installed packages passed the compatibility check. Ruff passed lint and formatting across 58 files. All 131 tests passed in 27.86 seconds.

The launcher passed Bash syntax validation and the workflow parsed as YAML. The fresh installation used a cached interpreter and packages. A separate Python 3.10.22 installation downloaded the interpreter and missing dependencies. All 48 packages passed compatibility checks. The Excel workflow exposed a tab reset on Streamlit 1.65.0. Submitting a question now explicitly selects Ask. Both the CSV and Excel tests assert the active tab on both versions. GitHub runner results are pending publication.

After the navigation and profile reuse changes, all 131 tests passed on both macOS environments. Python 3.10.22 with Streamlit 1.65.0 took 18.20 seconds. Python 3.12.16 with Streamlit 1.68.0 took 15.14 seconds. The report checks compare findings with and without profile reuse and verify their serialized values.

## Display and report review

The mixed Excel fixture originally triggered Streamlit conversion messages containing cell text. The display now converts mixed object columns to strings on a separate copy. With the updated display and report code, all 132 tests passed on Python 3.10 and 3.12. Neither run emitted the synthetic mixed-cell marker or a column conversion failure in captured process output. This is evidence for the tested paths only. It does not cover provider logs.

The [current sample report](submission-sample.md) comes from the larger synthetic CSV. It contains four insights, a score of 98.7, and 191 repeated rows out of 33,191. It includes effective weights and denominators. The earlier Milestone 10 sample preserves the original report format.

## Package and documentation checks

The source archive included all project files selected for review and package metadata. The wheel contained the 23 Python modules from the source tree, byte for byte, plus distribution metadata and the license. Neither package included the local virtual environment or package cache. All 58 relative links checked across 24 Markdown documents resolved to local paths.

A separate Python 3.12 environment installed the wheel with runtime dependencies only. From outside the repository, isolated Python loaded the installed Streamlit entry point. A three-row CSV became two rows after approved duplicate removal. Ask returned regional sums of 20 and 10. Both report controls appeared, undo restored three rows and reset removed the download controls.

Use the source archive for the dashboard demo. It includes the Streamlit configuration, sample datasets, launcher and documentation. The wheel contains only the Python package and its metadata.

## Public demo before publication of local fixes

In a fresh [hosted session](https://insightsiq.streamlit.app/), Space opened the upload picker. The validation CSV loaded with 8 rows and 5 columns. The original, Markdown and JSON download controls appeared. Ask stayed selected after submitting `count rows by region` and reported four groups using all eight rows. One label is a single space. The existing fixture requires that label to remain distinct, so the local answer now explains how whitespace differs from a missing value.

Duplicate removal previewed 8 → 7 and applied as shown. Undo restored eight rows. Clear dataset returned to an empty uploader without tabs or download controls. This run checked the public version only. It did not repeat the download-content checks from the original deployment.

## Numeric accuracy and charts

Five integer amounts of 4,000,000,000,000,000,001 sum to 20,000,000,000,000,000,005. The grouped and monthly tests check this exact integer. The dashboard displays it as text because a browser chart can round it. A floating-point total outside the supported range produces an explanation. Ordinary decimal amounts still use floating-point arithmetic.

The correlation fixture uses two large baselines, a perfect negative linear relationship, a blank and an infinity. Explore and the limited insight calculation both return −1 from 38 valid pairs. Centering the numbers before scaling preserves small differences. Constant columns have no defined Pearson correlation, including with themselves.

## Scoring and date interpretation

The five-row scoring fixture in `tests/test_quality.py` has one missing cell in ten, one repeated row, four valid numbers, one extra spelling among five labels and one outlier. The components contribute 31.5 + 16 + 20 + 8 + 12 = 87.5 points. Separate checks cover weight redistribution and severity changes at 10% and 50%.

In mixed columns, a number such as 42 previously produced a false January 1970 observation. The shared parser now excludes numbers without units. The regression checks two March dates, a number, invalid text and a null across profiling, quality, cleaning, Explore and Ask. Only the two March dates count.

## Cleaning and undo

The cleaning tests check previews, rejection, approval, combined plans, undo and CSV output. Changing the operation or deselecting a recommendation now removes the previous approval button. Both paths leave the working data and history untouched until a new preview is approved.

Parsing counts values that become missing and conversions such as text “1” becoming the number 1. Mapping a category in a mixed column preserves unrelated numeric values. A CSV export test verifies quoting when the new category contains a comma. Working summaries expire on revision changes, while undo still retains earlier dataframes in session memory. Repeated edits to large datasets can therefore increase memory use.

## Worksheet and date checks

The Streamlit test in `tests/test_app.py` loads a six-row Excel sheet with duplicate headers, a duplicate row, mixed types, missing cells and invalid dates. It checks that the hidden sheet is absent and that approving duplicate removal leaves the original workbook intact. The exported JSON shows five working rows, one change and the expected regional averages of 20 each (three rows used, two excluded). Loading the clean worksheet clears the prior answer and history. Clearing the dataset removes the workbook bytes and downloads.

The monthly analysis used to crash on 30 September 1677 because the first day of that month falls outside the nanosecond timestamp range. Explore and Ask now group by UTC calendar period. The regression in `tests/test_questions.py` verifies that 1 October at 00:30 with a +01:00 offset belongs to September UTC in both count and average results.

## Local performance

Run each command from the project root after setup on macOS or Linux.

```bash
.venv/bin/python scripts/measure_release.py long
.venv/bin/python scripts/measure_release.py wide
.venv/bin/python scripts/measure_release.py excel
```

| Workload | Bytes | Rows × columns | Load | Quality and insights | Report and exports | Peak process memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Long | 10,485,719 | 241,050 × 6 | 0.289 s | 0.437 s | 0.061 s | 241.9 MiB |
| Wide | 10,485,266 | 11,701 × 128 | 0.280 s | 0.183 s | 0.008 s | 255.4 MiB |
| Excel | 10,080,279 | 47,000 × 3 | 1.280 s | 4.818 s | 0.009 s | 157.8 MiB |

Each row records one local run in a fresh process. The long sample repeats two sales records with a missing discount. The wide sample repeats a constant numeric row. The workbook contains a different 256-character reference suffix per row. Reusing profiles in insights and reports reduced the observed Excel total from 10.57 seconds to 6.11 seconds in two individual runs. The script checks the JSON row count and generates Markdown. Memory includes imports and synthetic data generation. Timings exclude both. These measurements do not cover browser rendering, concurrent sessions, or other workbook layouts.
