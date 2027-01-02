import json

import pandas as pd

from insightiq.ingestion.loader import load_dataset
from insightiq.insights.engine import generate_insights
from insightiq.quality.engine import investigate_quality
from insightiq.reporting.engine import (
    build_session_report,
    report_json_bytes,
    report_markdown,
    report_markdown_bytes,
)


def _report(frame: pd.DataFrame, *, source: str = "Current version", revision: int = 0):
    return build_session_report(
        frame,
        filename="sales.csv",
        sheet_name=None,
        source_version=source,
        source_revision=revision,
        quality=investigate_quality(frame),
        cleaning_history=[
            {
                "operation": {"action": "fill_missing", "column": "amount"},
                "rows_before": len(frame),
                "rows_after": len(frame),
                "columns_before": frame.shape[1],
                "columns_after": frame.shape[1],
                "missing_before": 1,
                "missing_after": 0,
            }
        ],
        insights=generate_insights(frame, source_version=source, source_revision=revision),
    )


def test_report_exports_aggregate_values_for_selected_version_without_rows_or_bytes():
    frame = pd.DataFrame({"amount": [2.0, None, 6.0], "region": ["East", "West", "East"]})
    report = _report(frame, revision=2)
    content = report_json_bytes(report)
    decoded = json.loads(content)

    assert decoded["overview"]["source_version"] == "Current version"
    assert decoded["overview"]["working_revision"] == 2
    assert decoded["overview"]["rows"] == 3
    quality = investigate_quality(frame)
    assert decoded["quality"]["score_components"] == quality["score_components"]
    assert decoded["quality"]["score_weights"] == quality["score_weights"]
    assert "| Completeness | 83.3 |" in report_markdown(report)
    assert "| Missing values | amount | 1 | 3 | medium |" in report_markdown(report)
    assert decoded["selected_analysis"]["missingness"][0]["missing_count"] == 1
    assert decoded["cleaning_history"][0]["operation"]["action"] == "fill_missing"
    assert decoded["insights"]
    assert "source_rows" not in decoded
    assert "source_bytes" not in decoded
    assert b"2.0,East" not in content
    assert report_markdown_bytes(report).endswith(b"\n")
    assert "1 of 3" in report_markdown(report)


def test_original_report_has_no_working_history_and_zero_row_sections_are_explicit():
    frame = pd.DataFrame({"amount": pd.Series(dtype="float64")})
    report = _report(frame, source="Uploaded original", revision=99)

    assert report["overview"]["working_revision"] == 0
    assert report["cleaning_history"] == []
    assert report["selected_analysis"]["missingness"][0]["missing_pct"] is None
    markdown = report_markdown(report)
    assert "No approved cleaning operations" in markdown
    assert "percentages are undefined for zero rows" in markdown


def test_report_markdown_escapes_user_labels_and_json_is_strict():
    frame = pd.DataFrame({"amount|[click](https://example.invalid)\nnext <raw>": [1.0, 2.0]})
    report = _report(frame)

    markdown = report_markdown(report)
    assert "amount\\|\\[click\\](https://example.invalid) next &lt;raw&gt;" in markdown
    assert (
        json.loads(report_json_bytes(report))["selected_analysis"]["column_profiles"][0]["column"]
        == "amount|[click](https://example.invalid)\nnext <raw>"
    )


def test_report_with_empty_analysis_sections_is_valid():
    frame = pd.DataFrame(index=range(2))
    report = _report(frame)

    assert report["selected_analysis"]["column_profiles"] == []
    assert report["insights"] == []
    assert "No columns are available" in report_markdown(report)
    assert "No findings met the documented rules" in report_markdown(report)


def test_clean_and_dirty_csv_reports_preserve_input_and_missing_counts():
    header = b"region,amount,day,units\n"
    clean = b"East,20,2024-02-29,2\nWest,30,2024-03-01,3\n"
    dirty = clean * 2 + (
        b" EAST ,oops,2024-02-30,\neast,-5000000,unknown,0\n"
        b',,,\n"West, Coast","1,234",01/02/03,99\n'
    )
    for rows, count, missing in [(clean, 2, 0), (dirty, 8, 5)]:
        frame = load_dataset("sales.csv", header + rows).dataframe
        original = frame.copy(deep=True)
        report = _report(frame, source="Uploaded original")
        decoded = json.loads(report_json_bytes(report))
        quality = investigate_quality(frame)
        cached = generate_insights(
            frame, profile=quality["profiles"], source_version="Uploaded original"
        )
        assert cached == generate_insights(frame, source_version="Uploaded original")
        assert json.loads(json.dumps([item.as_dict() for item in cached])) == decoded["insights"]
        assert decoded["overview"]["rows"] == count
        fields = decoded["selected_analysis"]["missingness"]
        assert sum(field["missing_count"] for field in fields) == missing
        assert report_markdown_bytes(report)
        pd.testing.assert_frame_equal(frame, original)
