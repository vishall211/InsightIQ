"""Pure, deterministic analysis summaries for tabular data."""

from __future__ import annotations

from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd


class AnalysisError(ValueError):
    """Raised when an analysis request is unsuitable for the selected data."""


def _series(frame: pd.DataFrame, position: int) -> pd.Series:
    if position < 0 or position >= len(frame.columns):
        raise AnalysisError("Selected column is no longer available.")
    return frame.iloc[:, position]


def _finite_numeric(series: pd.Series) -> tuple[pd.Series, int]:
    numeric = pd.to_numeric(series, errors="coerce")
    finite_mask = numeric.notna() & np.isfinite(numeric)
    excluded = int(len(series) - finite_mask.sum())
    return numeric[finite_mask].astype("float64"), excluded


def numeric_summary(frame: pd.DataFrame, position: int) -> dict[str, Any]:
    """Summarize finite numeric values; return null statistics when none exist."""
    series = _series(frame, position)
    is_all_missing = series.empty or series.isna().all()
    if (
        not is_all_missing
        and not pd.api.types.is_numeric_dtype(series.dtype)
        or pd.api.types.is_bool_dtype(series.dtype)
    ):
        raise AnalysisError("Choose a numeric column for numeric summaries.")
    values, excluded = _finite_numeric(series)
    return {
        "position": position,
        "column": str(frame.columns[position]),
        "valid_count": int(len(values)),
        "missing_count": int(series.isna().sum()),
        "non_finite_count": int((series.notna().sum()) - values.notna().sum()),
        "excluded_count": excluded,
        "mean": float(values.mean()) if len(values) else None,
        "median": float(values.median()) if len(values) else None,
        "std_sample": float(values.std(ddof=1)) if len(values) > 1 else None,
        "min": float(values.min()) if len(values) else None,
        "q1": float(values.quantile(0.25)) if len(values) else None,
        "q3": float(values.quantile(0.75)) if len(values) else None,
        "max": float(values.max()) if len(values) else None,
    }


def missingness_summary(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Return per-position missing counts and row-denominated percentages."""
    rows = len(frame)
    results = []
    for position, name in enumerate(frame.columns):
        missing = int(frame.iloc[:, position].isna().sum())
        results.append(
            {
                "position": position,
                "column": str(name),
                "missing_count": missing,
                "denominator_rows": rows,
                "missing_pct": (100 * missing / rows) if rows else None,
            }
        )
    return results


def numeric_correlations(frame: pd.DataFrame, positions: list[int]) -> list[dict[str, Any]]:
    """Return Pearson correlations for pairs with >=3 paired finite observations."""
    if len(set(positions)) != len(positions):
        raise AnalysisError("Select each numeric column only once.")
    columns = []
    for position in positions:
        series = _series(frame, position)
        if not pd.api.types.is_numeric_dtype(series.dtype) or pd.api.types.is_bool_dtype(
            series.dtype
        ):
            raise AnalysisError("Correlation requires numeric columns.")
        columns.append((position, str(frame.columns[position]), _finite_numeric(series)[0]))
    results = []
    for left, right in combinations(columns, 2):
        paired = pd.concat([left[2].rename("left"), right[2].rename("right")], axis=1).dropna()
        has_variation = (
            len(paired) >= 3 and paired["left"].nunique() > 1 and paired["right"].nunique() > 1
        )
        value = float(paired["left"].corr(paired["right"])) if has_variation else None
        results.append(
            {
                "left_position": left[0],
                "left_column": left[1],
                "right_position": right[0],
                "right_column": right[1],
                "paired_count": int(len(paired)),
                "pearson_r": value if value is not None and np.isfinite(value) else None,
                "method": "Pearson correlation; descriptive association only",
            }
        )
    return results


def category_summary(
    frame: pd.DataFrame,
    category_position: int,
    numeric_position: int | None = None,
    *,
    limit: int = 20,
) -> dict[str, Any]:
    """Summarize category counts and optional numeric mean/median by category."""
    category = _series(frame, category_position)
    if not (
        pd.api.types.is_object_dtype(category.dtype)
        or pd.api.types.is_string_dtype(category.dtype)
        or pd.api.types.is_bool_dtype(category.dtype)
        or isinstance(category.dtype, pd.CategoricalDtype)
    ):
        raise AnalysisError("Choose a categorical column for category comparisons.")
    counts = category.dropna().value_counts(dropna=True)
    selected = list(counts.index[:limit])
    records: list[dict[str, Any]] = []
    metric: pd.Series | None = None
    if numeric_position is not None:
        metric_raw = _series(frame, numeric_position)
        if not pd.api.types.is_numeric_dtype(metric_raw.dtype) or pd.api.types.is_bool_dtype(
            metric_raw.dtype
        ):
            raise AnalysisError("Choose a numeric comparison column.")
        metric, _ = _finite_numeric(metric_raw)
    for value in selected:
        mask = category.eq(value).fillna(False)
        values = metric[mask & metric.notna()] if metric is not None else pd.Series(dtype=float)
        records.append(
            {
                "category": str(value),
                "count": int(counts[value]),
                "metric_count": int(len(values)),
                "mean": float(values.mean()) if len(values) else None,
                "median": float(values.median()) if len(values) else None,
            }
        )
    other_count = int(counts.iloc[limit:].sum())
    return {
        "category_position": category_position,
        "category_column": str(frame.columns[category_position]),
        "numeric_position": numeric_position,
        "numeric_column": str(frame.columns[numeric_position])
        if numeric_position is not None
        else None,
        "missing_category_count": int(category.isna().sum()),
        "other_category_count": other_count,
        "records": records,
    }


def monthly_trend(
    frame: pd.DataFrame, date_position: int, numeric_position: int | None = None
) -> dict[str, Any]:
    """Aggregate valid dates by UTC calendar month as row count or numeric mean."""
    source_dates = _series(frame, date_position)
    dates = pd.to_datetime(source_dates, errors="coerce", format="mixed", utc=True)
    numeric: pd.Series | None = None
    if numeric_position is not None:
        raw_numeric = _series(frame, numeric_position)
        if not pd.api.types.is_numeric_dtype(raw_numeric.dtype) or pd.api.types.is_bool_dtype(
            raw_numeric.dtype
        ):
            raise AnalysisError("Choose a numeric trend column.")
        numeric, _ = _finite_numeric(raw_numeric)
    valid = dates.notna()
    if numeric is not None:
        valid &= numeric.notna()
    months = dates[valid].dt.tz_convert(None).dt.to_period("M").dt.to_timestamp()
    if numeric is None:
        grouped = months.value_counts().sort_index()
    else:
        grouped = numeric[valid].groupby(months).mean().sort_index()
    return {
        "date_position": date_position,
        "date_column": str(frame.columns[date_position]),
        "numeric_position": numeric_position,
        "numeric_column": str(frame.columns[numeric_position])
        if numeric_position is not None
        else None,
        "aggregation": "mean" if numeric_position is not None else "row_count",
        "valid_date_count": int(dates.notna().sum()),
        "excluded_count": int(len(frame) - valid.sum()),
        "records": [
            {"month": pd.Timestamp(key).isoformat(), "value": float(value)}
            for key, value in grouped.items()
        ],
    }
