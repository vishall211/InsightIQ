from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest


def test_csv_upload_preview_and_clear_session() -> None:
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    app.get("file_uploader")[0].upload(
        "sample.csv", b"item,count\npen,3\npaper,5\n", "text/csv"
    ).run()
    app.button[0].click().run()

    assert not app.exception
    assert app.session_state["insightiq_dataset"].dataframe.shape == (2, 2)
    assert app.session_state["insightiq_upload_bytes"] == b"item,count\npen,3\npaper,5\n"
    assert [metric.value for metric in app.metric[:2]] == ["2", "2"]
    assert "Dataset preview" in [header.value for header in app.subheader]
    assert any(metric.label == "Data quality score (heuristic)" for metric in app.metric)
    assert "Data profile" in [header.value for header in app.subheader]
    assert "Data quality" in [header.value for header in app.subheader]

    next(button for button in app.button if button.label == "Clear dataset").click().run()
    assert "insightiq_dataset" not in app.session_state
    assert "insightiq_upload_bytes" not in app.session_state
    assert app.get("file_uploader")[0].value is None


def test_malformed_csv_upload_shows_actionable_error_without_loading_data() -> None:
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    app.get("file_uploader")[0].upload("bad.csv", b"a,b\n1,2,3\n", "text/csv").run()
    next(button for button in app.button if button.label == "Load dataset").click().run()

    assert any("Could not parse" in item.value for item in app.error)
    assert "insightiq_dataset" not in app.session_state
    assert not app.exception


def test_cleaning_preview_approval_undo_preserve_original() -> None:
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    content = b"item,count\npen,2\npen,2\npaper,1\n"
    app.get("file_uploader")[0].upload("duplicates.csv", content, "text/csv").run()
    app.button[0].click().run()

    original = app.session_state["insightiq_dataset"].dataframe
    assert original.shape[0] == 3
    assert app.session_state["insightiq_working_dataframe"].shape[0] == 3
    next(button for button in app.button if button.label == "Preview cleaning change").click().run()
    assert app.session_state["insightiq_working_dataframe"].shape[0] == 3
    assert app.session_state["insightiq_cleaning_preview"]["preview"].dataframe.shape[0] == 2
    next(button for button in app.button if button.label == "Reject preview").click().run()
    assert "insightiq_cleaning_preview" not in app.session_state
    assert app.session_state["insightiq_working_dataframe"].shape[0] == 3

    next(button for button in app.button if button.label == "Preview cleaning change").click().run()

    next(button for button in app.button if button.label == "Approve and apply").click().run()
    assert app.session_state["insightiq_working_dataframe"].shape[0] == 2
    assert app.session_state["insightiq_dataset"].dataframe.shape[0] == 3
    assert app.session_state["insightiq_upload_bytes"] == content
    assert len(app.session_state["insightiq_cleaning_history"]) == 1
    assert app.session_state["insightiq_cleaning_history"][0]["columns_before"] == 2
    assert len(app.get("download_button")) == 4

    next(button for button in app.button if button.label == "Undo last operation").click().run()
    assert app.session_state["insightiq_working_dataframe"].shape[0] == 3
    assert app.session_state["insightiq_dataset"].dataframe.shape[0] == 3
    assert app.session_state["insightiq_cleaning_history"] == []


