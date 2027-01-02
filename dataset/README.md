# InsightIQ sample dataset

`insightiq_sample.csv` is synthetic test data. It contains no real customer or business records.

- Size: 5,520,560 bytes (about 5.3 MiB), below InsightIQ's 10 MiB upload cap.
- Data rows: 33,191. Columns after Pandas makes duplicate headers unique: 14.
- Includes missing values, 191 exact duplicate rows, repeated `region` source headers, inconsistent category spellings, malformed date and numeric values, a high-cardinality order identifier, a constant column, and numeric outlier candidates.
- Rebuild deterministically with `python dataset/generate_sample.py`.

This file is useful for exercising the upload, profiling, and quality report. Its injected defects are deliberate and should not be treated as representative real-world prevalence.

`insightiq_validation_sample.csv` is a second, compact synthetic fixture used for end-to-end release checks. It has 8 rows and 5 columns, one exact duplicate, a missing date, an invalid date, mixed numeric text, whitespace/category spelling variants, and hand-checkable region counts and monthly totals. It is deliberately small enough to inspect manually.
