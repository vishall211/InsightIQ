import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

from insightiq.analysis.engine import (
    AnalysisError,
    category_summary,
    missingness_summary,
    monthly_trend,
    numeric_correlations,
    numeric_summary,
)
from insightiq.ui.charts import PALETTE, style_chart


def test_numeric_summary_uses_finite_values_and_sample_standard_deviation() -> None:
    frame = pd.DataFrame({"value": [1.0, 2.0, 3.0, np.inf, None]})
    summary = numeric_summary(frame, 0)
    assert summary["valid_count"] == 3
    assert summary["missing_count"] == 1
    assert summary["non_finite_count"] == 1
    assert summary["mean"] == 2.0
    assert summary["median"] == 2.0
    assert summary["std_sample"] == 1.0
    assert summary["q1"] == 1.5
    assert summary["q3"] == 2.5
    assert frame["value"].iloc[3] == np.inf


def test_numeric_summary_empty_and_single_value_statistics() -> None:
    empty = numeric_summary(pd.DataFrame({"value": [None, None]}), 0)
    assert empty["valid_count"] == 0
    assert empty["mean"] is None
    one = numeric_summary(pd.DataFrame({"value": [5.0]}), 0)
    assert one["mean"] == 5.0
    assert one["std_sample"] is None


def test_missingness_uses_total_rows_and_handles_empty_frame() -> None:
    frame = pd.DataFrame({"a": [1, None, 3], "b": [None, None, None]})
    result = missingness_summary(frame)
    assert result[0]["missing_count"] == 1
    assert result[0]["denominator_rows"] == 3
    assert result[0]["missing_pct"] == pytest.approx(100 / 3)
    assert result[1]["missing_pct"] == 100
    assert missingness_summary(pd.DataFrame(columns=["a"]))[0]["missing_pct"] is None


def test_correlations_report_pair_counts_and_require_three_pairs() -> None:
    frame = pd.DataFrame({"x": [1, 2, 3, 4], "y": [2, 4, 6, 8], "z": [2, None, 6, None]})
    result = numeric_correlations(frame, [0, 1, 2])
    xy = next(item for item in result if item["left_position"] == 0 and item["right_position"] == 1)
    xz = next(item for item in result if item["left_position"] == 0 and item["right_position"] == 2)
    assert xy["paired_count"] == 4
    assert xy["pearson_r"] == pytest.approx(1.0)
    assert xz["paired_count"] == 2
    assert xz["pearson_r"] is None


def test_correlations_handle_constant_columns_and_duplicate_labels_by_position() -> None:
    frame = pd.DataFrame(
        [[1.0, 2.0, 4.0], [2.0, 4.0, 4.0], [3.0, 6.0, 4.0]], columns=["x", "x", "fixed"]
    )
    results = numeric_correlations(frame, [0, 1, 2])
    duplicate_pair = next(
        item for item in results if item["left_position"] == 0 and item["right_position"] == 1
    )
    constant_pair = next(item for item in results if item["right_position"] == 2)
    assert duplicate_pair["left_column"] == duplicate_pair["right_column"] == "x"
    assert duplicate_pair["pearson_r"] == pytest.approx(1.0)
    assert constant_pair["pearson_r"] is None
    assert constant_pair["paired_count"] == 3


def test_vectorized_correlations_match_pandas_for_pairwise_missing_and_non_finite_values() -> None:
    frame = pd.DataFrame(
        {
            "left": [1.0, 2.0, 3.0, 4.0, np.inf, None],
            "right": [2.0, None, 5.0, 8.0, 9.0, 10.0],
            "reverse": [10.0, 8.0, None, 4.0, 2.0, 1.0],
        }
    )
    for result in numeric_correlations(frame, [0, 1, 2]):
        pair = frame.iloc[:, [result["left_position"], result["right_position"]]]
        pair = pair.replace([np.inf, -np.inf], np.nan).dropna()
        expected = (
            pair.iloc[:, 0].corr(pair.iloc[:, 1])
            if len(pair) >= 3 and pair.iloc[:, 0].nunique() > 1 and pair.iloc[:, 1].nunique() > 1
            else None
        )
        assert result["paired_count"] == len(pair)
        if expected is None:
            assert result["pearson_r"] is None
        else:
            assert result["pearson_r"] == pytest.approx(expected)


def test_correlation_threshold_and_limit_keep_strongest_pairs_in_stable_order() -> None:
    values = np.arange(40, dtype=float)
    frame = pd.DataFrame(
        {
            "x": values,
            "y": values * 2,
            "z": values * -3,
            "weak": np.random.default_rng(4).normal(size=40),
        }
    )
    result = numeric_correlations(
        frame, [0, 1, 2, 3], min_pairs=30, min_abs_correlation=0.70, limit=2
    )
    assert [(item["left_position"], item["right_position"]) for item in result] == [(0, 1), (0, 2)]
    assert all(item["paired_count"] == 40 for item in result)


