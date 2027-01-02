from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from insightiq.analysis.engine import monthly_trend
from insightiq.questions.engine import (
    QueryPlan,
    QuestionError,
    execute_question,
    parse_question,
    validate_plan,
)


@pytest.mark.parametrize("prefix", ["", "monthly "])
def test_exact_integer_totals_and_unrepresentable_float_totals(prefix):
    frame = pd.DataFrame({"day": ["2025-01-01"] * 5, "value": [4 * 10**18 + 1] * 5})
    plan = parse_question(f"{prefix}sum value by day", frame)
    answer = execute_question(frame, plan, "Current version")
    assert answer.result_rows[0]["value"] == 20_000_000_000_000_000_005
    frame["value"] = 1e308
    with pytest.raises(QuestionError, match="numeric range"):
        execute_question(frame, plan, "Current version")


def test_explore_and_ask_group_earliest_month_without_timestamp_overflow():
    frame = pd.DataFrame(
        {"day": ["1677-09-30", "1677-10-01T00:30:00+01:00", "bad"], "amount": [2, 6, 9]}
    )
    for metric, query, expected in [(None, "rows", 2), (1, "average amount", 4)]:
        trend = monthly_trend(frame, 0, metric)
        assert trend["records"] == [{"month": "1677-09-01T00:00:00", "value": expected}]
        plan = parse_question(f"monthly {query} by day", frame)
        answer = execute_question(frame, plan, "Current version")
        assert answer.result_rows == [{"month": "1677-09", "value": expected}]
        assert answer.excluded_rows == 1


@pytest.fixture
def data() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "region": ["East", "East", "West", "West", None],
            "revenue": [10.0, 30.0, 20.0, None, 40.0],
            "price": [2.0, 4.0, 6.0, 8.0, 10.0],
            "quantity": [1.0, 2.0, 3.0, 4.0, 5.0],
            "order_date": [
                "2025-01-03",
                "2025-01-12",
                "2025-02-08",
                "2025-02-18",
                "bad-date",
            ],
        }
    )


@pytest.mark.parametrize(
    ("question", "operation", "aggregation"),
    [
        ("count rows by region", "group_aggregate", "count"),
        ("average revenue by region", "group_aggregate", "mean"),
        ("top 2 region by count", "top_categories", "count"),
        ("bottom 1 region by average of revenue", "top_categories", "mean"),
        ("bottom 1 region by average revenue", "top_categories", "mean"),
        ("monthly rows by order_date", "monthly_trend", "count"),
        ("monthly minimum revenue by order_date", "monthly_trend", "min"),
        ("correlation between price and quantity", "correlation", "count"),
        ("compare revenue by region", "group_aggregate", "mean"),
        ("What are the top 5 regions by count?", "top_categories", "count"),
        ("Could you show the average revenue for each region?", "group_aggregate", "mean"),
        ("What is the total revenue per region?", "group_aggregate", "sum"),
        ("How many rows are there by region?", "group_aggregate", "count"),
    ],
)
def test_supported_patterns_parse(data, question, operation, aggregation):
    plan = parse_question(question, data)
    assert plan.operation == operation
    assert plan.aggregation == aggregation


def test_group_and_top_answers_are_hand_checkable(data):
    count = execute_question(data, parse_question("count rows by region", data), "Current version")
    assert count.result_rows == [{"group": "East", "value": 2}, {"group": "West", "value": 2}]
    assert (count.valid_rows, count.excluded_rows) == (4, 1)

    mean = execute_question(
        data, parse_question("average revenue by region", data), "Uploaded original"
    )
    assert mean.result_rows == [{"group": "East", "value": 20.0}, {"group": "West", "value": 20.0}]
    assert mean.source_version == "Uploaded original"

    top = execute_question(data, parse_question("top 1 region by count", data), "Current version")
    assert top.result_rows == [{"group": "East", "value": 2}]

    count_values = execute_question(
        data, parse_question("count revenue by region", data), "Current version"
    )
    assert count_values.result_rows == [
        {"group": "East", "value": 2},
        {"group": "West", "value": 1},
    ]
    assert all(type(row["value"]) is int for row in count_values.result_rows)
    assert "numeric measures" in count_values.limitations


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        (
            "monthly rows by order_date",
            [{"month": "2025-01", "value": 2}, {"month": "2025-02", "value": 2}],
        ),
        (
            "monthly minimum revenue by order_date",
            [{"month": "2025-01", "value": 10.0}, {"month": "2025-02", "value": 20.0}],
        ),
        (
            "monthly maximum revenue by order_date",
            [{"month": "2025-01", "value": 30.0}, {"month": "2025-02", "value": 20.0}],
        ),
        (
            "monthly count revenue by order_date",
            [{"month": "2025-01", "value": 2.0}, {"month": "2025-02", "value": 1.0}],
        ),
    ],
)
def test_monthly_answers(data, question, expected):
    answer = execute_question(data, parse_question(question, data), "Current version")
    assert answer.result_rows == expected
    if "count revenue" in question:
        assert all(type(row["value"]) is int for row in answer.result_rows)
    assert answer.chart_kind == "line"
    expected_excluded = 1 if question == "monthly rows by order_date" else 2
    assert answer.excluded_rows == expected_excluded


