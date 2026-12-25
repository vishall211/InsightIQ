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
    assert len(app.get("download_button")) == 2

    next(button for button in app.button if button.label == "Undo last operation").click().run()
    assert app.session_state["insightiq_working_dataframe"].shape[0] == 3
    assert app.session_state["insightiq_dataset"].dataframe.shape[0] == 3
    assert app.session_state["insightiq_cleaning_history"] == []


def test_fill_missing_is_approved_on_working_copy_only() -> None:
    app = AppTest.from_file(Path(__file__).parents[1] / "src/insightiq/app.py").run()
    content = b"amount,region\n1,East\n,West\n3,East\n"
    app.get("file_uploader")[0].upload("missing.csv", content, "text/csv").run()
    app.button[0].click().run()
    original = app.session_state["insightiq_dataset"].dataframe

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
