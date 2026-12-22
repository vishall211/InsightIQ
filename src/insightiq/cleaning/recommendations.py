"""Rule-based cleaning suggestions derived from deterministic quality checks."""

from __future__ import annotations

import unicodedata
from collections import defaultdict
from typing import Any

import pandas as pd

from insightiq.cleaning.engine import CleaningError, preview_operation
from insightiq.quality.engine import investigate_quality


def _category_key(value: str) -> str:
    return unicodedata.normalize("NFKC", value).strip().casefold()


def build_recommendations(
    frame: pd.DataFrame, quality: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Prepare safe, explicit operations and review-only notes from current data."""
    quality = quality if quality is not None else investigate_quality(frame)
    suggestions: list[dict[str, Any]] = []
    review_notes: list[dict[str, str]] = []
    steps: list[dict[str, Any]] = []

    duplicate_finding = next(
        (finding for finding in quality["findings"] if finding["issue"] == "Duplicate rows"),
        None,
    )
    if duplicate_finding:
        step = {"action": "remove_duplicates"}
        steps.append(step)
        suggestions.append(
            {
                "id": "remove_duplicates",
                "label": "Remove exact duplicate rows",
                "reason": duplicate_finding["explanation"],
                "affected_rows": duplicate_finding["affected_rows"],
                "step": step,
            }
        )

    profiles = quality["profiles"]
    working = frame.copy(deep=True)
    if steps:
        working = preview_operation(working, **steps[0]).dataframe

    parse_actions = {
        "Possible mixed numeric types": "parse_numeric",
        "Possible mixed date values": "parse_datetime",
    }
    for issue, action in parse_actions.items():
        for finding in quality["findings"]:
            if finding["issue"] != issue:
                continue
            for profile in profiles:
                if profile["column"] != finding["column"]:
                    continue
                step = {"action": action, "column_position": profile["position"]}
                try:
                    preview = preview_operation(working, **step)
                except CleaningError:
                    continue
                working = preview.dataframe
                steps.append(step)
                suggestions.append(
                    {
                        "id": f"{action}:{profile['position']}",
                        "label": (
                            f"Parse {profile['column']} as "
                            f"{'number' if action == 'parse_numeric' else 'date'}"
                        ),
                        "reason": finding["explanation"],
                        "affected_rows": preview.operation["values_coerced_to_missing"],
                        "step": step,
                    }
                )
                break

    # Propose only user-reviewable category mappings. Choose the most frequent
    # spelling as the target; ties resolve by normalized lexical order.
    for profile in profiles:
        position = int(profile["position"])
        series = working.iloc[:, position]
        if not (
            pd.api.types.is_object_dtype(series.dtype)
            or pd.api.types.is_string_dtype(series.dtype)
            or isinstance(series.dtype, pd.CategoricalDtype)
        ):
            continue
        grouped: dict[str, dict[str, int]] = defaultdict(dict)
        counts = series.dropna().astype("string").value_counts()
        for value, count in counts.items():
            grouped[_category_key(str(value))][str(value)] = int(count)
        for variants in grouped.values():
            if len(variants) < 2:
                continue
            target = sorted(
                variants, key=lambda value: (-variants[value], value.casefold(), value)
            )[0]
            for source in sorted(value for value in variants if value != target):
                step = {
                    "action": "map_category",
                    "column_position": position,
                    "source_value": source,
                    "target_value": target,
                }
                preview = preview_operation(working, **step)
                working = preview.dataframe
                steps.append(step)
                suggestions.append(
                    {
                        "id": f"map_category:{position}:{source}",
                        "label": f"Map {profile['column']} value {source!r} to {target!r}",
                        "reason": (
                            "These values differ only by Unicode normalization, spaces, "
                            "or letter case."
                        ),
                        "affected_rows": preview.changed_cells,
                        "step": step,
                    }
                )

    # Normalizing category spellings can make formerly distinct rows exact
    # duplicates. Detect those only after the mappings have been simulated.
    if int(working.duplicated(keep="first").sum()):
        step = {"action": "remove_duplicates"}
        preview = preview_operation(working, **step)
        working = preview.dataframe
        steps.append(step)
        suggestions.append(
            {
                "id": "remove_duplicates_after_normalization",
                "label": "Remove exact duplicates created by category standardization",
                "reason": (
                    f"Category standardization creates {preview.operation['removed_rows']} "
                    "exact duplicate rows in the proposed working copy."
                ),
                "affected_rows": preview.operation["removed_rows"],
                "step": step,
            }
        )

    # Fill remaining missing values after parsing and category standardization.
    for profile in profiles:
        position = int(profile["position"])
        series = working.iloc[:, position]
        missing = int(series.isna().sum())
        if not missing:
            continue
        share = missing / max(1, len(series))
        if share > 0.50:
            review_notes.append(
                {
                    "column": str(profile["column"]),
                    "reason": f"{share:.0%} missing; automatic fill is withheld for manual review.",
                }
            )
            continue
        if pd.api.types.is_numeric_dtype(series.dtype):
            strategy = "median"
        elif isinstance(series.dtype, pd.DatetimeTZDtype) or pd.api.types.is_datetime64_any_dtype(
            series.dtype
        ):
            strategy = "mode"
        elif (
            pd.api.types.is_object_dtype(series.dtype) or pd.api.types.is_string_dtype(series.dtype)
        ) and series.dropna().nunique() <= 20:
            strategy = "mode"
        else:
            review_notes.append(
                {
                    "column": str(profile["column"]),
                    "reason": (
                        "The column is not a low-cardinality field with a safe default fill; "
                        "review it manually."
                    ),
                }
            )
            continue
        if series.dropna().empty:
            review_notes.append(
                {
                    "column": str(profile["column"]),
                    "reason": "No observed value is available to fill from.",
                }
            )
            continue
        step = {"action": "fill_missing", "column_position": position, "strategy": strategy}
        try:
            preview = preview_operation(working, **step)
        except CleaningError as exc:
            review_notes.append({"column": str(profile["column"]), "reason": str(exc)})
            continue
        working = preview.dataframe
        steps.append(step)
        suggestions.append(
            {
                "id": f"fill_missing:{position}",
                "label": f"Fill missing {profile['column']} values with {strategy}",
                "reason": f"Fill {missing} missing cells using the {strategy} of observed values.",
                "affected_rows": missing,
                "step": step,
            }
        )

    for finding in quality["findings"]:
        if finding["issue"] == "Outlier candidates":
            review_notes.append(
                {
                    "column": str(finding["column"]),
                    "reason": (
                        "Outlier candidates need context; automated cleaning will not remove them."
                    ),
                }
            )

    return {"suggestions": suggestions, "review_notes": review_notes}