def test_fill_missing_is_approved_on_working_copy_only() -> None:
    from insightiq.app import DERIVED_CACHE_KEY, REVISION_KEY, UPLOAD_GENERATION_KEY
    from insightiq.insights.engine import INSIGHT_RULE_VERSION

    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    content = b"amount,region\n1,East\n,West\n3,East\n"
    app.get("file_uploader")[0].upload("missing.csv", content, "text/csv").run()
    app.button[0].click().run()
    original = app.session_state["insightiq_dataset"].dataframe
    generation = app.session_state[UPLOAD_GENERATION_KEY]
    initial_key = (generation, "working", 0, INSIGHT_RULE_VERSION)
    assert any(
        item.kind == "missingness" for item in app.session_state[DERIVED_CACHE_KEY][initial_key]
    )

    next(item for item in app.selectbox if item.label == "Cleaning operation").select(
        "Fill missing values"
    ).run()
    next(item for item in app.selectbox if item.label == "Column").select(0).run()
    next(item for item in app.selectbox if item.label == "Fill strategy").select("mean").run()
    next(button for button in app.button if button.label == "Preview cleaning change").click().run()
    assert app.session_state["insightiq_cleaning_preview"]["preview"].dataframe.iloc[1, 0] == 2
    assert app.session_state["insightiq_working_dataframe"].iloc[1, 0] != 2

    next(button for button in app.button if button.label == "Approve and apply").click().run()
    assert app.session_state["insightiq_working_dataframe"].iloc[1, 0] == 2
    assert pd.isna(original.iloc[1, 0])
    revised_key = (generation, "working", 1, INSIGHT_RULE_VERSION)
    assert app.session_state[REVISION_KEY] == 1
    assert initial_key not in app.session_state[DERIVED_CACHE_KEY]
    assert revised_key in app.session_state[DERIVED_CACHE_KEY]
    assert not any(
        item.kind == "missingness" for item in app.session_state[DERIVED_CACHE_KEY][revised_key]
    )


def test_automated_plan_preview_discard_apply_and_undo_preserve_original() -> None:
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    content = b"region,amount\nEast,1\neast ,1\nWest,\nWest,3\n"
    app.get("file_uploader")[0].upload("quality.csv", content, "text/csv").run()
    app.button[0].click().run()
    original = app.session_state["insightiq_dataset"].dataframe

    next(
        button for button in app.button if button.label == "Preview selected recommendations"
    ).click().run()
    pending = app.session_state["insightiq_auto_cleaning_preview"]
    assert len(pending["preview"].operations) >= 2
    assert app.session_state["insightiq_working_dataframe"].shape[0] == 4

    next(
        button for button in app.button if button.label == "Discard recommendation preview"
    ).click().run()
    assert "insightiq_auto_cleaning_preview" not in app.session_state
    assert app.session_state["insightiq_working_dataframe"].shape[0] == 4

    next(
        button for button in app.button if button.label == "Preview selected recommendations"
    ).click().run()
    next(
        button for button in app.button if button.label == "Apply all selected recommendations"
    ).click().run()
    cleaned = app.session_state["insightiq_working_dataframe"]
    assert cleaned.shape[0] == 3
    assert cleaned["amount"].isna().sum() == 0
    assert app.session_state["insightiq_dataset"].dataframe.equals(original)
    assert app.session_state["insightiq_upload_bytes"] == content
    assert len(app.session_state["insightiq_cleaning_history"]) == 1
    assert len(app.session_state["insightiq_cleaning_history"][0]["operation"]["steps"]) >= 2

    next(button for button in app.button if button.label == "Undo last operation").click().run()
    assert app.session_state["insightiq_working_dataframe"].shape[0] == 4
    assert app.session_state["insightiq_dataset"].dataframe.equals(original)


def test_changing_cleaning_choices_invalidates_pending_approvals():
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    content = b"region,amount\nEast,1\nEast,1\nWest,\nWest,3\n"
    app.get("file_uploader")[0].upload("sales.csv", content, "text/csv").run()

    def click(label):
        next(button for button in app.button if button.label == label).click().run()
        assert not app.exception

    click("Load dataset")
    click("Preview cleaning change")
    assert "Approve and apply" in [b.label for b in app.button]
    next(w for w in app.selectbox if w.label == "Cleaning operation").select(
        "Fill missing values"
    ).run()
    assert "Approve and apply" not in [b.label for b in app.button]
    click("Preview selected recommendations")
    assert "Apply all selected recommendations" in [b.label for b in app.button]
    next(w for w in app.checkbox if "Remove exact duplicate rows" in w.label).uncheck().run()
    assert not app.exception
    assert "Apply all selected recommendations" not in [b.label for b in app.button]
    assert not app.session_state["insightiq_cleaning_history"]
    pd.testing.assert_frame_equal(
        app.session_state["insightiq_working_dataframe"],
        app.session_state["insightiq_dataset"].dataframe,
    )


