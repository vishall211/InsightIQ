from pathlib import Path

from insightiq.ingestion.loader import MAX_UPLOAD_BYTES, load_dataset
from insightiq.quality.engine import investigate_quality
from insightiq.questions.engine import execute_question, parse_question


def test_sample_dataset_is_under_limit_and_exercises_quality_checks() -> None:
    path = Path(__file__).parents[1] / "dataset" / "insightiq_sample.csv"
    content = path.read_bytes()
    assert len(content) < MAX_UPLOAD_BYTES

    loaded = load_dataset(path.name, content)
    report = investigate_quality(loaded.dataframe, loaded.source_duplicate_columns)
    issues = {finding["issue"] for finding in report["findings"]}

    assert loaded.dataframe.shape[0] == 33_191
    assert loaded.source_duplicate_columns == ("region",)
    assert int(loaded.dataframe.duplicated().sum()) == 191
    assert {
        "Missing values",
        "Duplicate rows",
        "Duplicate column name",
        "Constant column",
        "High-cardinality column",
        "Possible mixed date values",
        "Possible mixed numeric types",
        "Category spelling variants",
        "Outlier candidates",
    } <= issues


def test_validation_sample_exercises_edge_cases_and_hand_checkable_questions() -> None:
    path = Path(__file__).parents[1] / "dataset" / "insightiq_validation_sample.csv"
    content = path.read_bytes()
    assert len(content) < MAX_UPLOAD_BYTES

    loaded = load_dataset(path.name, content)
    frame = loaded.dataframe
    assert frame.shape == (8, 5)
    assert int(frame.duplicated().sum()) == 1
    assert frame["order_date"].isna().sum() == 1
    assert frame["region"].isna().sum() == 0  # a whitespace-only category is preserved
    assert frame["revenue"].dtype == "object"  # mixed numeric/text values need review

    quality = investigate_quality(frame, loaded.source_duplicate_columns)
    issues = {finding["issue"] for finding in quality["findings"]}
    assert {
        "Missing values",
        "Duplicate rows",
        "Possible mixed date values",
        "Possible mixed numeric types",
        "Category spelling variants",
    } <= issues

    counts = execute_question(
        frame, parse_question("count rows by region", frame), "Current version"
    )
    assert counts.valid_rows == 8
    assert "only spaces" in counts.limitations
    assert "4 groups for region" in counts.summary
    assert counts.excluded_rows == 0
    assert counts.result_rows == [
        {"group": "South", "value": 4},
        {"group": "North", "value": 2},
        {"group": " north ", "value": 1},
        {"group": " ", "value": 1},
    ]

    monthly = execute_question(
        frame, parse_question("monthly rows by order_date", frame), "Current version"
    )
    assert monthly.valid_rows == 6
    assert monthly.excluded_rows == 2
    assert monthly.result_rows == [
        {"month": "2026-01", "value": 2},
        {"month": "2026-02", "value": 2},
        {"month": "2026-03", "value": 2},
    ]
