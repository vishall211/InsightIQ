"""Quality findings and a documented weighted diagnostic score."""

from __future__ import annotations

import unicodedata
from collections import defaultdict
from typing import Any

import numpy as np
import pandas as pd

from insightiq.profiling.engine import column_series, profile_dataframe

SCORE_WEIGHTS = {
    "completeness": 0.35,
    "row_uniqueness": 0.20,
    "type_parse_integrity": 0.20,
    "category_consistency": 0.10,
    "outlier_share": 0.15,
}
HIGH_CARDINALITY_MIN_DISTINCT = 50
HIGH_CARDINALITY_MIN_SHARE = 0.90


def is_high_cardinality(profile: dict[str, Any]) -> bool:
    """Return whether a profile meets the identifier-like category rule."""
    non_null = int(profile["non_null"])
    return (
        int(profile["distinct"]) >= HIGH_CARDINALITY_MIN_DISTINCT
        and non_null > 0
        and int(profile["distinct"]) / non_null >= HIGH_CARDINALITY_MIN_SHARE
    )


def _severity(share_pct: float | None, descriptive: bool = False) -> str:
    if descriptive:
        return "informational"
    if share_pct is None:
        return "informational"
    if share_pct >= 50:
        return "high"
    if share_pct >= 10:
        return "medium"
    return "low"


def _finding(
    issue: str,
    column: str | None,
    affected: int,
    total: int,
    explanation: str,
    recommendation: str,
    method: str,
    *,
    descriptive: bool = False,
) -> dict[str, Any]:
    pct = (affected / total * 100) if total else None
    return {
        "issue": issue,
        "column": column,
        "affected_rows": affected,
        "denominator_rows": total,
        "percentage": round(pct, 2) if pct is not None else None,
        "severity": _severity(pct, descriptive),
        "explanation": explanation,
        "recommendation": recommendation,
        "method": method,
        "limitations": (
            "A detected pattern is a review candidate; context determines "
            "whether it is a data defect."
        ),
    }


def _canonical_category(value: Any) -> str:
    return unicodedata.normalize("NFKC", str(value)).strip().casefold()