def test_eda_ui_renders_charts_and_allows_original_source_selection() -> None:
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    content = (
        b"date,group,amount,cost\n"
        b"2025-01-03,A,2,1\n"
        b"2025-01-12,A,4,2\n"
        b"2025-02-08,B,10,5\n"
        b"2025-02-18,B,12,6\n"
        b"2025-03-01,,8,4\n"
    )
    app.get("file_uploader")[0].upload("eda.csv", content, "text/csv").run()
    app.button[0].click().run()

    assert not app.exception
    assert "Explore your data" in [header.value for header in app.subheader]
    assert len(app.get("plotly_chart")) >= 4
    assert any(item.label == "What would you like to compare?" for item in app.selectbox)
    next(item for item in app.selectbox if item.label == "What would you like to compare?").select(
        "See how numbers move together"
    ).run()
    assert not app.exception
    assert len(app.get("plotly_chart")) >= 4
    assert (
        next(
            item for item in app.selectbox if item.label == "What would you like to compare?"
        ).value
        == "See how numbers move together"
    )
    app.session_state["insightiq_analysis_version"] = "Uploaded original"
    app.run()
    assert not app.exception
    assert app.session_state["insightiq_analysis_version"] == "Uploaded original"


def test_constant_columns_and_large_integer_results_do_not_mislead():
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    content = b"region,amount,units\n" + b"East,4000000000000000001,2\n" * 5
    app.get("file_uploader")[0].upload("large.csv", content, "text/csv").run()
    app.button[0].click().run()
    next(w for w in app.selectbox if w.label == "What would you like to compare?").select(
        "See how numbers move together"
    ).run()
    assert not app.exception
    assert any("No pair has three usable rows" in item.value for item in app.info)
    next(w for w in app.text_input if w.label.startswith("Ask a question")).set_value(
        "sum amount by region"
    ).run()
    next(b for b in app.button if b.label == "Get answer").click().run()
    assert not app.exception
    assert any("Chart omitted" in item.value for item in app.caption)
    assert any("20000000000000000005" in grid.value.to_string() for grid in app.dataframe)


def test_theme_choices_and_dashboard_sections_are_available() -> None:
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    appearance = next(item for item in app.selectbox if item.label == "Appearance")
    assert appearance.value == "System"
    assert appearance.options == ["System", "Light", "Dark"]

    app.get("file_uploader")[0].upload("theme.csv", b"amount,group\n3,A\n5,B\n", "text/csv").run()
    app.button[0].click().run()
    assert not app.exception
    assert [
        tab.label for tab in app.get("tab") if tab.label in {"Overview", "Explore", "Ask", "Clean"}
    ] == [
        "Overview",
        "Explore",
        "Ask",
        "Clean",
    ]

    appearance = next(item for item in app.selectbox if item.label == "Appearance")
    appearance.select("Dark").run()
    assert app.session_state["insightiq_theme"] == "Dark"
    assert not app.exception


def test_chart_palette_respects_explicit_and_system_theme() -> None:
    from insightiq.app import DARK_PALETTE, PALETTE, _select_chart_palette

    assert _select_chart_palette("Light", "dark") == PALETTE
    assert _select_chart_palette("Dark", "light") == DARK_PALETTE
    assert _select_chart_palette("System", "dark") == DARK_PALETTE
    assert _select_chart_palette("System", "light") == PALETTE


def test_insight_evidence_is_formatted_for_readable_values() -> None:
    from insightiq.app import _format_insight_evidence

    assert _format_insight_evidence("missing_share", 0.0588) == "5.9%"
    assert _format_insight_evidence("denominator_rows", 33191) == "33,191"
    assert _format_insight_evidence("pearson_r", 0.8765) == "0.88"
    assert _format_insight_evidence("peak_to_median_ratio", 1.5) == "1.50×"
    assert _format_insight_evidence("peak_month", "2025-03-01T00:00:00") == "March 2025"