def test_correlation_answer_and_limitation(data):
    answer = execute_question(
        data, parse_question("correlation between price and quantity", data), "Current version"
    )
    assert answer.result_rows[0]["paired_rows"] == 5
    assert answer.result_rows[0]["pearson_r"] == pytest.approx(1.0)
    assert "does not show" in answer.limitations
    assert answer.chart_kind == "none"


@pytest.mark.parametrize(
    "question",
    [
        "average missing by region",
        "average revenue by missing",
        "top 21 region by count",
        "top 2 region by median",
        "correlation between price and price",
        "__import__('os').system('echo unsafe')",
        "select * from data",
        "   ",
        "x" * 501,
    ],
)
def test_unsupported_or_ambiguous_questions_are_rejected(data, question):
    with pytest.raises(QuestionError):
        parse_question(question, data)


def test_unsupported_question_error_gives_concrete_examples(data):
    with pytest.raises(QuestionError, match="Supported forms include"):
        parse_question("Which region is doing well?", data)


def test_duplicate_column_label_is_ambiguous():
    frame = pd.DataFrame([["A", "B"]], columns=["region", "region"])
    with pytest.raises(QuestionError, match="more than one"):
        parse_question("count rows by region", frame)


def test_exact_plural_column_name_takes_precedence_over_singular_alias():
    frame = pd.DataFrame({"region": ["East"], "regions": ["West"]})

    plan = parse_question("count rows by regions", frame)

    assert plan.group_position == 1


def test_grouping_preserves_distinct_mixed_type_labels():
    frame = pd.DataFrame({"group": pd.Series([1, "1"], dtype=object), "value": [2.0, 4.0]})
    answer = execute_question(
        frame, parse_question("average value by group", frame), "Current version"
    )
    assert answer.result_rows == [{"group": "1", "value": 4.0}, {"group": 1, "value": 2.0}]


@pytest.mark.parametrize(
    "plan",
    [
        QueryPlan("unknown"),
        QueryPlan("group_aggregate", group_position=99),
        QueryPlan("group_aggregate", group_position=0, aggregation="unsupported"),
        QueryPlan("group_aggregate", group_position=1, value_position=0),
        QueryPlan("group_aggregate", group_position=0, aggregation="mean"),
        QueryPlan("monthly_trend", date_position=4, aggregation="mean"),
        QueryPlan("top_categories", group_position=0, order="sideways"),
        QueryPlan("top_categories", group_position=0, order=[]),
        QueryPlan("top_categories", group_position=0, limit=True),
        QueryPlan("correlation", value_position=0, second_position=0),
        QueryPlan("group_aggregate", group_position=0, date_position=1),
    ],
)
def test_invalid_plans_are_rejected(data, plan):
    with pytest.raises(QuestionError):
        validate_plan(plan, data)


def test_ui_answers_and_rejects_without_changing_data():
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    content = b"region,revenue\nEast,10\nEast,30\nWest,20\n"
    app.get("file_uploader")[0].upload("question.csv", content, "text/csv").run()
    app.button[0].click().run()
    app.session_state["insightiq_navigation"] = "Ask"
    app.run()
    assert app.session_state["insightiq_navigation"] == "Ask"
    before = app.session_state["insightiq_working_dataframe"].copy(deep=True)
    baseline_chart_count = len(app.get("plotly_chart"))

    next(
        widget
        for widget in app.text_input
        if widget.label == "Ask a question about the selected data"
    ).set_value("average revenue by region").run()
    next(button for button in app.button if button.label == "Get answer").click().run()
    assert not app.exception
    assert app.session_state["insightiq_navigation"] == "Ask"
    assert app.session_state["insightiq_question_answer"]["answer"].result_rows == [
        {"group": "East", "value": 20.0},
        {"group": "West", "value": 20.0},
    ]
    assert len(app.get("plotly_chart")) >= 1
    answered_chart_count = len(app.get("plotly_chart"))
    assert answered_chart_count > baseline_chart_count
    assert app.session_state["insightiq_working_dataframe"].equals(before)

    next(
        widget
        for widget in app.text_input
        if widget.label == "Ask a question about the selected data"
    ).set_value("drop table data").run()
    assert len(app.get("plotly_chart")) == baseline_chart_count
    next(button for button in app.button if button.label == "Get answer").click().run()
    assert not app.exception
    assert "insightiq_question_answer" not in app.session_state
    assert app.session_state["insightiq_working_dataframe"].equals(before)
    next(button for button in app.button if button.label == "Clear dataset").click().run()
    assert "insightiq_question_text" not in app.session_state
