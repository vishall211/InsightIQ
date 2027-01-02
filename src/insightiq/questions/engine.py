"""Deterministic parser, allow-listed query plans, and answer execution."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
import pandas as pd

from insightiq.analysis.engine import numeric_correlations
from insightiq.dates import parse_dates

Aggregation = Literal["count", "mean", "median", "sum", "min", "max"]
Operation = Literal["group_aggregate", "top_categories", "monthly_trend", "correlation"]
Order = Literal["top", "bottom"]


class QuestionError(ValueError):
    """Raised when a question is unsupported, ambiguous, or unsuitable."""


@dataclass(frozen=True)
class QueryPlan:
    """A validated-shape request containing positions and enum-like values only."""

    operation: Operation
    group_position: int | None = None
    value_position: int | None = None
    date_position: int | None = None
    second_position: int | None = None
    aggregation: Aggregation = "count"
    order: Order = "top"
    limit: int = 20


@dataclass(frozen=True)
class QueryAnswer:
    """Deterministic result plus evidence suitable for UI rendering."""

    summary: str
    source_version: str
    method: str
    result_rows: list[dict[str, Any]]
    valid_rows: int
    excluded_rows: int
    limitations: str
    chart_kind: Literal["bar", "line", "none"]


def _clean_question(question: str) -> str:
    if not isinstance(question, str):
        raise QuestionError("Enter a question as text.")
    cleaned = question.strip().rstrip("?.! ").strip()
    if not cleaned:
        raise QuestionError("Enter a question to analyze.")
    if len(cleaned) > 500:
        raise QuestionError("Questions can be at most 500 characters.")
    return cleaned


def _resolve_column(name: str, frame: pd.DataFrame) -> int:
    cleaned = name.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'", "`"}:
        cleaned = cleaned[1:-1].strip()
    matches = [
        position
        for position, label in enumerate(frame.columns)
        if str(label).strip().casefold() == cleaned.casefold()
    ]
    if not matches:
        singular_forms = []
        if cleaned.casefold().endswith("ies") and len(cleaned) > 3:
            singular_forms.append(cleaned[:-3] + "y")
        if cleaned.casefold().endswith("es") and len(cleaned) > 2:
            singular_forms.append(cleaned[:-2])
        if cleaned.casefold().endswith("s") and len(cleaned) > 1:
            singular_forms.append(cleaned[:-1])
        matches = [
            position
            for position, label in enumerate(frame.columns)
            if str(label).strip().casefold() in {form.casefold() for form in singular_forms}
        ]
    if not matches:
        raise QuestionError(f"I couldn't find a column named '{cleaned}'. Check the column list.")
    if len(matches) > 1:
        raise QuestionError(
            f"'{cleaned}' matches more than one column. Rename duplicate columns before asking."
        )
    return matches[0]


def _aggregation(value: str) -> Aggregation:
    aliases = {
        "average": "mean",
        "mean": "mean",
        "median": "median",
        "sum": "sum",
        "total": "sum",
        "minimum": "min",
        "min": "min",
        "maximum": "max",
        "max": "max",
        "count": "count",
        "rows": "count",
    }
    try:
        return aliases[value.casefold()]  # type: ignore[return-value]
    except KeyError as exc:
        raise QuestionError("That summary method isn't supported.") from exc


def parse_question(question: str, frame: pd.DataFrame) -> QueryPlan:
    """Map documented sentence patterns to closed typed plans; never evaluates text."""
    text = _clean_question(question)
    wrappers = (
        "please ",
        "could you ",
        "would you ",
        "can you ",
        "what are the ",
        "what is the ",
        "what's the ",
        "what are ",
        "what is ",
        "what's ",
        "show me ",
        "tell me ",
        "find ",
        "calculate ",
        "give me ",
        "get me ",
        "show ",
    )
    while True:
        prefix = next((item for item in wrappers if text.casefold().startswith(item)), None)
        if prefix is None:
            break
        text = text[len(prefix) :].strip()
    if text.casefold().startswith("the "):
        text = text[4:].strip()
    text = re.sub(
        r"^(?:how many|number of|count of) (?:rows|records) "
        r"(?:are there )?(?:for each|per|by) (.+)$",
        r"count rows by \1",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"\s+for each\s+", " by ", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+per\s+", " by ", text, flags=re.IGNORECASE)
    patterns: list[tuple[str, re.Pattern[str]]] = [
        (
            "correlation",
            re.compile(r"^correlation between (.+?) and (.+?)$", re.IGNORECASE),
        ),
        (
            "monthly",
            re.compile(r"^monthly (rows|row count) by (.+?)$", re.IGNORECASE),
        ),
        (
            "monthly_metric",
            re.compile(
                r"^monthly (count|average|mean|median|sum|total|min|minimum|max|maximum) "
                r"(.+?) by (.+?)$",
                re.IGNORECASE,
            ),
        ),
        (
            "top_bottom",
            re.compile(
                r"^(top|bottom)\s+(\d{1,2})\s+(.+?)\s+by\s+"
                r"(count|rows|average|mean|median|sum|total|min|minimum|max|maximum)"
                r"(?:\s+(?:of\s+)?(.+?))?$",
                re.IGNORECASE,
            ),
        ),
        (
            "group_rows",
            re.compile(r"^(?:count rows|row count|rows) by (.+?)$", re.IGNORECASE),
        ),
        (
            "group_metric",
            re.compile(
                r"^(count|average|mean|median|sum|total|min|minimum|max|maximum) (.+?) by (.+?)$",
                re.IGNORECASE,
            ),
        ),
        ("compare", re.compile(r"^compare (.+?) by (.+?)$", re.IGNORECASE)),
    ]
    for kind, pattern in patterns:
        match = pattern.fullmatch(text)
        if match is None:
            continue
        if kind == "correlation":
            left = _resolve_column(match.group(1), frame)
            right = _resolve_column(match.group(2), frame)
            if left == right:
                raise QuestionError("Choose two different columns for a correlation.")
            return QueryPlan("correlation", value_position=left, second_position=right)
        if kind == "monthly":
            return QueryPlan("monthly_trend", date_position=_resolve_column(match.group(2), frame))
        if kind == "monthly_metric":
            return QueryPlan(
                "monthly_trend",
                value_position=_resolve_column(match.group(2), frame),
                date_position=_resolve_column(match.group(3), frame),
                aggregation=_aggregation(match.group(1)),
            )
        if kind == "top_bottom":
            order: Order = "top" if match.group(1).casefold() == "top" else "bottom"
            limit = int(match.group(2))
            if not 1 <= limit <= 20:
                raise QuestionError("Choose a result limit from 1 to 20.")
            group_position = _resolve_column(match.group(3), frame)
            aggregation = _aggregation(match.group(4))
            metric_name = match.group(5)
            if aggregation != "count" and metric_name is None:
                raise QuestionError("Name the numeric column after 'of' for that summary.")
            if aggregation == "count" and metric_name is not None:
                raise QuestionError("Use 'by count' for row counts, without another column.")
            value_position = _resolve_column(metric_name, frame) if metric_name else None
            return QueryPlan(
                "top_categories",
                group_position=group_position,
                value_position=value_position,
                aggregation=aggregation,
                order=order,
                limit=limit,
            )
        if kind == "group_rows":
            return QueryPlan(
                "group_aggregate", group_position=_resolve_column(match.group(1), frame)
            )
        if kind in {"group_metric", "compare"}:
            aggregation = _aggregation(match.group(1)) if kind == "group_metric" else "mean"
            value_name, group_name = (
                (match.group(2), match.group(3))
                if kind == "group_metric"
                else (match.group(1), match.group(2))
            )
            return QueryPlan(
                "group_aggregate",
                group_position=_resolve_column(group_name, frame),
                value_position=_resolve_column(value_name, frame),
                aggregation=aggregation,
            )
    raise QuestionError(
        "I can't answer that question yet. Supported forms include `count rows by region`, "
        "`average revenue by region`, `top 5 region by count`, `monthly rows by order_date`, "
        "and `correlation between price and quantity`. Replace example names with your "
        "dataset's column names."
    )


def validate_plan(plan: QueryPlan, frame: pd.DataFrame) -> QueryPlan:
    """Reject out-of-contract plans before any data operation is executed."""
    operations = {"group_aggregate", "top_categories", "monthly_trend", "correlation"}
    aggregations = {"count", "mean", "median", "sum", "min", "max"}
    if (
        not isinstance(plan, QueryPlan)
        or not isinstance(plan.operation, str)
        or plan.operation not in operations
    ):
        raise QuestionError("This analysis operation isn't supported.")
    if not isinstance(plan.aggregation, str) or plan.aggregation not in aggregations:
        raise QuestionError("This summary method isn't supported.")
    if not isinstance(plan.limit, int) or isinstance(plan.limit, bool) or not 1 <= plan.limit <= 20:
        raise QuestionError("Choose a result limit from 1 to 20.")

    def position(value: int | None, label: str, required: bool = False) -> pd.Series | None:
        if value is None:
            if required:
                raise QuestionError(f"A {label} column is required for this question.")
            return None
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value < frame.shape[1]:
            raise QuestionError(f"The selected {label} column is no longer available.")
        return frame.iloc[:, value]

    if plan.operation in {"group_aggregate", "top_categories"}:
        group = position(plan.group_position, "group", True)
        if not (
            pd.api.types.is_object_dtype(group.dtype)
            or pd.api.types.is_string_dtype(group.dtype)
            or pd.api.types.is_bool_dtype(group.dtype)
            or isinstance(group.dtype, pd.CategoricalDtype)
        ):
            raise QuestionError("Choose a text/category column to group by.")
        metric = position(plan.value_position, "numeric", plan.aggregation != "count")
        if metric is not None and (
            not pd.api.types.is_numeric_dtype(metric.dtype)
            or pd.api.types.is_bool_dtype(metric.dtype)
        ):
            raise QuestionError(
                "This question needs a numeric measure. Clean or choose a numeric column."
            )
        if plan.operation == "top_categories" and (
            not isinstance(plan.order, str) or plan.order not in {"top", "bottom"}
        ):
            raise QuestionError("Choose top or bottom results.")
        if plan.operation == "group_aggregate" and plan.order != "top":
            raise QuestionError("This grouped summary has an unsupported ordering option.")
        if plan.value_position is None and plan.aggregation != "count":
            raise QuestionError("Choose a numeric measure for that summary method.")
        if plan.date_position is not None or plan.second_position is not None:
            raise QuestionError("This grouped question contains an unsupported extra column.")
    elif plan.operation == "monthly_trend":
        dates = position(plan.date_position, "date", True)
        if not (
            pd.api.types.is_datetime64_any_dtype(dates.dtype)
            or pd.api.types.is_object_dtype(dates.dtype)
            or pd.api.types.is_string_dtype(dates.dtype)
        ):
            raise QuestionError("Choose a date-like column for a monthly trend.")
        metric = position(plan.value_position, "numeric", plan.aggregation != "count")
        if metric is not None and (
            not pd.api.types.is_numeric_dtype(metric.dtype)
            or pd.api.types.is_bool_dtype(metric.dtype)
        ):
            raise QuestionError("Monthly averages and sums require a numeric column.")
        if plan.value_position is None and plan.aggregation != "count":
            raise QuestionError("Choose a numeric measure for that monthly summary.")
        if plan.group_position is not None or plan.second_position is not None:
            raise QuestionError("This monthly question contains an unsupported extra column.")
    elif plan.operation == "correlation":
        left = position(plan.value_position, "numeric", True)
        right = position(plan.second_position, "numeric", True)
        for series in (left, right):
            if not pd.api.types.is_numeric_dtype(series.dtype) or pd.api.types.is_bool_dtype(
                series.dtype
            ):
                raise QuestionError("Correlation questions need numeric columns.")
        if plan.value_position == plan.second_position:
            raise QuestionError("Choose two different columns for a correlation.")
        if plan.aggregation != "count" or plan.order != "top" or plan.limit != 20:
            raise QuestionError("This correlation question contains unsupported options.")
        if plan.group_position is not None or plan.date_position is not None:
            raise QuestionError("This correlation question contains an unsupported extra column.")
    return plan


def _measure(series: pd.Series, aggregation: Aggregation) -> pd.Series:
    # Python integers preserve exact sums beyond the fixed-width pandas range.
    if aggregation == "sum" and pd.api.types.is_integer_dtype(series.dtype):
        return series.astype(object)
    return series


def _result_number(value: Any) -> int | float:
    if isinstance(value, (int, np.integer)):
        return int(value)
    if not np.isfinite(value):
        raise QuestionError("The result exceeds the numeric range. Try smaller units.")
    return float(value)


def _group_result(frame: pd.DataFrame, plan: QueryPlan) -> tuple[list[dict[str, Any]], int, int]:
    group = frame.iloc[:, plan.group_position]
    included = group.notna()
    metric: pd.Series | None = None
    if plan.value_position is not None:
        raw = pd.to_numeric(frame.iloc[:, plan.value_position], errors="coerce")
        valid_numeric = raw.notna() & np.isfinite(raw)
        included &= valid_numeric
        metric = raw
    eligible = int(included.sum())
    excluded = int(len(frame) - eligible)
    work = pd.DataFrame({"group": group[included].to_numpy()})
    if metric is None:
        grouped = work.groupby("group", dropna=False, sort=False).size()
    else:
        work["value"] = _measure(metric[included], plan.aggregation).to_numpy()
        grouped = work.groupby("group", dropna=False, sort=False)["value"]
        if plan.aggregation == "mean":
            grouped = grouped.mean()
        elif plan.aggregation == "median":
            grouped = grouped.median()
        elif plan.aggregation == "sum":
            grouped = grouped.sum()
        elif plan.aggregation == "min":
            grouped = grouped.min()
        elif plan.aggregation == "max":
            grouped = grouped.max()
        else:
            grouped = grouped.count()
    if plan.operation == "top_categories":
        grouped = grouped.sort_values(ascending=plan.order == "bottom", kind="stable").head(
            plan.limit
        )
    else:
        grouped = grouped.sort_values(ascending=False, kind="stable").head(20)
    return (
        [
            {
                "group": key,
                "value": _result_number(value),
            }
            for key, value in grouped.items()
        ],
        eligible,
        excluded,
    )


def execute_question(frame: pd.DataFrame, plan: QueryPlan, source_version: str) -> QueryAnswer:
    """Validate and execute one allow-listed plan; return evidence and caveats."""
    validate_plan(plan, frame)
    if source_version not in {"Current version", "Uploaded original"}:
        raise QuestionError("Choose the uploaded original or current data version.")
    if plan.operation in {"group_aggregate", "top_categories"}:
        rows, valid, excluded = _group_result(frame, plan)
        group_name = str(frame.columns[plan.group_position])
        method = (
            "Rows counted by group"
            if plan.value_position is None
            else f"{plan.aggregation} of {frame.columns[plan.value_position]} by {group_name}"
        )
        summary = (
            f"Showing {len(rows)} groups for {group_name}. "
            f"Rows used: {valid:,}. Rows excluded: {excluded:,}. "
            f"Group limit: {plan.limit if plan.operation == 'top_categories' else 20}."
        )
        return QueryAnswer(
            summary=summary,
            source_version=source_version,
            method=method,
            result_rows=rows,
            valid_rows=valid,
            excluded_rows=excluded,
            limitations=(
                "Missing labels are excluded. Spaces and capitalization are preserved, "
                "so a label containing only spaces counts as a separate group."
                + (
                    " Missing or invalid numeric measures are also excluded."
                    if plan.value_position is not None
                    else ""
                )
            ),
            chart_kind="bar",
        )
    if plan.operation == "monthly_trend":
        date_name = str(frame.columns[plan.date_position])
        dates = parse_dates(frame.iloc[:, plan.date_position])
        if plan.value_position is None:
            valid = int(dates.notna().sum())
            rows = (
                dates[dates.notna()]
                .dt.tz_convert(None)
                .dt.to_period("M")
                .value_counts()
                .sort_index()
            )
            result_rows = [
                {"month": key.strftime("%Y-%m"), "value": int(value)} for key, value in rows.items()
            ]
            method = f"Rows per UTC month using {date_name}"
        else:
            metric_name = str(frame.columns[plan.value_position])
            numeric = pd.to_numeric(frame.iloc[:, plan.value_position], errors="coerce")
            usable = dates.notna() & numeric.notna() & np.isfinite(numeric)
            valid = int(usable.sum())
            months = dates[usable].dt.tz_convert(None).dt.to_period("M")
            values = _measure(numeric[usable], plan.aggregation).groupby(months)
            if plan.aggregation == "mean":
                values = values.mean()
            elif plan.aggregation == "median":
                values = values.median()
            elif plan.aggregation == "min":
                values = values.min()
            elif plan.aggregation == "max":
                values = values.max()
            elif plan.aggregation == "count":
                values = values.count()
            else:
                values = values.sum()
            result_rows = [
                {
                    "month": key.strftime("%Y-%m"),
                    "value": _result_number(value),
                }
                for key, value in values.sort_index().items()
            ]
            method = f"Monthly {plan.aggregation} of {metric_name} using {date_name}"
        excluded = len(frame) - valid
        return QueryAnswer(
            summary=(
                f"Showing {len(result_rows)} months. {valid:,} rows were used; "
                f"{excluded:,} were excluded."
            ),
            source_version=source_version,
            method=method,
            result_rows=result_rows,
            valid_rows=valid,
            excluded_rows=excluded,
            limitations=(
                "Dates are grouped by UTC calendar month; "
                "this does not infer missing time intervals."
            ),
            chart_kind="line",
        )
    pairs = numeric_correlations(frame, [plan.value_position, plan.second_position])
    pair = pairs[0]
    coefficient = pair["pearson_r"]
    result_rows = [
        {
            "column_1": pair["left_column"],
            "column_2": pair["right_column"],
            "paired_rows": pair["paired_count"],
            "pearson_r": coefficient,
        }
    ]
    return QueryAnswer(
        summary=(
            "Not enough paired variation to calculate a correlation."
            if coefficient is None
            else (
                f"Pearson correlation between {pair['left_column']} and "
                f"{pair['right_column']} is {coefficient:.3f}."
            )
        ),
        source_version=source_version,
        method="Pearson correlation; descriptive association only",
        result_rows=result_rows,
        valid_rows=int(pair["paired_count"]),
        excluded_rows=len(frame) - int(pair["paired_count"]),
        limitations=(
            "Correlation describes association; it does not show that one column causes another."
        ),
        chart_kind="none",
    )