def test_overview_insights_support_original_and_revision_scoped_working_data() -> None:
    from insightiq.app import DERIVED_CACHE_KEY, REVISION_KEY, UPLOAD_GENERATION_KEY, WORKING_KEY
    from insightiq.insights.engine import INSIGHT_RULE_VERSION

    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    rows = [f"{number},A" for number in range(1, 40)]
    rows[0] = ",A"
    content = ("amount,label\n" + "\n".join(rows) + "\n").encode()
    app.get("file_uploader")[0].upload("insights.csv", content, "text/csv").run()
    app.button[0].click().run()

    source = next(item for item in app.radio if item.label == "Show insights for")
    assert source.value == "Current version"
    generation = app.session_state[UPLOAD_GENERATION_KEY]
    cache = app.session_state[DERIVED_CACHE_KEY]
    current_key = (generation, "working", 0, INSIGHT_RULE_VERSION)
    original_key = (generation, "original", 0, INSIGHT_RULE_VERSION)
    assert current_key in cache
    source.set_value("Uploaded original").run()
    assert [(item.kind, item.column_positions, item.evidence) for item in cache[current_key]] == [
        (item.kind, item.column_positions, item.evidence) for item in cache[original_key]
    ]
    assert all(item.source_version == "Uploaded original" for item in cache[original_key])
    source.set_value("Current version").run()

    working = app.session_state[WORKING_KEY].copy(deep=True)
    working.iloc[0, 0] = 1
    app.session_state[WORKING_KEY] = working
    app.session_state[REVISION_KEY] = 1
    app.run()
    revised_key = (generation, "working", 1, INSIGHT_RULE_VERSION)
    assert revised_key in app.session_state[DERIVED_CACHE_KEY]
    assert app.session_state[DERIVED_CACHE_KEY][revised_key] != cache[current_key]
    assert all(
        finding.source_revision == 1
        for finding in app.session_state[DERIVED_CACHE_KEY][revised_key]
    )
    assert not any(
        finding.kind == "missingness"
        for finding in app.session_state[DERIVED_CACHE_KEY][revised_key]
    )

    source = next(item for item in app.radio if item.label == "Show insights for")
    source.set_value("Uploaded original").run()
    assert not app.exception
    assert all(
        finding.source_version == "Uploaded original" and finding.source_revision == 0
        for finding in app.session_state[DERIVED_CACHE_KEY][original_key]
    )

    appearance = next(item for item in app.selectbox if item.label == "Appearance")
    appearance.select("Light").run()
    assert not app.exception
    appearance = next(item for item in app.selectbox if item.label == "Appearance")
    appearance.select("Dark").run()
    assert not app.exception
    assert any(item.value == "Insights" for item in app.subheader)


def test_overview_insights_show_clear_no_findings_state() -> None:
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    app.get("file_uploader")[0].upload("quiet.csv", b"amount,group\n1,A\n2,B\n", "text/csv").run()
    app.button[0].click().run()

    assert not app.exception
    assert any("No findings met the documented rules" in item.value for item in app.info)


def test_session_report_source_switch_exports_and_reset() -> None:
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    content = b"amount,region\n2,East\n,West\n6,East\n"
    app.get("file_uploader")[0].upload("report.csv", content, "text/csv").run()
    app.button[0].click().run()

    assert not app.exception
    assert any(item.value == "Session report" for item in app.subheader)
    assert {item.label for item in app.get("download_button")} >= {
        "Download original file",
        "Download Markdown report",
        "Download JSON report",
    }
    report_source = next(item for item in app.radio if item.label == "Report version")
    report_source.set_value("Uploaded original").run()
    assert not app.exception

    next(button for button in app.button if button.label == "Clear dataset").click().run()
    assert "insightiq_report_version" not in app.session_state
    assert len(app.get("download_button")) == 0


def test_end_to_end_clean_ask_report_and_reset() -> None:
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    original_bytes = b"region,revenue,amount\nEast,10,1\nEast,30,\nWest,20,3\nWest,20,3\n"
    app.get("file_uploader")[0].upload("e2e.csv", original_bytes, "text/csv").run()
    app.button[0].click().run()
    assert not app.exception
    app.session_state["insightiq_navigation"] = "Clean"
    app.run()
    next(button for button in app.button if button.label == "Preview cleaning change").click().run()
    next(button for button in app.button if button.label == "Approve and apply").click().run()
    assert app.session_state["insightiq_dataset"].dataframe.shape[0] == 4
    assert app.session_state["insightiq_working_dataframe"].shape[0] == 3
    assert app.session_state["insightiq_upload_bytes"] == original_bytes
    assert len(app.session_state["insightiq_cleaning_history"]) == 1

    app.session_state["insightiq_navigation"] = "Ask"
    app.run()
    next(
        widget
        for widget in app.text_input
        if widget.label == "Ask a question about the selected data"
    ).set_value("average revenue by region").run()
    next(button for button in app.button if button.label == "Get answer").click().run()
    assert not app.exception
    saved_answer = app.session_state["insightiq_question_answer"]
    assert saved_answer["answer"].result_rows == [
        {"group": "East", "value": 20.0},
        {"group": "West", "value": 20.0},
    ]

    app.session_state["insightiq_navigation"] = "Overview"
    app.run()
    assert {button.label for button in app.get("download_button")} >= {
        "Download Markdown report",
        "Download JSON report",
    }
    next(button for button in app.button if button.label == "Clear dataset").click().run()
    assert "insightiq_dataset" not in app.session_state
    assert "insightiq_question_answer" not in app.session_state
    assert "insightiq_cleaning_history" not in app.session_state
    assert not app.get("download_button")
    assert not app.exception


