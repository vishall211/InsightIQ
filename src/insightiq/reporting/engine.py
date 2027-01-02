"""Deterministic, row-free reports for one active dataset session."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd

from insightiq.analysis.engine import missingness_summary
from insightiq.profiling.engine import profile_dataframe

REPORT_FORMAT_VERSION = "1"


def _plain(value: Any) -> Any:
    """Convert supported values to strict JSON types and reject non-finite numbers."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, (float, np.floating)):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(value).isoformat()
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (Sequence, np.ndarray, pd.Series)) and not isinstance(
        value, (str, bytes, bytearray)
    ):
        return [_plain(item) for item in value]
    if pd.isna(value):
        return None
    return str(value)


def build_session_report(
    frame: pd.DataFrame,
    *,
    filename: str,
    sheet_name: str | None,
    source_version: str,
    source_revision: int,
    quality: Mapping[str, Any],
    cleaning_history: Sequence[Mapping[str, Any]],
    insights: Sequence[Any],
    question_answer: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble report content from aggregate results for one selected version.

    The returned value contains no source dataframe or file bytes. Profile and
    missingness summaries are aggregate outputs and preserve duplicate-name positions.
    """
    if source_version not in {"Current version", "Uploaded original"}:
        raise ValueError("Choose the uploaded original or current data version.")
    if source_revision < 0:
        raise ValueError("Source revision must be zero or greater.")

    answer = None
    if question_answer is not None:
        answer = {
            "question": question_answer.get("question", ""),
            "summary": question_answer.get("summary", ""),
            "method": question_answer.get("method", ""),
            "source_version": question_answer.get("source_version", source_version),
            "valid_rows": question_answer.get("valid_rows", 0),
            "excluded_rows": question_answer.get("excluded_rows", 0),
            "limitations": question_answer.get("limitations", ""),
            "result_rows": question_answer.get("result_rows", []),
        }

    return _plain(
        {
            "format_version": REPORT_FORMAT_VERSION,
            "overview": {
                "filename": filename,
                "worksheet": sheet_name,
                "source_version": source_version,
                "working_revision": source_revision if source_version == "Current version" else 0,
                "rows": len(frame),
                "columns": frame.shape[1],
                "memory_bytes": int(frame.memory_usage(deep=True).sum()),
            },
            "quality": {
                "score": quality.get("score"),
                "score_components": quality.get("score_components", {}),
                "score_weights": quality.get("score_weights", {}),
                "score_note": quality.get("score_note", ""),
                "findings": quality.get("findings", []),
            },
            "cleaning_history": list(cleaning_history)
            if source_version == "Current version"
            else [],
            "selected_analysis": {
                "name": "Dataset profile and missingness",
                "source_version": source_version,
                "column_profiles": quality["profiles"]
                if "profiles" in quality
                else profile_dataframe(frame),
                "missingness": missingness_summary(frame),
                "ask_your_data_answer": answer,
            },
            "insights": [item.as_dict() if hasattr(item, "as_dict") else item for item in insights],
            "limitations": [
                (
                    "Profiles, quality findings, and insights are rule-based summaries; "
                    "they do not establish causes or business meaning."
                ),
                (
                    "Missingness percentages use the denominator documented by each result; "
                    "empty or unsuitable analyses may have no result."
                ),
                (
                    "Cleaning history applies only to the current working version. "
                    "The uploaded original remains unchanged."
                ),
                (
                    "Dataset and report content are generated in the active app session. "
                    "Hosting infrastructure may have its own transient retention behavior."
                ),
            ],
        }
    )


def report_json_bytes(report: Mapping[str, Any]) -> bytes:
    """Serialize a report as strict, stable UTF-8 JSON."""
    return (
        json.dumps(_plain(report), ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    ).encode("utf-8")


def _md(value: Any) -> str:
    """Escape scalar text for a safe one-line Markdown value."""
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("`", "\\`")
        .replace("*", "\\*")
        .replace("_", "\\_")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", " ")
        .replace("\r", " ")
    )


def report_markdown(report: Mapping[str, Any]) -> str:
    """Render a readable Markdown report with escaped scalar values."""
    data = _plain(report)
    overview = data["overview"]
    lines = [
        "# InsightIQ session report",
        "",
        "## Overview",
        "",
        f"- **File:** {_md(overview['filename'])}",
        f"- **Worksheet:** {_md(overview['worksheet'] or 'Not applicable')}",
        f"- **Dataset version:** {_md(overview['source_version'])}",
        f"- **Working revision:** {overview['working_revision']}",
        f"- **Dimensions:** {overview['rows']:,} rows × {overview['columns']:,} columns",
        f"- **In-memory dataframe size:** {overview['memory_bytes']:,} bytes",
        "",
        "## Data quality",
        "",
        "- **Heuristic score:** "
        + _md(data["quality"]["score"] if data["quality"]["score"] is not None else "N/A"),
        f"- **Interpretation:** {_md(data['quality']['score_note'])}",
    ]
    components = data["quality"].get("score_components", {})
    weights = data["quality"].get("score_weights", {})
    if components:
        lines.extend(["", "| Component | Score | Effective weight |", "|---|---:|---:|"])
        for key, value in components.items():
            weight = f"{weights[key]:.1%}" if key in weights else "N/A"
            score = f"{value:.1f}" if value is not None else "N/A"
            lines.append(f"| {_md(key.replace('_', ' ').title())} | {score} | {weight} |")
    findings = data["quality"]["findings"]
    if findings:
        lines.extend(
            [
                "",
                "| Issue | Column | Affected | Total rows | Severity | Method |",
                "|---|---|---:|---:|---|---|",
            ]
        )
        for finding in findings:
            lines.append(
                "| "
                + " | ".join(
                    _md(finding.get(key, ""))
                    for key in (
                        "issue",
                        "column",
                        "affected_rows",
                        "denominator_rows",
                        "severity",
                        "method",
                    )
                )
                + " |"
            )
    else:
        lines.extend(["", "No quality findings were returned by the current checks."])

    lines.extend(["", "## Cleaning history", ""])
    if data["cleaning_history"]:
        lines.extend(
            ["| Step | Operation | Rows | Columns | Blank cells |", "|---:|---|---:|---:|---:|"]
        )
        for index, item in enumerate(data["cleaning_history"], start=1):
            action = item.get("operation", {}).get("action", "Operation")
            lines.append(
                f"| {index} | {_md(action)} | {_md(item.get('rows_before'))} → "
                f"{_md(item.get('rows_after'))} | {_md(item.get('columns_before'))} → "
                f"{_md(item.get('columns_after'))} | {_md(item.get('missing_before'))} → "
                f"{_md(item.get('missing_after'))} |"
            )
    else:
        lines.append("No approved cleaning operations are recorded for this version.")

    analysis = data["selected_analysis"]
    lines.extend(["", f"## Selected analysis: {_md(analysis['name'])}", ""])
    lines.append("### Column profile")
    lines.extend(
        [
            "",
            "| # | Column | Type | Non-missing | Missing | Distinct |",
            "|---:|---|---|---:|---:|---:|",
        ]
    )
    for column in analysis["column_profiles"]:
        lines.append(
            f"| {column['position']} | {_md(column['column'])} | {_md(column['dtype'])} | "
            f"{column['non_null']:,} | {column['missing']:,} | {column['distinct']:,} |"
        )
    if not analysis["column_profiles"]:
        lines.append("No columns are available.")
    lines.extend(["", "### Missingness", ""])
    missing = [item for item in analysis["missingness"] if item["missing_count"]]
    if missing:
        lines.extend(
            ["| # | Column | Missing | Denominator | Percent |", "|---:|---|---:|---:|---:|"]
        )
        for item in missing:
            percent = "N/A" if item["missing_pct"] is None else f"{item['missing_pct']:.1f}%"
            lines.append(
                f"| {item['position']} | {_md(item['column'])} | {item['missing_count']:,} | "
                f"{item['denominator_rows']:,} | {percent} |"
            )
    else:
        lines.append("No missing values were found, or percentages are undefined for zero rows.")

    answer = analysis["ask_your_data_answer"]
    if answer:
        lines.extend(
            [
                "",
                "### Ask Your Data result",
                "",
                f"- **Question:** {_md(answer['question'])}",
                f"- **Answer:** {_md(answer['summary'])}",
                f"- **Method:** {_md(answer['method'])}",
                f"- **Rows used / excluded:** {answer['valid_rows']} / {answer['excluded_rows']}",
                f"- **Limitations:** {_md(answer['limitations'])}",
            ]
        )
        if answer["result_rows"]:
            lines.extend(["", "Aggregated result rows:"])
            lines.extend(
                f"- {_md(json.dumps(row, ensure_ascii=False, sort_keys=True, allow_nan=False))}"
                for row in answer["result_rows"]
            )

    lines.extend(["", "## Deterministic insights", ""])
    if data["insights"]:
        for item in data["insights"]:
            columns = (
                ", ".join(
                    f"{position}: {_md(name)}"
                    for position, name in zip(
                        item.get("column_positions", []), item.get("columns", []), strict=True
                    )
                )
                or "Dataset-level"
            )
            lines.extend(
                [
                    f"### {_md(item['title'])}",
                    "",
                    _md(item["summary"]),
                    "",
                    f"- **Columns:** {columns}",
                    "- **Evidence:** "
                    + _md(json.dumps(item["evidence"], ensure_ascii=False, sort_keys=True)),
                    f"- **Method:** {_md(item['method'])}",
                    f"- **Rule:** {_md(item['threshold'])}",
                    f"- **Limitations:** {_md(item['limitations'])}",
                    "",
                ]
            )
    else:
        lines.append("No findings met the documented rules for this version.")

    lines.extend(["", "## Limitations", ""])
    lines.extend(f"- {_md(item)}" for item in data["limitations"])
    return "\n".join(lines).rstrip() + "\n"


def report_markdown_bytes(report: Mapping[str, Any]) -> bytes:
    """Serialize Markdown as UTF-8 bytes for an in-session download."""
    return report_markdown(report).encode("utf-8")
