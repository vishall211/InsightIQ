"""Pure, deterministic analysis summaries for tabular data."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from insightiq.dates import parse_dates


class AnalysisError(ValueError):
    """Raised when an analysis request is unsuitable for the selected data."""


CORRELATION_COLUMN_BLOCK_SIZE = 32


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


def numeric_correlations(
    frame: pd.DataFrame,
    positions: list[int],
    *,
    min_pairs: int = 3,
    min_abs_correlation: float | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Return Pearson correlations using vectorized pairwise finite-value math.

    Optional thresholds and a result limit let discovery callers avoid building
    a result record for every pair. The default preserves the public all-pairs
    behavior used by the manual comparison view.
    """
    if len(set(positions)) != len(positions):
        raise AnalysisError("Select each numeric column only once.")
    if min_pairs < 2:
        raise AnalysisError("Correlation requires at least two paired values.")
    if min_abs_correlation is not None and not 0 <= min_abs_correlation <= 1:
        raise AnalysisError("Minimum absolute correlation must be between zero and one.")
    if limit is not None and limit < 1:
        raise AnalysisError("Correlation result limit must be at least one.")

    columns: list[tuple[int, str]] = []
    arrays: list[np.ndarray] = []
    for position in positions:
        series = _series(frame, position)
        if not pd.api.types.is_numeric_dtype(series.dtype) or pd.api.types.is_bool_dtype(
            series.dtype
        ):
            raise AnalysisError("Correlation requires numeric columns.")
        columns.append((position, str(frame.columns[position])))
        arrays.append(
            pd.to_numeric(series, errors="coerce").to_numpy(dtype="float64", na_value=np.nan)
        )

    if len(columns) < 2:
        return []
    matrix = np.column_stack(arrays)
    valid = np.isfinite(matrix)
    # Subtract a midpoint before scaling so large offsets do not erase variation.
    # Halving each bound first also accommodates opposite float extremes.
    if len(matrix):
        low = np.min(matrix, axis=0, where=valid, initial=np.inf)
        high = np.max(matrix, axis=0, where=valid, initial=-np.inf)
        observed = np.isfinite(low)
        midpoint = np.zeros(len(columns))
        midpoint[observed] = low[observed] / 2 + high[observed] / 2
        matrix -= midpoint
    frame_positions = np.fromiter((item[0] for item in columns), dtype="int64")
    scales = (
        np.max(np.where(valid, np.abs(matrix), 0.0), axis=0)
        if len(matrix)
        else np.ones(len(columns), dtype="float64")
    )
    scales[scales == 0] = 1.0
    normalized = np.where(valid, matrix / scales, 0.0)
    valid_float = valid.astype("float64")
    sum_squares = normalized**2

    results = []
    for block_start in range(0, len(columns), CORRELATION_COLUMN_BLOCK_SIZE):
        block_end = min(block_start + CORRELATION_COLUMN_BLOCK_SIZE, len(columns))
        values_left = normalized[:, block_start:block_end]
        valid_left = valid_float[:, block_start:block_end]
        squares_left = sum_squares[:, block_start:block_end]
        counts = valid_left.T @ valid_float
        sum_left = values_left.T @ valid_float
        sum_right = valid_left.T @ normalized
        sum_products = values_left.T @ normalized
        square_left = squares_left.T @ valid_float
        square_right = valid_left.T @ sum_squares

        if limit is not None and min_abs_correlation is not None:
            covariance = sum_products - (sum_left * sum_right) / np.maximum(counts, 1.0)
            variance_left = square_left - (sum_left**2) / np.maximum(counts, 1.0)
            variance_right = square_right - (sum_right**2) / np.maximum(counts, 1.0)
            left_tolerance = np.finfo("float64").eps * square_left
            right_tolerance = np.finfo("float64").eps * square_right
            valid_correlation = (
                (counts >= min_pairs)
                & (variance_left > left_tolerance)
                & (variance_right > right_tolerance)
            )
            denominator = np.sqrt(np.maximum(variance_left * variance_right, 0.0))
            correlations = np.divide(
                covariance,
                denominator,
                out=np.zeros_like(covariance),
                where=valid_correlation & (denominator > 0),
            )
            correlations = np.clip(correlations, -1.0, 1.0)
            left_indices = np.arange(block_start, block_end)[:, np.newaxis]
            right_indices = np.arange(len(columns))[np.newaxis, :]
            above_threshold = np.abs(correlations) >= min_abs_correlation
            near_threshold = np.isclose(
                np.abs(correlations), min_abs_correlation, rtol=1e-12, atol=1e-12
            )
            selected_rows, selected_columns = np.where(
                (right_indices > left_indices)
                & valid_correlation
                & (above_threshold | near_threshold)
            )
            strengths = np.abs(correlations[selected_rows, selected_columns])
            absolute_left_indices = selected_rows + block_start
            left_positions = frame_positions[absolute_left_indices]
            right_positions = frame_positions[selected_columns]
            order = np.lexsort((right_positions, left_positions, -strengths))
            for selected_index in order[:limit]:
                left_index = int(absolute_left_indices[selected_index])
                right_index = int(selected_columns[selected_index])
                left = columns[left_index]
                right = columns[right_index]
                results.append(
                    {
                        "left_position": left[0],
                        "left_column": left[1],
                        "right_position": right[0],
                        "right_column": right[1],
                        "paired_count": int(counts[left_index - block_start, right_index]),
                        "pearson_r": float(correlations[left_index - block_start, right_index]),
                        "method": "Pearson correlation; descriptive association only",
                    }
                )
            results.sort(
                key=lambda item: (
                    -abs(item["pearson_r"]),
                    item["left_position"],
                    item["right_position"],
                )
            )
            results = results[:limit]
            continue

        for left_index in range(block_start, block_end):
            local_left = left_index - block_start
            for right_index in range(left_index + 1, len(columns)):
                paired_count = int(counts[local_left, right_index])
                value: float | None = None
                if paired_count >= min_pairs:
                    covariance = (
                        sum_products[local_left, right_index]
                        - sum_left[local_left, right_index]
                        * sum_right[local_left, right_index]
                        / paired_count
                    )
                    variance_left = (
                        square_left[local_left, right_index]
                        - sum_left[local_left, right_index] ** 2 / paired_count
                    )
                    variance_right = (
                        square_right[local_left, right_index]
                        - sum_right[local_left, right_index] ** 2 / paired_count
                    )
                    left_tolerance = np.finfo("float64").eps * square_left[local_left, right_index]
                    right_tolerance = (
                        np.finfo("float64").eps * square_right[local_left, right_index]
                    )
                    if variance_left > left_tolerance and variance_right > right_tolerance:
                        correlation = covariance / np.sqrt(variance_left * variance_right)
                        if np.isfinite(correlation):
                            value = float(np.clip(correlation, -1.0, 1.0))

                if min_abs_correlation is not None:
                    if value is None or (
                        abs(value) < min_abs_correlation
                        and not np.isclose(abs(value), min_abs_correlation, rtol=1e-12, atol=1e-12)
                    ):
                        continue
                left = columns[left_index]
                right = columns[right_index]
                results.append(
                    {
                        "left_position": left[0],
                        "left_column": left[1],
                        "right_position": right[0],
                        "right_column": right[1],
                        "paired_count": paired_count,
                        "pearson_r": value,
                        "method": "Pearson correlation; descriptive association only",
                    }
                )
        if limit is not None and len(results) > limit:
            results.sort(
                key=lambda item: (
                    -(abs(item["pearson_r"]) if item["pearson_r"] is not None else -1.0),
                    item["left_position"],
                    item["right_position"],
                )
            )
            results = results[:limit]

    if limit is not None:
        results.sort(
            key=lambda item: (
                -(abs(item["pearson_r"]) if item["pearson_r"] is not None else -1.0),
                item["left_position"],
                item["right_position"],
            )
        )
        results = results[:limit]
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
    dates = parse_dates(source_dates)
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
    # A valid date can belong to a month whose first day is outside Timestamp bounds.
    months = dates[valid].dt.tz_convert(None).dt.to_period("M")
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
            {"month": f"{key}-01T00:00:00", "value": float(value)} for key, value in grouped.items()
        ],
    }
