import pandas as pd
import pytest

from insightiq.cleaning.engine import (
    CleaningError,
    cleaned_csv_bytes,
    preview_operation,
    preview_plan,
)
from insightiq.cleaning.recommendations import build_recommendations


def test_remove_duplicate_preview_does_not_mutate_input() -> None:
    original = pd.DataFrame({"item": ["pen", "pen", "paper"], "count": [2, 2, 1]})
    preview = preview_operation(original, "remove_duplicates")
    assert preview.dataframe.shape == (2, 2)
    assert preview.rows_before == 3
    assert preview.rows_after == 2
    assert original.shape == (3, 2)


def test_fill_missing_with_mean_is_preview_only_and_records_value() -> None:
    original = pd.DataFrame({"amount": [2.0, None, 4.0]})
    preview = preview_operation(original, "fill_missing", column_position=0, strategy="mean")
    assert preview.dataframe["amount"].tolist() == [2.0, 3.0, 4.0]
    assert preview.missing_before == 1
    assert preview.missing_after == 0
    assert original["amount"].isna().sum() == 1
    assert preview.operation["fill_value"] == 3.0


def test_parse_numeric_and_date_report_coercions() -> None:
    numeric = pd.DataFrame({"value": ["1", "invalid", "3"]})
    numeric_preview = preview_operation(numeric, "parse_numeric", column_position=0)
    assert numeric_preview.operation["values_coerced_to_missing"] == 1
    assert numeric_preview.changed_cells == 3
    assert numeric_preview.dataframe["value"].isna().sum() == 1
    assert numeric["value"].iloc[1] == "invalid"

    dates = pd.DataFrame({"event": ["2025-01-01", "bad"]})
    date_preview = preview_operation(dates, "parse_datetime", column_position=0)
    assert date_preview.operation["values_coerced_to_missing"] == 1
    assert date_preview.changed_cells == 2
    assert date_preview.dataframe["event"].isna().sum() == 1


def test_category_mapping_is_explicit_and_missing_values_remain() -> None:
    original = pd.DataFrame({"region": ["north", "North", None]})
    preview = preview_operation(
        original,
        "map_category",
        column_position=0,
        source_value="north",
        target_value="North",
    )
    assert preview.dataframe["region"].iloc[:2].tolist() == ["North", "North"]
    assert pd.isna(preview.dataframe["region"].iloc[2])
    assert preview.changed_cells == 1
    assert original["region"].iloc[0] == "north"


def test_category_mapping_preserves_unrelated_excel_types_and_csv_quoting():
    frame = pd.DataFrame({"region": ["East", 42, None, "west"]})
    preview = preview_operation(
        frame, "map_category", column_position=0, source_value="East", target_value="East, HQ"
    )
    assert preview.dataframe.iloc[1, 0] == 42
    assert preview.changed_cells == 1
    assert cleaned_csv_bytes(preview.dataframe) == b'region\n"East, HQ"\n42\n""\nwest\n'


def test_invalid_cleaning_choices_raise_actionable_errors() -> None:
    with pytest.raises(CleaningError, match="Choose a column"):
        preview_operation(pd.DataFrame({"label": [None]}), "fill_missing")
    with pytest.raises(CleaningError, match="Choose mean, median, mode"):
        preview_operation(
            pd.DataFrame({"label": ["a", None]}),
            "fill_missing",
            column_position=0,
            strategy="unknown",
        )
    with pytest.raises(CleaningError, match="numeric columns"):
        preview_operation(
            pd.DataFrame({"label": ["a", None]}),
            "fill_missing",
            column_position=0,
            strategy="mean",
        )
    with pytest.raises(CleaningError, match="no non-missing values"):
        preview_operation(
            pd.DataFrame({"label": [None, None]}),
            "fill_missing",
            column_position=0,
            strategy="mode",
        )
    with pytest.raises(CleaningError, match="no longer exists"):
        preview_operation(
            pd.DataFrame({"label": ["a"]}),
            "map_category",
            column_position=0,
            source_value="missing",
            target_value="b",
        )


def test_empty_mean_or_numeric_parse_and_noop_operations_are_rejected() -> None:
    with pytest.raises(CleaningError, match="finite non-missing values"):
        preview_operation(
            pd.DataFrame({"amount": [None, None]}),
            "fill_missing",
            column_position=0,
            strategy="mean",
        )
    with pytest.raises(CleaningError, match="no non-missing values to parse"):
        preview_operation(pd.DataFrame({"amount": [None]}), "parse_numeric", column_position=0)
    with pytest.raises(CleaningError, match="No non-missing values could be parsed"):
        preview_operation(
            pd.DataFrame({"amount": ["bad", None]}), "parse_numeric", column_position=0
        )
    with pytest.raises(CleaningError, match="No exact duplicate rows"):
        preview_operation(pd.DataFrame({"item": ["pen", "paper"]}), "remove_duplicates")
    with pytest.raises(CleaningError, match="different from the source"):
        preview_operation(
            pd.DataFrame({"region": ["North", None]}),
            "map_category",
            column_position=0,
            source_value="North",
            target_value="North",
        )


def test_constant_fill_supports_numeric_columns_without_mutating_input() -> None:
    original = pd.DataFrame({"amount": [1.0, None]})
    preview = preview_operation(
        original, "fill_missing", column_position=0, strategy="constant", value="unknown"
    )
    assert preview.dataframe.iloc[1, 0] == "unknown"
    assert original.iloc[1, 0] is None or pd.isna(original.iloc[1, 0])
    assert preview.changed_cells == 1


def test_cleaned_csv_export_matches_frame_without_index_column() -> None:
    cleaned = pd.DataFrame({"name": ["pen", "paper"], "count": [2, 1]})
    assert cleaned_csv_bytes(cleaned) == b"name,count\npen,2\npaper,1\n"


def test_recommendations_are_explainable_and_do_not_autoremove_outliers() -> None:
    frame = pd.DataFrame(
        {
            "amount": [10.0, 12.0, 11.0, 500.0, None],
            "region": ["East", "east ", "East", "West", "West"],
        }
    )
    result = build_recommendations(frame)
    labels = [suggestion["label"] for suggestion in result["suggestions"]]
    assert any("Map region value" in label for label in labels)
    assert any("Fill missing amount" in label for label in labels)
    assert any(note["column"] == "amount" for note in result["review_notes"])
    assert frame["region"].iloc[1] == "east "


def test_combined_plan_is_sequential_and_does_not_mutate_input() -> None:
    original = pd.DataFrame(
        {"region": ["East", "east ", "West", "West"], "amount": [1.0, 1.0, None, 3.0]}
    )
    recommendations = build_recommendations(original)
    preview = preview_plan(original, [item["step"] for item in recommendations["suggestions"]])
    assert len(preview.operations) == len(recommendations["suggestions"])
    assert preview.rows_after == 3
    assert preview.missing_after == 0
    assert original.shape[0] == 4
    assert pd.isna(original["amount"].iloc[2])


def test_empty_combined_plan_is_rejected() -> None:
    with pytest.raises(CleaningError, match="Select at least one"):
        preview_plan(pd.DataFrame({"item": ["unique"]}), [])
