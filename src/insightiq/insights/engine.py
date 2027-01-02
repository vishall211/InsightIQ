"""Bounded deterministic findings derived from existing analysis methods."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd

from insightiq.analysis.engine import monthly_trend, numeric_correlations
from insightiq.profiling.engine import profile_dataframe
from insightiq.quality.engine import is_high_cardinality

INSIGHT_RULE_VERSION = "1"
MAX_FINDINGS_PER_FAMILY = 2
MIN_CORRELATION_PAIRS = 30
MIN_ABS_CORRELATION = 0.70
MIN_CATEGORY_VALUES = 20
MIN_CATEGORY_SHARE = 0.80
MIN_MONTHS = 3
MONTHLY_PEAK_RATIO = 1.50


@dataclass(frozen=True)
class Finding:
    """A stable, serializable finding with aggregated evidence and caveats."""

    finding_id: str
    kind: str
    title: str
    summary: str
    source_version: str
    source_revision: int
    column_positions: tuple[int, ...]
    columns: tuple[str, ...]
    evidence: dict[str, Any]
    method: str
    threshold: str
    limitations: str
    rule_version: str = INSIGHT_RULE_VERSION

    def as_dict(self) -> dict[str, Any]:
        """Return a plain mapping suitable for session state and documentation."""
        return asdict(self)


def _column_name(frame: pd.DataFrame, position: int) -> str:
    return str(frame.columns[position])


def _finding(
    *,
    kind: str,
    title: str,
    summary: str,
    source_version: str,
    source_revision: int,
    positions: tuple[int, ...],
    columns: tuple[str, ...],
    evidence: dict[str, Any],
    method: str,
    threshold: str,
    limitations: str,
) -> Finding:
    position_key = "-".join(str(position) for position in positions) or "dataset"
    return Finding(
        finding_id=f"{INSIGHT_RULE_VERSION}:{kind}:{position_key}",
        kind=kind,
        title=title,
        summary=summary,
        source_version=source_version,
        source_revision=source_revision,
        column_positions=positions,
        columns=columns,
        evidence=evidence,
        method=method,
        threshold=threshold,
        limitations=limitations,
    )


def _numeric_positions(frame: pd.DataFrame) -> list[int]:
    return [
        position
        for position in range(frame.shape[1])
        if pd.api.types.is_numeric_dtype(frame.dtypes.iloc[position])
        and not pd.api.types.is_bool_dtype(frame.dtypes.iloc[position])
    ]


def _category_positions(frame: pd.DataFrame, profile: list[dict[str, Any]]) -> list[int]:
    return [
        int(item["position"])
        for item in profile
        if item["kind"] == "categorical"
        and (
            pd.api.types.is_object_dtype(frame.dtypes.iloc[int(item["position"])])
            or pd.api.types.is_string_dtype(frame.dtypes.iloc[int(item["position"])])
            or pd.api.types.is_bool_dtype(frame.dtypes.iloc[int(item["position"])])
            or isinstance(frame.dtypes.iloc[int(item["position"])], pd.CategoricalDtype)
        )
    ]


def _date_positions(frame: pd.DataFrame, profile: list[dict[str, Any]]) -> list[int]:
    return [
        int(item["position"])
        for item in profile
        if item["kind"] == "date"
        or pd.api.types.is_datetime64_any_dtype(frame.dtypes.iloc[int(item["position"])])
    ]


def generate_insights(
    frame: pd.DataFrame,
    *,
    profile: list[dict[str, Any]] | None = None,
    source_version: str = "Current version",
    source_revision: int = 0,
) -> list[Finding]:
    """Generate at most ten findings without mutating or retaining input rows.

    Each rule family emits at most two findings. Ordering is stable by family,
    descending evidence strength within each family, then column position.
    """
    if source_version not in {"Current version", "Uploaded original"}:
        raise ValueError("Choose the uploaded original or current data version.")
    if source_revision < 0:
        raise ValueError("Source revision must be zero or greater.")

    findings: list[Finding] = []
    row_count = len(frame)
    if profile is None:
        profile = profile_dataframe(frame)
    source = source_version

    # Missingness uses total rows as its denominator, matching analysis.engine.
    missing_candidates = []
    if row_count:
        for position in range(frame.shape[1]):
            missing_count = int(frame.iloc[:, position].isna().sum())
            if missing_count:
                missing_candidates.append((position, missing_count / row_count, missing_count))
    missing_candidates.sort(key=lambda item: (-item[1], item[0]))
    for position, share, missing_count in missing_candidates[:MAX_FINDINGS_PER_FAMILY]:
        column = _column_name(frame, position)
        findings.append(
            _finding(
                kind="missingness",
                title=f"Blank values in {column}",
                summary=(
                    f"{missing_count:,} of {row_count:,} rows ({share:.1%}) are blank in {column}."
                ),
                source_version=source,
                source_revision=source_revision,
                positions=(position,),
                columns=(column,),
                evidence={
                    "missing_count": missing_count,
                    "denominator_rows": row_count,
                    "missing_share": share,
                },
                method="null count divided by total dataset rows",
                threshold="At least one missing value; highest two column shares",
                limitations="Missing values may be expected. The percentage uses all dataset rows.",
            )
        )

    # Reuse the existing Tukey rule, including its finite-value minimum.
    outlier_candidates = []
    for position in _numeric_positions(frame):
        series = pd.to_numeric(frame.iloc[:, position], errors="coerce")
        finite = series[np.isfinite(series)]
        if len(finite) < 4:
            continue
        q1, q3 = finite.quantile([0.25, 0.75])
        spread = q3 - q1
        count = int(((series < q1 - 1.5 * spread) | (series > q3 + 1.5 * spread)).sum())
        if count and row_count:
            outlier_candidates.append((position, count / row_count, count, len(finite)))
    outlier_candidates.sort(key=lambda item: (-item[1], item[0]))
    for position, share, count, finite_count in outlier_candidates[:MAX_FINDINGS_PER_FAMILY]:
        column = _column_name(frame, position)
        findings.append(
            _finding(
                kind="outlier_candidate",
                title=f"Values outside the usual range in {column}",
                summary=(
                    f"{count:,} values ({share:.1%} of all rows) fall outside the usual range "
                    f"for {column}."
                ),
                source_version=source,
                source_revision=source_revision,
                positions=(position,),
                columns=(column,),
                evidence={
                    "candidate_count": count,
                    "denominator_rows": row_count,
                    "candidate_share": share,
                    "finite_observation_count": finite_count,
                },
                method="Tukey 1.5×IQR fences, calculated from finite numeric values",
                threshold="At least four finite values and one or more fence candidates",
                limitations=(
                    "These are review candidates. Extreme values may be valid and must not be "
                    "removed without context. Share is divided by all dataset rows."
                ),
            )
        )

    # Pairwise correlations reuse the established Pearson implementation.
    correlation_candidates = numeric_correlations(
        frame,
        _numeric_positions(frame),
        min_pairs=MIN_CORRELATION_PAIRS,
        min_abs_correlation=MIN_ABS_CORRELATION,
        limit=MAX_FINDINGS_PER_FAMILY,
    )
    for item in correlation_candidates:
        left = int(item["left_position"])
        right = int(item["right_position"])
        coefficient = float(item["pearson_r"])
        direction = "rise and fall together" if coefficient > 0 else "move in opposite directions"
        columns = (_column_name(frame, left), _column_name(frame, right))
        findings.append(
            _finding(
                kind="numeric_association",
                title=f"A strong pattern links {columns[0]} and {columns[1]}",
                summary=(
                    f"{columns[0]} and {columns[1]} tend to {direction} "
                    f"(Pearson r = {coefficient:.2f}, using {item['paired_count']:,} paired rows)."
                ),
                source_version=source,
                source_revision=source_revision,
                positions=(left, right),
                columns=columns,
                evidence={
                    "pearson_r": coefficient,
                    "paired_count": int(item["paired_count"]),
                },
                method="Pearson correlation on paired finite numeric values",
                threshold=(
                    f"At least {MIN_CORRELATION_PAIRS} paired values and "
                    f"absolute correlation at least {MIN_ABS_CORRELATION:.2f}"
                ),
                limitations=(
                    "Correlation describes a linear association and does not establish cause. "
                    "Other variables or unusual observations may affect the pattern."
                ),
            )
        )

    # Exclude identifier-like columns using the existing quality threshold.
    high_cardinality = {int(item["position"]) for item in profile if is_high_cardinality(item)}
    concentration_candidates = []
    for position in _category_positions(frame, profile):
        if position in high_cardinality:
            continue
        series = frame.iloc[:, position].dropna()
        if len(series) < MIN_CATEGORY_VALUES:
            continue
        counts = series.value_counts(sort=False, dropna=True)
        if counts.empty:
            continue
        top_count = int(counts.max())
        # value_counts(sort=False) preserves first-seen order for ties.
        top_value = counts.index[
            next(index for index, count in enumerate(counts) if count == top_count)
        ]
        share = top_count / len(series)
        if share >= MIN_CATEGORY_SHARE:
            concentration_candidates.append(
                (position, share, top_count, len(series), str(top_value))
            )
    concentration_candidates.sort(key=lambda item: (-item[1], item[0]))
    for position, share, count, denominator, category in concentration_candidates[
        :MAX_FINDINGS_PER_FAMILY
    ]:
        column = _column_name(frame, position)
        findings.append(
            _finding(
                kind="category_concentration",
                title=f"Most rows in {column} share one category",
                summary=(
                    f"{count:,} of {denominator:,} non-blank rows ({share:.1%}) in {column} "
                    f"are labeled “{category}”."
                ),
                source_version=source,
                source_revision=source_revision,
                positions=(position,),
                columns=(column,),
                evidence={
                    "leading_category": category,
                    "leading_category_count": count,
                    "denominator_non_missing": denominator,
                    "leading_category_share": share,
                },
                method="leading category count divided by non-missing values",
                threshold=(
                    f"At least {MIN_CATEGORY_VALUES} non-missing values and leading share "
                    f"at least {MIN_CATEGORY_SHARE:.0%}"
                ),
                limitations=(
                    "This is a descriptive pattern, not a data defect. The denominator excludes "
                    "missing values."
                ),
            )
        )

    # Reuse UTC row-count aggregation and compare only observed months.
    monthly_candidates = []
    for position in _date_positions(frame, profile):
        trend = monthly_trend(frame, position)
        records = trend["records"]
        if len(records) < MIN_MONTHS:
            continue
        values = [float(item["value"]) for item in records]
        median_count = float(np.median(values))
        peak = max(records, key=lambda item: item["value"])
        if median_count > 0 and float(peak["value"]) >= MONTHLY_PEAK_RATIO * median_count:
            monthly_candidates.append(
                (position, float(peak["value"]) / median_count, peak, median_count, len(records))
            )
    monthly_candidates.sort(key=lambda item: (-item[1], item[0]))
    for position, ratio, peak, median_count, month_count in monthly_candidates[
        :MAX_FINDINGS_PER_FAMILY
    ]:
        column = _column_name(frame, position)
        month = pd.Timestamp(peak["month"]).strftime("%B %Y")
        count = int(peak["value"])
        findings.append(
            _finding(
                kind="monthly_volume",
                title=f"More records appear in {month}",
                summary=(
                    f"{month} has {count:,} dated rows, {ratio:.1f} times the median of "
                    f"{median_count:.1f} rows across {month_count} observed months."
                ),
                source_version=source,
                source_revision=source_revision,
                positions=(position,),
                columns=(column,),
                evidence={
                    "peak_month": str(peak["month"]),
                    "peak_row_count": count,
                    "observed_month_count": month_count,
                    "median_observed_month_count": median_count,
                    "peak_to_median_ratio": ratio,
                },
                method="UTC calendar-month row counts; median of observed months",
                threshold=(
                    f"At least {MIN_MONTHS} observed months and peak count at least "
                    f"{MONTHLY_PEAK_RATIO:.2f} times the observed-month median"
                ),
                limitations=(
                    "A higher month is descriptive. It does not establish seasonality, cause, "
                    "or future behavior. Months with no rows are not included in the median."
                ),
            )
        )

    return findings
