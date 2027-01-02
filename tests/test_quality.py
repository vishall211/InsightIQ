import pandas as pd
import pytest

from insightiq.profiling.engine import profile_dataframe
from insightiq.quality.engine import investigate_quality


@pytest.mark.parametrize(
    "missing,level", [(9, "low"), (10, "medium"), (49, "medium"), (50, "high")]
)
def test_severity_boundaries(missing, level):
    frame = pd.DataFrame({"v": [None] * missing + list(range(100 - missing))})
    finding = next(
        f for f in investigate_quality(frame)["findings"] if f["issue"] == "Missing values"
    )
    assert (finding["percentage"], finding["denominator_rows"], finding["severity"]) == (
        missing,
        100,
        level,
    )


def test_weighted_score_and_renormalization():
    frame = pd.DataFrame({"v": [1, 1, 1, 100, None], "label": ["A", "A", "a", "B", "C"]})
    report = investigate_quality(frame)
    assert report["score_components"] == {
        "completeness": 90,
        "row_uniqueness": 80,
        "type_parse_integrity": 100,
        "category_consistency": 80,
        "outlier_share": 80,
    }
    assert report["score"] == 87.5
    sparse = investigate_quality(pd.DataFrame({"v": [1, None]}))
    assert sparse["score"] == round((35 * 50 + 20 * 100 + 20 * 100) / 75, 1)


def test_mixed_excel_dates_do_not_turn_numbers_into_epoch_timestamps():
    from insightiq.analysis.engine import monthly_trend
    from insightiq.cleaning.engine import preview_operation
    from insightiq.questions.engine import execute_question, parse_question

    frame = pd.DataFrame({"day": [42, "2024-03-10", pd.Timestamp("2024-03-11"), "bad", None]})
    report = investigate_quality(frame)
    assert report["profiles"][0]["invalid_date"] == 2
    assert report["score_components"]["type_parse_integrity"] == 50
    preview = preview_operation(frame, "parse_datetime", column_position=0)
    assert preview.operation["values_coerced_to_missing"] == 2
    assert pd.isna(preview.dataframe.iloc[0, 0])
    assert monthly_trend(frame, 0)["records"] == [{"month": "2024-03-01T00:00:00", "value": 2}]
    answer = execute_question(
        frame, parse_question("monthly rows by day", frame), "Current version"
    )
    assert answer.result_rows == [{"month": "2024-03", "value": 2}]
    assert answer.excluded_rows == 3


def test_profile_numeric_categorical_and_date_columns() -> None:
    frame = pd.DataFrame(
        {
            "amount": [1, 2, 3, None],
            "region": ["East", "East", "West", "West"],
            "day": ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04"],
        }
    )
    profile = profile_dataframe(frame)
    assert [item["kind"] for item in profile] == ["numeric", "categorical", "date"]
    assert profile[0]["mean"] == 2.0
    assert profile[0]["missing"] == 1
    assert profile[1]["distinct"] == 2
    assert profile[2]["earliest"].startswith("2025-01-01")


def test_mostly_valid_date_column_keeps_date_profile_and_counts_bad_dates() -> None:
    profile = profile_dataframe(pd.DataFrame({"event_date": ["2025-01-01", "2025-01-02", "bad"]}))[
        0
    ]
    assert profile["kind"] == "date"
    assert profile["parseable"] == 2
    assert profile["invalid_date"] == 1


def test_quality_findings_and_score_are_explainable() -> None:
    frame = pd.DataFrame(
        {
            "mixed_number": ["1", "2", "bad", "4", "5"],
            "region": ["East", " east ", "West", "West", "West"],
            "constant": ["x", "x", "x", "x", "x"],
            "outlier": [1, 1, 1, 1, 100],
        }
    )
    frame.loc[5] = frame.loc[0]
    report = investigate_quality(frame, ("region",))
    issues = {finding["issue"] for finding in report["findings"]}
    assert {
        "Possible mixed numeric types",
        "Category spelling variants",
        "Constant column",
        "Outlier candidates",
        "Duplicate rows",
        "Duplicate column name",
    } <= issues
    constant_finding = next(f for f in report["findings"] if f["issue"] == "Constant column")
    assert constant_finding["severity"] == "informational"
    category_finding = next(
        f for f in report["findings"] if f["issue"] == "Category spelling variants"
    )
    assert category_finding["affected_rows"] == 3
    assert category_finding["denominator_rows"] == len(frame)
    assert 0 <= report["score"] <= 100
    assert abs(sum(report["score_weights"].values()) - 1) < 1e-9
    assert all(
        "denominator_rows" in finding and "method" in finding for finding in report["findings"]
    )


def test_high_cardinality_is_a_candidate_and_duplicate_labels_are_safe() -> None:
    frame = pd.DataFrame([[f"id-{n}", n] for n in range(50)], columns=["identifier", "identifier"])
    report = investigate_quality(frame)
    assert any(f["issue"] == "High-cardinality column" for f in report["findings"])
    assert len(profile_dataframe(frame)) == 2


def test_empty_and_single_row_frames_have_defined_profiles_and_score() -> None:
    empty_report = investigate_quality(pd.DataFrame())
    assert empty_report["score"] is None
    assert profile_dataframe(pd.DataFrame({"empty": pd.Series(dtype="float64")}))[0]["missing"] == 0
    one_row = investigate_quality(pd.DataFrame({"value": [7]}))
    assert one_row["score"] is not None
    assert one_row["score_components"]["outlier_share"] is None


def test_plain_categories_are_not_mistaken_for_type_errors_and_infinity_is_reported() -> None:
    report = investigate_quality(
        pd.DataFrame({"region": ["North", "South", "North"], "amount": [1.0, float("inf"), 3.0]})
    )
    assert any(f["issue"] == "Invalid numerical values" for f in report["findings"])

    categorical_only = investigate_quality(pd.DataFrame({"region": ["North", "South"]}))
    assert categorical_only["score_components"]["type_parse_integrity"] is None


def test_rare_categories_beyond_top_ten_and_sparse_dates():
    common = [f"common{i}" for i in range(10)] * 5
    rare = [f"rare{i}" for i in range(30)]
    frame = pd.DataFrame({"label": common + rare, "date": [None] * 78 + ["2024-02-29", "bad"]})
    labels, dates = profile_dataframe(frame)
    assert len(labels["top_values"]) == 10
    assert len(labels["rare_values"]) == 20
    assert all(item["value"] in rare and item["count"] == 1 for item in labels["rare_values"])
    assert (dates["missing"], dates["parseable"], dates["invalid_date"]) == (78, 1, 1)
