"""Pure cleaning previews; callers decide whether to apply the result."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from insightiq.dates import parse_dates


class CleaningError(ValueError):
    """Raised when a proposed cleaning operation cannot be prepared."""


def cleaned_csv_bytes(frame: pd.DataFrame) -> bytes:
    """Serialize a working frame without adding an index column."""
    return frame.to_csv(index=False).encode("utf-8")


@dataclass(frozen=True)
class CleaningPreview:
    """Result of a proposed operation, not yet applied to the session frame."""

    dataframe: pd.DataFrame
    operation: dict[str, Any]
    rows_before: int
    rows_after: int
    missing_before: int
    missing_after: int
    changed_cells: int


@dataclass(frozen=True)
class CleaningPlanPreview:
    """Sequential preview of multiple operations on an isolated frame."""

    dataframe: pd.DataFrame
    operations: list[dict[str, Any]]
    rows_before: int
    rows_after: int
    missing_before: int
    missing_after: int
    changed_cells: int


def preview_plan(frame: pd.DataFrame, steps: list[dict[str, Any]]) -> CleaningPlanPreview:
    """Prepare a sequence of operations without mutating the supplied frame."""
    if not steps:
        raise CleaningError("Select at least one recommended operation.")
    result = frame.copy(deep=True)
    operations: list[dict[str, Any]] = []
    changed_cells = 0
    for step in steps:
        preview = preview_operation(result, **step)
        result = preview.dataframe
        operations.append(preview.operation)
        changed_cells += preview.changed_cells
    return CleaningPlanPreview(
        dataframe=result,
        operations=operations,
        rows_before=len(frame),
        rows_after=len(result),
        missing_before=int(frame.isna().sum().sum()),
        missing_after=int(result.isna().sum().sum()),
        changed_cells=changed_cells,
    )


def _column(frame: pd.DataFrame, position: int) -> pd.Series:
    if position < 0 or position >= len(frame.columns):
        raise CleaningError("Selected column is no longer available.")
    return frame.iloc[:, position]


def preview_operation(
    frame: pd.DataFrame,
    action: str,
    *,
    column_position: int | None = None,
    strategy: str | None = None,
    value: Any = None,
    source_value: Any = None,
    target_value: Any = None,
) -> CleaningPreview:
    """Build a new candidate frame without changing the input."""
    result = frame.copy(deep=True)
    missing_before = int(frame.isna().sum().sum())
    changed_cells = 0
    operation: dict[str, Any] = {"action": action}

    if action == "remove_duplicates":
        result = frame.drop_duplicates(keep="first").copy(deep=True)
        operation["removed_rows"] = len(frame) - len(result)
        if not operation["removed_rows"]:
            raise CleaningError("No exact duplicate rows were found to remove.")
        changed_cells = int(operation["removed_rows"])
        operation["rationale"] = "Exact repeated rows can inflate counts and summaries."
    elif action == "fill_missing":
        if column_position is None:
            raise CleaningError("Choose a column for missing-value handling.")
        series = _column(frame, column_position)
        missing = int(series.isna().sum())
        if not missing:
            raise CleaningError("The selected column has no missing values to fill.")
        if strategy == "mean":
            if series.dropna().empty:
                raise CleaningError(
                    "No finite non-missing values are available for this fill strategy."
                )
            if not pd.api.types.is_numeric_dtype(series.dtype):
                raise CleaningError("Mean fill is available only for numeric columns.")
            fill_value = series.mean()
        elif strategy == "median":
            if series.dropna().empty:
                raise CleaningError(
                    "No finite non-missing values are available for this fill strategy."
                )
            if not pd.api.types.is_numeric_dtype(series.dtype):
                raise CleaningError("Median fill is available only for numeric columns.")
            fill_value = series.median()
        elif strategy == "mode":
            modes = series.mode(dropna=True)
            if modes.empty:
                raise CleaningError(
                    "Cannot use mode because the selected column has no non-missing values."
                )
            fill_value = modes.iloc[0]
        elif strategy == "constant":
            if value is None:
                raise CleaningError("Enter a replacement value for constant fill.")
            fill_value = value
        else:
            raise CleaningError("Choose mean, median, mode, or a constant fill strategy.")
        if strategy in {"mean", "median"} and (pd.isna(fill_value) or not np.isfinite(fill_value)):
            raise CleaningError(
                "No finite non-missing values are available for this fill strategy."
            )
        updated = (
            series.astype("object").fillna(fill_value)
            if strategy == "constant"
            else series.fillna(fill_value)
        )
        result.isetitem(column_position, updated)
        operation.update({"column": str(frame.columns[column_position]), "strategy": strategy})
        operation["rationale"] = (
            "Fill missing cells in this selected column using the chosen strategy."
        )
        if strategy == "constant":
            operation["value"] = value
        else:
            operation["fill_value"] = fill_value
        changed_cells = missing
    elif action in {"parse_numeric", "parse_datetime"}:
        if column_position is None:
            raise CleaningError("Choose a column to parse.")
        series = _column(frame, column_position)
        if series.notna().sum() == 0:
            raise CleaningError("The selected column has no non-missing values to parse.")
        if action == "parse_numeric":
            updated = pd.to_numeric(series, errors="coerce")
            label = "parse numeric"
        else:
            updated = parse_dates(series)
            label = "parse datetime"
        if series.notna().sum() and updated.notna().sum() == 0:
            raise CleaningError("No non-missing values could be parsed; no change was prepared.")
        # Count conversions even when the displayed text stays the same.
        changed_cells = int(
            (series.notna() & (updated.isna() | series.ne(updated).fillna(False))).sum()
        )
        result.isetitem(column_position, updated)
        operation.update({"action": label, "column": str(frame.columns[column_position])})
        operation["values_coerced_to_missing"] = int(series.notna().sum() - updated.notna().sum())
        operation["rationale"] = (
            "Convert this selected column to a consistent type; "
            "values that fail parsing become missing."
        )
    elif action == "map_category":
        if column_position is None:
            raise CleaningError("Choose a category column.")
        series = _column(frame, column_position)
        if source_value is None or target_value is None:
            raise CleaningError("Choose a source value and enter a replacement value.")
        text_series = series.astype("string")
        if source_value not in set(text_series.dropna().unique()):
            raise CleaningError("The selected source category no longer exists.")
        if source_value == target_value:
            raise CleaningError("Choose a replacement value different from the source category.")
        matches = text_series.eq(source_value).fillna(False)
        updated = series.astype(object).mask(matches, target_value)
        changed_cells = int(matches.sum())
        result.isetitem(column_position, updated)
        operation.update(
            {
                "column": str(frame.columns[column_position]),
                "source_value": source_value,
                "target_value": target_value,
                "rationale": "Apply the user-selected category mapping to matching values.",
            }
        )
    else:
        raise CleaningError("Unsupported cleaning operation.")

    return CleaningPreview(
        dataframe=result,
        operation=operation,
        rows_before=len(frame),
        rows_after=len(result),
        missing_before=missing_before,
        missing_after=int(result.isna().sum().sum()),
        changed_cells=changed_cells,
    )
