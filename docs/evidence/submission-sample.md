# InsightIQ session report

## Overview

- **File:** insightiq\_sample.csv
- **Worksheet:** Not applicable
- **Dataset version:** Uploaded original
- **Working revision:** 0
- **Dimensions:** 33,191 rows × 14 columns
- **In-memory dataframe size:** 24,650,918 bytes

## Data quality

- **Heuristic score:** 98.7
- **Interpretation:** Heuristic diagnostic only; not a universal measure or cross-dataset ranking.

| Component | Score | Effective weight |
|---|---:|---:|
| Completeness | 99.0 | 35.0% |
| Row Uniqueness | 99.4 | 20.0% |
| Type Parse Integrity | 95.9 | 20.0% |
| Category Consistency | 100.0 | 10.0% |
| Outlier Share | 100.0 | 15.0% |

| Issue | Column | Affected | Total rows | Severity | Method |
|---|---|---:|---:|---|---|
| High-cardinality column | record\_id | 33191 | 33191 | informational | distinct &gt;= 50 and distinct/non-null &gt;= 0.90 |
| Missing values | customer\_id | 1952 | 33191 | low | null count / total rows |
| Missing values | order\_date | 328 | 33191 | low | null count / total rows |
| Possible mixed date values | order\_date | 1729 | 33191 | low | date parse success in \[50%, 95%) of non-null values |
| Missing values | region | 771 | 33191 | low | null count / total rows |
| Category spelling variants | region | 32420 | 33191 | high | Unicode NFKC + trim + casefold grouping |
| Category spelling variants | region.1 | 33191 | 33191 | high | Unicode NFKC + trim + casefold grouping |
| Possible mixed numeric types | quantity | 2553 | 33191 | low | numeric parse success in \[50%, 95%) of non-null values |
| Missing values | revenue | 1144 | 33191 | low | null count / total rows |
| Possible mixed numeric types | revenue | 2463 | 33191 | low | numeric parse success in \[50%, 95%) of non-null values |
| Missing values | discount\_rate | 562 | 33191 | low | null count / total rows |
| Outlier candidates | discount\_rate | 33 | 33191 | low | Tukey 1.5×IQR; at least four finite observations |
| High-cardinality column | customer\_note | 33191 | 33191 | informational | distinct &gt;= 50 and distinct/non-null &gt;= 0.90 |
| Constant column | constant\_source | 33191 | 33191 | informational | distinct non-null values &lt;= 1 |
| Duplicate rows | None | 191 | 33191 | low | DataFrame.duplicated across all columns; keep first |
| Duplicate column name | region | 0 | 33191 | informational | exact duplicate source header comparison |

## Cleaning history

No approved cleaning operations are recorded for this version.

## Selected analysis: Dataset profile and missingness

### Column profile

| # | Column | Type | Non-missing | Missing | Distinct |
|---:|---|---|---:|---:|---:|
| 0 | record\_id | object | 33,191 | 0 | 33,000 |
| 1 | customer\_id | object | 31,239 | 1,952 | 17,781 |
| 2 | order\_date | object | 32,863 | 328 | 1,096 |
| 3 | region | object | 32,420 | 771 | 8 |
| 4 | region.1 | object | 33,191 | 0 | 11 |
| 5 | channel | object | 33,191 | 0 | 4 |
| 6 | product | object | 33,191 | 0 | 5 |
| 7 | quantity | object | 33,191 | 0 | 21 |
| 8 | unit\_price | float64 | 33,191 | 0 | 17,831 |
| 9 | revenue | object | 32,047 | 1,144 | 26,417 |
| 10 | discount\_rate | float64 | 32,629 | 562 | 202 |
| 11 | customer\_note | object | 33,191 | 0 | 33,000 |
| 12 | constant\_source | object | 33,191 | 0 | 1 |
| 13 | status | object | 33,191 | 0 | 3 |

### Missingness

| # | Column | Missing | Denominator | Percent |
|---:|---|---:|---:|---:|
| 1 | customer\_id | 1,952 | 33,191 | 5.9% |
| 2 | order\_date | 328 | 33,191 | 1.0% |
| 3 | region | 771 | 33,191 | 2.3% |
| 9 | revenue | 1,144 | 33,191 | 3.4% |
| 10 | discount\_rate | 562 | 33,191 | 1.7% |

## Deterministic insights

### Blank values in customer\_id

1,952 of 33,191 rows (5.9%) are blank in customer\_id.

- **Columns:** 1: customer\_id
- **Evidence:** {"denominator\_rows": 33191, "missing\_count": 1952, "missing\_share": 0.05881112349733361}
- **Method:** null count divided by total dataset rows
- **Rule:** At least one missing value; highest two column shares
- **Limitations:** Missing values may be expected. The percentage uses all dataset rows.

### Blank values in revenue

1,144 of 33,191 rows (3.4%) are blank in revenue.

- **Columns:** 9: revenue
- **Evidence:** {"denominator\_rows": 33191, "missing\_count": 1144, "missing\_share": 0.03446717483655208}
- **Method:** null count divided by total dataset rows
- **Rule:** At least one missing value; highest two column shares
- **Limitations:** Missing values may be expected. The percentage uses all dataset rows.

### Values outside the usual range in discount\_rate

33 values (0.1% of all rows) fall outside the usual range for discount\_rate.

- **Columns:** 10: discount\_rate
- **Evidence:** {"candidate\_count": 33, "candidate\_share": 0.0009942454279774637, "denominator\_rows": 33191, "finite\_observation\_count": 32629}
- **Method:** Tukey 1.5×IQR fences, calculated from finite numeric values
- **Rule:** At least four finite values and one or more fence candidates
- **Limitations:** These are review candidates. Extreme values may be valid and must not be removed without context. Share is divided by all dataset rows.

### Most rows in constant\_source share one category

33,191 of 33,191 non-blank rows (100.0%) in constant\_source are labeled “constant”.

- **Columns:** 12: constant\_source
- **Evidence:** {"denominator\_non\_missing": 33191, "leading\_category": "constant", "leading\_category\_count": 33191, "leading\_category\_share": 1.0}
- **Method:** leading category count divided by non-missing values
- **Rule:** At least 20 non-missing values and leading share at least 80%
- **Limitations:** This is a descriptive pattern, not a data defect. The denominator excludes missing values.


## Limitations

- Profiles, quality findings, and insights are rule-based summaries; they do not establish causes or business meaning.
- Missingness percentages use the denominator documented by each result; empty or unsuitable analyses may have no result.
- Cleaning history applies only to the current working version. The uploaded original remains unchanged.
- Dataset and report content are generated in the active app session. Hosting infrastructure may have its own transient retention behavior.