def test_validation_fixture_upload_clean_ask_report_and_reset() -> None:
    sample_path = Path(__file__).parents[1] / "dataset" / "insightiq_validation_sample.csv"
    original_bytes = sample_path.read_bytes()
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    app.get("file_uploader")[0].upload(sample_path.name, original_bytes, "text/csv").run()
    next(button for button in app.button if button.label == "Load dataset").click().run()

    assert not app.exception
    assert app.session_state["insightiq_dataset"].dataframe.shape == (8, 5)
    assert "Data quality" in [item.value for item in app.subheader]

    app.session_state["insightiq_navigation"] = "Clean"
    app.run()
    next(item for item in app.selectbox if item.label == "Cleaning operation").select(
        "Parse column as number"
    ).run()
    next(item for item in app.selectbox if item.label == "Column").select(2).run()
    next(button for button in app.button if button.label == "Preview cleaning change").click().run()
    preview = app.session_state["insightiq_cleaning_preview"]["preview"]
    assert preview.operation["values_coerced_to_missing"] == 2
    assert app.session_state["insightiq_dataset"].dataframe["revenue"].dtype == "object"
    next(button for button in app.button if button.label == "Approve and apply").click().run()
    assert app.session_state["insightiq_working_dataframe"]["revenue"].isna().sum() == 2
    assert app.session_state["insightiq_dataset"].dataframe["revenue"].dtype == "object"

    app.session_state["insightiq_navigation"] = "Ask"
    app.run()
    next(
        item for item in app.text_input if item.label == "Ask a question about the selected data"
    ).set_value("average revenue by region").run()
    next(button for button in app.button if button.label == "Get answer").click().run()
    assert not app.exception
    assert app.session_state["insightiq_question_answer"]["answer"].valid_rows == 6

    app.session_state["insightiq_navigation"] = "Overview"
    app.run()
    assert {item.label for item in app.get("download_button")} >= {
        "Download Markdown report",
        "Download JSON report",
    }
    next(button for button in app.button if button.label == "Clear dataset").click().run()
    assert "insightiq_dataset" not in app.session_state
    assert not app.get("download_button")
    assert not app.exception


def test_two_sessions_keep_datasets_and_reset_state_isolated() -> None:
    app_path = Path(__file__).parents[1] / "src/insightiq/app.py"
    first = AppTest.from_file(app_path).run()
    second = AppTest.from_file(app_path).run()
    first_bytes = b"group,value\nA,1\nA,2\n"
    second_bytes = b"group,value\nB,7\nC,9\n"

    first.get("file_uploader")[0].upload("first.csv", first_bytes, "text/csv").run()
    next(button for button in first.button if button.label == "Load dataset").click().run()
    second.get("file_uploader")[0].upload("second.csv", second_bytes, "text/csv").run()
    next(button for button in second.button if button.label == "Load dataset").click().run()

    assert first.session_state["insightiq_upload_bytes"] == first_bytes
    assert first.session_state["insightiq_dataset"].dataframe["group"].tolist() == ["A", "A"]
    assert second.session_state["insightiq_upload_bytes"] == second_bytes
    assert second.session_state["insightiq_dataset"].dataframe["group"].tolist() == ["B", "C"]

    next(button for button in first.button if button.label == "Clear dataset").click().run()
    assert "insightiq_dataset" not in first.session_state
    assert second.session_state["insightiq_upload_bytes"] == second_bytes
    assert second.session_state["insightiq_dataset"].dataframe["group"].tolist() == ["B", "C"]
    assert not first.exception
    assert not second.exception


