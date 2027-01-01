# InsightIQ session report

## Overview

- **File:** insightiq_sample.csv
- **Worksheet:** Not applicable
- **Dataset version:** Uploaded original
- **Working revision:** 0
- **Dimensions:** 33,191 rows × 14 columns
- **In-memory dataframe size:** 24,650,918 bytes

## Data quality

- **Heuristic score:** 98.7
- **Interpretation:** Heuristic diagnostic only; not a universal measure or cross-dataset ranking.

| Issue | Column | Affected | Severity | Method |
|---|---|---:|---|---|
| High-cardinality column | record_id | 33191 | informational | distinct >= 50 and distinct/non-null >= 0.90 |
| Missing values | customer_id | 1952 | low | null count / total rows |
| Missing values | order_date | 328 | low | null count / total rows |
| Possible mixed date values | order_date | 1729 | low | date parse success in [50%, 95%) of non-null values |
| Missing values | region | 771 | low | null count / total rows |
| Category spelling variants | region | 32420 | high | Unicode NFKC + trim + casefold grouping |
| Category spelling variants | region.1 | 33191 | high | Unicode NFKC + trim + casefold grouping |
| Possible mixed numeric types | quantity | 2553 | low | numeric parse success in [50%, 95%) of non-null values |
| Missing values | revenue | 1144 | low | null count / total rows |
| Possible mixed numeric types | revenue | 2463 | low | numeric parse success in [50%, 95%) of non-null values |
| Missing values | discount_rate | 562 | low | null count / total rows |
| Outlier candidates | discount_rate | 33 | low | Tukey 1.5×IQR; at least four finite observations |
| High-cardinality column | customer_note | 33191 | informational | distinct >= 50 and distinct/non-null >= 0.90 |
| Constant column | constant_source | 33191 | informational | distinct non-null values <= 1 |
| Duplicate rows | None | 191 | low | DataFrame.duplicated across all columns; keep first |
| Duplicate column name | region | 0 | informational | exact duplicate source header comparison |

## Cleaning history

No approved cleaning operations are recorded for this version.

## Selected analysis: Dataset profile and missingness

### Column profile

| # | Column | Type | Non-missing | Missing | Distinct |
|---:|---|---|---:|---:|---:|
| 0 | record_id | object | 33,191 | 0 | 33,000 |
| 1 | customer_id | object | 31,239 | 1,952 | 17,781 |
| 2 | order_date | object | 32,863 | 328 | 1,096 |
| 3 | region | object | 32,420 | 771 | 8 |
| 4 | region.1 | object | 33,191 | 0 | 11 |
| 5 | channel | object | 33,191 | 0 | 4 |
| 6 | product | object | 33,191 | 0 | 5 |
| 7 | quantity | object | 33,191 | 0 | 21 |
| 8 | unit_price | float64 | 33,191 | 0 | 17,831 |
| 9 | revenue | object | 32,047 | 1,144 | 26,417 |
| 10 | discount_rate | float64 | 32,629 | 562 | 202 |
| 11 | customer_note | object | 33,191 | 0 | 33,000 |
| 12 | constant_source | object | 33,191 | 0 | 1 |
| 13 | status | object | 33,191 | 0 | 3 |

### Missingness

| # | Column | Missing | Denominator | Percent |
|---:|---|---:|---:|---:|
| 1 | customer_id | 1,952 | 33,191 | 5.9% |
| 2 | order_date | 328 | 33,191 | 1.0% |
| 3 | region | 771 | 33,191 | 2.3% |
| 9 | revenue | 1,144 | 33,191 | 3.4% |
| 10 | discount_rate | 562 | 33,191 | 1.7% |

## Deterministic insights

### Blank values in customer_id

1,952 of 33,191 rows (5.9%) are blank in customer_id.

- **Columns:** 1: customer_id
- **Evidence:** {"denominator_rows": 33191, "missing_count": 1952, "missing_share": 0.05881112349733361}
- **Method:** null count divided by total dataset rows
- **Rule:** At least one missing value; highest two column shares
- **Limitations:** Missing values may be expected. The percentage uses all dataset rows.

### Blank values in revenue

1,144 of 33,191 rows (3.4%) are blank in revenue.

- **Columns:** 9: revenue
- **Evidence:** {"denominator_rows": 33191, "missing_count": 1144, "missing_share": 0.03446717483655208}
- **Method:** null count divided by total dataset rows
- **Rule:** At least one missing value; highest two column shares
- **Limitations:** Missing values may be expected. The percentage uses all dataset rows.

### Values outside the usual range in discount_rate

33 values (0.1% of all rows) fall outside the usual range for discount_rate.

- **Columns:** 10: discount_rate
- **Evidence:** {"candidate_count": 33, "candidate_share": 0.0009942454279774637, "denominator_rows": 33191, "finite_observation_count": 32629}
- **Method:** Tukey 1.5×IQR fences, calculated from finite numeric values
- **Rule:** At least four finite values and one or more fence candidates
- **Limitations:** These are review candidates. Extreme values may be valid and must not be removed without context. Share is divided by all dataset rows.

### Most rows in constant_source share one category

33,191 of 33,191 non-blank rows (100.0%) in constant_source are labeled “constant”.

- **Columns:** 12: constant_source
- **Evidence:** {"denominator_non_missing": 33191, "leading_category": "constant", "leading_category_count": 33191, "leading_category_share": 1.0}
- **Method:** leading category count divided by non-missing values
- **Rule:** At least 20 non-missing values and leading share at least 80%
- **Limitations:** This is a descriptive pattern, not a data defect. The denominator excludes missing values.


## Limitations

- Profiles, quality findings, and insights are rule-based summaries; they do not establish causes or business meaning.
- Missingness percentages use the denominator documented by each result; empty or unsuitable analyses may have no result.
- Cleaning history applies only to the current working version. The uploaded original remains unchanged.
- Dataset and report content are generated in the active app session. Hosting infrastructure may have its own transient retention behavior.