def test_correlations_preserve_small_variation_around_large_offsets():
    x = np.arange(40, dtype=float)
    frame = pd.DataFrame({"a": 1e12 + x, "b": 1e13 - 3 * x})
    frame.loc[3, "a"] = np.nan
    frame.loc[8, "b"] = np.inf
    for options in [{}, {"min_pairs": 30, "min_abs_correlation": 0.7, "limit": 2}]:
        result = numeric_correlations(frame, [0, 1], **options)
        assert result[0]["paired_count"] == 38
        assert result[0]["pearson_r"] == pytest.approx(-1)


def test_limited_correlations_work_across_column_blocks() -> None:
    values = np.arange(90, dtype=float)
    frame = pd.DataFrame({f"measure_{position}": values * (position + 1) for position in range(70)})
    results = numeric_correlations(
        frame, list(range(70)), min_pairs=30, min_abs_correlation=0.70, limit=2
    )
    assert [(item["left_position"], item["right_position"]) for item in results] == [(0, 1), (0, 2)]

    rng = np.random.default_rng(2026)
    independent = pd.DataFrame(rng.normal(size=(100, 70)))
    signal = rng.normal(size=100)
    independent.iloc[:, 32] = signal
    independent.iloc[:, 69] = signal * 2
    cross_block = numeric_correlations(
        independent,
        list(range(70)),
        min_pairs=30,
        min_abs_correlation=0.70,
        limit=2,
    )
    assert [(item["left_position"], item["right_position"]) for item in cross_block] == [(32, 69)]


def test_correlations_support_empty_frames_and_nullable_numeric_columns() -> None:
    empty = pd.DataFrame({"left": pd.Series(dtype="float64"), "right": pd.Series(dtype="float64")})
    results = numeric_correlations(empty, [0, 1])
    assert results == [
        {
            "left_position": 0,
            "left_column": "left",
            "right_position": 1,
            "right_column": "right",
            "paired_count": 0,
            "pearson_r": None,
            "method": "Pearson correlation; descriptive association only",
        }
    ]
    nullable = pd.DataFrame(
        {
            "left": pd.Series([1, 2, 3, 4], dtype="Int64"),
            "right": pd.Series([2, 4, 6, 8], dtype="Int64"),
        }
    )
    assert numeric_correlations(nullable, [0, 1])[0]["pearson_r"] == pytest.approx(1.0)


def test_category_summary_counts_missing_and_groups_chart_tail() -> None:
    frame = pd.DataFrame({"group": ["A", "A", "B", "C", None], "value": [2.0, 4.0, 10.0, 8.0, 5.0]})
    result = category_summary(frame, 0, 1, limit=2)
    assert result["missing_category_count"] == 1
    assert result["other_category_count"] == 1
    assert result["records"][0] == {
        "category": "A",
        "count": 2,
        "metric_count": 2,
        "mean": 3.0,
        "median": 3.0,
    }
    assert frame["group"].iloc[-1] is None


def test_monthly_trend_groups_by_utc_calendar_month_and_counts_exclusions() -> None:
    frame = pd.DataFrame(
        {
            "date": ["2025-01-02", "2025-01-20", "2025-02-01", "invalid"],
            "sales": [3.0, 9.0, None, 2.0],
        }
    )
    result = monthly_trend(frame, 0)
    assert result["valid_date_count"] == 3
    assert result["excluded_count"] == 1
    assert [item["value"] for item in result["records"]] == [2.0, 1.0]
    average = monthly_trend(frame, 0, 1)
    assert average["excluded_count"] == 2
    assert [item["value"] for item in average["records"]] == [6.0]


def test_unsuitable_columns_raise_actionable_errors() -> None:
    frame = pd.DataFrame({"text": ["a", "b"], "number": [1.0, 2.0]})
    with pytest.raises(AnalysisError, match="numeric column"):
        numeric_summary(frame, 0)
    with pytest.raises(AnalysisError, match="Correlation requires numeric"):
        numeric_correlations(frame, [0, 1])
    with pytest.raises(AnalysisError, match="categorical column"):
        category_summary(frame, 1)
    with pytest.raises(AnalysisError, match="Selected column is no longer available"):
        numeric_summary(frame, 9)


def test_shared_chart_style_sets_consistent_interactive_layout() -> None:
    figure = style_chart(go.Figure(go.Bar(x=["A"], y=[2])))
    assert figure.layout.hovermode == "closest"
    assert figure.layout.font.color == PALETTE["text"]
    assert figure.layout.colorway[0] == PALETTE["primary"]
    assert figure.layout.plot_bgcolor == PALETTE["surface"]