def test_display_conversion_keeps_source_types_and_nulls():
    from insightiq.app import _display_frame

    frame = pd.DataFrame({"mixed": [12, "sample", None], "number": [1, 2, 3]})
    before = frame.copy(deep=True)
    display = _display_frame(frame)
    assert display["mixed"].iloc[:2].tolist() == ["12", "sample"]
    assert pd.isna(display["mixed"].iloc[2])
    assert display["number"].dtype == frame["number"].dtype
    pd.testing.assert_frame_equal(frame, before)


def test_excel_dirty_sheet_to_report_then_replace_and_clear(monkeypatch, capfd, caplog):
    import json
    from io import BytesIO

    from openpyxl import Workbook

    from insightiq.reporting import engine

    workbook = Workbook()
    workbook.active.title = "Clean"
    workbook.active.append(["city", "total"])
    workbook.active.append(["Delhi", 1])
    sheet = workbook.create_sheet("Sales")
    sheet.append(["region", "revenue", "date", "quantity", "label", "label"])
    for row in [
        ["East", 10, "2024-02-29", 1, "A", "a"],
        ["East", 10, "2024-02-29", 1, "A", "a"],
        ["East", 30, "2024-02-30", "synthetic-mixed-cell-782", " A ", None],
        ["West", 20, "2024-03-01", -5, "B", "b"],
        [None, 999999, "unknown", None, "b", "B"],
        ["West", None, "2024-03-02", 0, None, None],
    ]:
        sheet.append(row)
    workbook.create_sheet("Hidden").sheet_state = "hidden"
    stream = BytesIO()
    workbook.save(stream)
    original = stream.getvalue()
    reports = []
    serialize = engine.report_json_bytes

    def capture(report):
        payload = serialize(report)
        reports.append(json.loads(payload))
        return payload

    monkeypatch.setattr(engine, "report_json_bytes", capture)
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py", default_timeout=10)
    app.run()

    def click(label):
        next(button for button in app.button if button.label == label).click().run()
        assert not app.exception

    def worksheet():
        return next(widget for widget in app.selectbox if widget.label == "Worksheet")

    app.get("file_uploader")[0].upload(
        "demo.xlsx", original, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ).run()
    assert worksheet().options == ["Clean", "Sales"]
    worksheet().select("Sales").run()
    click("Load dataset")
    assert reports[-1]["overview"]["worksheet"] == "Sales"
    captured = capfd.readouterr()
    assert "synthetic-mixed-cell-782" not in captured.out + captured.err + caplog.text
    assert reports[-1]["overview"]["rows"] == 6
    assert app.session_state["insightiq_dataset"].source_duplicate_columns == ("label",)
    app.session_state["insightiq_navigation"] = "Clean"
    app.run()
    click("Preview cleaning change")
    click("Approve and apply")
    assert app.session_state["insightiq_upload_bytes"] == original
    assert len(app.session_state["insightiq_dataset"].dataframe) == 6
    app.session_state["insightiq_navigation"] = "Ask"
    app.run()
    next(w for w in app.text_input if w.label.startswith("Ask a question")).set_value(
        "average revenue by region"
    ).run()
    click("Get answer")
    assert app.session_state["insightiq_navigation"] == "Ask"
    app.session_state["insightiq_navigation"] = "Overview"
    app.run()
    report = reports[-1]
    assert report["overview"]["rows"] == 5
    assert len(report["cleaning_history"]) == 1
    answer = report["selected_analysis"]["ask_your_data_answer"]
    assert (answer["valid_rows"], answer["excluded_rows"]) == (3, 2)
    assert answer["result_rows"] == [{"group": "East", "value": 20}, {"group": "West", "value": 20}]
    worksheet().select("Clean").run()
    click("Load dataset")
    assert reports[-1]["overview"]["rows"] == 1
    assert reports[-1]["selected_analysis"]["ask_your_data_answer"] is None
    assert reports[-1]["cleaning_history"] == []
    click("Clear dataset")
    assert not app.get("download_button")
    assert "insightiq_upload_bytes" not in app.session_state