def investigate_quality(
    frame: pd.DataFrame, source_duplicate_columns: tuple[str, ...] = ()
) -> dict[str, Any]:
    """Compute issue findings and weighted diagnostic score without mutation."""
    rows, columns = frame.shape
    profiles = profile_dataframe(frame)
    findings: list[dict[str, Any]] = []
    completeness_parts: list[float] = []
    type_scores: list[float] = []
    category_scores: list[float] = []
    outlier_rates: list[float] = []

    for profile in profiles:
        series = column_series(frame, profile)
        missing = int(series.isna().sum())
        completeness_parts.append(1 - missing / rows if rows else 1.0)
        if missing:
            findings.append(
                _finding(
                    "Missing values",
                    profile["column"],
                    missing,
                    rows,
                    f"{missing} of {rows} rows are empty in this column.",
                    "Review missingness and choose a context-appropriate handling strategy.",
                    "null count / total rows",
                )
            )

        non_null = series.dropna()
        if not non_null.empty and non_null.nunique(dropna=True) <= 1:
            findings.append(
                _finding(
                    "Constant column",
                    profile["column"],
                    rows,
                    rows,
                    "The column has at most one distinct non-null value.",
                    "Consider whether this field is useful for analysis.",
                    "distinct non-null values <= 1",
                    descriptive=True,
                )
            )

        if is_high_cardinality(profile):
            findings.append(
                _finding(
                    "High-cardinality column",
                    profile["column"],
                    len(non_null),
                    rows,
                    f"{profile['distinct']} distinct values occur among "
                    f"{len(non_null)} non-null rows.",
                    "Check whether the field is an identifier or needs grouping before analysis.",
                    "distinct >= 50 and distinct/non-null >= 0.90",
                    descriptive=True,
                )
            )

        if series.dtype == object or pd.api.types.is_string_dtype(series.dtype):
            if len(non_null):
                numeric = pd.to_numeric(non_null, errors="coerce")
                date = pd.to_datetime(non_null, errors="coerce", format="mixed", utc=True)
                numeric_rate = float(numeric.notna().mean())
                date_rate = float(date.notna().mean())
                non_finite = int((numeric.notna() & ~np.isfinite(numeric)).sum())
                best_rate = max(numeric_rate, date_rate)
                if best_rate >= 0.50:
                    type_scores.append(best_rate)
                if non_finite:
                    findings.append(
                        _finding(
                            "Invalid numerical values",
                            profile["column"],
                            non_finite,
                            rows,
                            f"{non_finite} values parse as non-finite numbers such as infinity.",
                            "Review these values before numerical analysis.",
                            "numeric parse followed by finite-value check",
                        )
                    )
                if 0.50 <= numeric_rate < 0.95:
                    count = int(numeric.notna().sum())
                    findings.append(
                        _finding(
                            "Possible mixed numeric types",
                            profile["column"],
                            len(non_null) - count,
                            rows,
                            f"{count} non-null values parse as numbers; remaining values do not.",
                            "Inspect values before choosing a numeric conversion rule.",
                            "numeric parse success in [50%, 95%) of non-null values",
                        )
                    )
                elif 0.50 <= date_rate < 0.95:
                    count = int(date.notna().sum())
                    findings.append(
                        _finding(
                            "Possible mixed date values",
                            profile["column"],
                            len(non_null) - count,
                            rows,
                            f"{count} non-null values parse as dates; remaining values do not.",
                            "Inspect values before choosing a date conversion rule.",
                            "date parse success in [50%, 95%) of non-null values",
                        )
                    )
                grouped: dict[str, set[str]] = defaultdict(set)
                for value in non_null.unique():
                    grouped[_canonical_category(value)].add(str(value))
                variants = [sorted(values) for values in grouped.values() if len(values) > 1]
                consistency = 1 - min(
                    1.0, sum(len(values) - 1 for values in variants) / len(non_null)
                )
                category_scores.append(consistency)
                if variants:
                    variant_values = {value for group in variants for value in group}
                    affected_rows = int(series.astype("string").isin(variant_values).sum())
                    findings.append(
                        _finding(
                            "Category spelling variants",
                            profile["column"],
                            affected_rows,
                            rows,
                            f"Found {len(variants)} normalized category groups "
                            f"with different spellings; {affected_rows} rows contain variants.",
                            "Review suggested variants; standardize only after confirming "
                            "they mean the same thing.",
                            "Unicode NFKC + trim + casefold grouping",
                        )
                    )
        elif profile["kind"] == "numeric":
            numeric = pd.to_numeric(series, errors="coerce")
            finite = numeric[np.isfinite(numeric)]
            non_finite = int((numeric.notna() & ~np.isfinite(numeric)).sum())
            if len(non_null):
                type_scores.append(
                    1.0 if len(finite) == len(non_null) else len(finite) / len(non_null)
                )
            if non_finite:
                findings.append(
                    _finding(
                        "Invalid numerical values",
                        profile["column"],
                        non_finite,
                        rows,
                        f"{non_finite} values are non-finite numbers such as infinity.",
                        "Review these values before numerical analysis.",
                        "finite-value check",
                    )
                )
            if len(finite) >= 4:
                q1, q3 = finite.quantile([0.25, 0.75])
                spread = q3 - q1
                mask = (numeric < q1 - 1.5 * spread) | (numeric > q3 + 1.5 * spread)
                count = int(mask.fillna(False).sum())
                outlier_rates.append(count / rows if rows else 0.0)
                if count:
                    findings.append(
                        _finding(
                            "Outlier candidates",
                            profile["column"],
                            count,
                            rows,
                            f"{count} values lie outside Tukey 1.5×IQR fences.",
                            "Investigate these observations in context; "
                            "do not remove them automatically.",
                            "Tukey 1.5×IQR; at least four finite observations",
                        )
                    )

    duplicate_rows = int(frame.duplicated(keep="first").sum())
    if duplicate_rows:
        findings.append(
            _finding(
                "Duplicate rows",
                None,
                duplicate_rows,
                rows,
                f"{duplicate_rows} rows exactly repeat an earlier full row.",
                "Review duplicates before deciding whether they are accidental.",
                "DataFrame.duplicated across all columns; keep first",
            )
        )
    duplicate_columns = list(source_duplicate_columns)
    seen: set[str] = set()
    for label in frame.columns:
        name = str(label)
        if name in seen and name not in duplicate_columns:
            duplicate_columns.append(name)
        seen.add(name)
    for name in duplicate_columns:
        findings.append(
            _finding(
                "Duplicate column name",
                name,
                0,
                rows,
                "The source contains repeated column labels; parsers may rename them internally.",
                "Rename columns to unique, meaningful labels before downstream analysis.",
                "exact duplicate source header comparison",
                descriptive=True,
            )
        )

    raw_scores: dict[str, float | None] = {
        "completeness": 100 * float(np.mean(completeness_parts))
        if rows and completeness_parts
        else None,
        "row_uniqueness": 100 * (1 - duplicate_rows / rows) if rows else None,
        "type_parse_integrity": 100 * float(np.mean(type_scores)) if type_scores else None,
        "category_consistency": 100 * float(np.mean(category_scores)) if category_scores else None,
        "outlier_share": 100 * (1 - float(np.mean(outlier_rates))) if outlier_rates else None,
    }
    applicable_weights = {
        key: weight for key, weight in SCORE_WEIGHTS.items() if raw_scores[key] is not None
    }
    total_weight = sum(applicable_weights.values())
    normalized_weights = (
        {key: weight / total_weight for key, weight in applicable_weights.items()}
        if total_weight
        else {}
    )
    score = (
        sum(float(raw_scores[key]) * weight for key, weight in normalized_weights.items())
        if normalized_weights
        else None
    )
    return {
        "rows": rows,
        "columns": columns,
        "profiles": profiles,
        "findings": findings,
        "score": round(score, 1) if score is not None else None,
        "score_components": {
            key: round(value, 1) if value is not None else None for key, value in raw_scores.items()
        },
        "score_weights": {key: round(value, 4) for key, value in normalized_weights.items()},
        "score_note": (
            "Heuristic diagnostic only; not a universal measure or cross-dataset ranking."
        ),
    }
