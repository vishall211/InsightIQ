"""Column-oriented profile summaries for one in-memory dataframe."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _safe_value(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(value).isoformat()
    if isinstance(value, np.generic):
        return value.item()
    return value


def _date_candidate(series: pd.Series) -> pd.Series | None:
    if pd.api.types.is_datetime64_any_dtype(series.dtype):
        return pd.to_datetime(series, errors="coerce")
    if not (
        pd.api.types.is_object_dtype(series.dtype) or pd.api.types.is_string_dtype(series.dtype)
    ):
        return None
    non_null = series.dropna()
    if non_null.empty:
        return None
    parsed = pd.to_datetime(non_null, errors="coerce", format="mixed", utc=True)
    if parsed.notna().sum() / len(non_null) >= 0.50:
        return pd.to_datetime(series, errors="coerce", format="mixed", utc=True)
    return None


def profile_dataframe(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Return deterministic summaries, preserving duplicate column positions."""
    profiles: list[dict[str, Any]] = []
    row_count = len(frame)
    for position, name in enumerate(frame.columns):
        series = frame.iloc[:, position]
        non_null = series.dropna()
        distinct = int(non_null.nunique(dropna=True))
        base: dict[str, Any] = {
            "position": position,
            "column": str(name),
            "dtype": str(series.dtype),
            "rows": row_count,
            "non_null": int(series.notna().sum()),
            "missing": int(series.isna().sum()),
            "missing_pct": (float(series.isna().mean() * 100) if row_count else None),
            "distinct": distinct,
            "kind": "categorical",
        }
        if pd.api.types.is_bool_dtype(series.dtype):
            base["kind"] = "categorical"
            counts = non_null.value_counts(dropna=True).head(10)
            base["top_values"] = [
                {"value": _safe_value(k), "count": int(v)} for k, v in counts.items()
            ]
        elif pd.api.types.is_numeric_dtype(series.dtype):
            numeric = pd.to_numeric(series, errors="coerce")
            finite = numeric[np.isfinite(numeric)]
            base.update(
                {
                    "kind": "numeric",
                    "mean": _safe_value(finite.mean()),
                    "median": _safe_value(finite.median()),
                    "std": _safe_value(finite.std()),
                    "min": _safe_value(finite.min()),
                    "q1": _safe_value(finite.quantile(0.25)),
                    "q3": _safe_value(finite.quantile(0.75)),
                    "max": _safe_value(finite.max()),
                }
            )
        else:
            dates = _date_candidate(series)
            if dates is not None:
                valid_dates = dates.dropna()
                base.update(
                    {
                        "kind": "date",
                        "parseable": int(dates.notna().sum()),
                        "invalid_date": int(len(non_null) - dates.notna().sum()),
                        "earliest": _safe_value(valid_dates.min()),
                        "latest": _safe_value(valid_dates.max()),
                    }
                )
            counts = non_null.value_counts(dropna=True).head(10)
            base["top_values"] = [
                {"value": _safe_value(k), "count": int(v)} for k, v in counts.items()
            ]
            threshold = max(1, int(np.ceil(len(non_null) * 0.01)))
            base["rare_values"] = [
                {"value": _safe_value(k), "count": int(v)}
                for k, v in non_null.value_counts(dropna=True).items()
                if v <= threshold
            ][:20]
        profiles.append(base)
    return profiles


def column_series(frame: pd.DataFrame, profile: dict[str, Any]) -> pd.Series:
    """Resolve a profile's column by position, safe with duplicate labels."""
    return frame.iloc[:, int(profile["position"])]
