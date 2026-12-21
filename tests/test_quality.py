import pandas as pd

from insightiq.profiling.engine import profile_dataframe
from insightiq.quality.engine import investigate_quality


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
