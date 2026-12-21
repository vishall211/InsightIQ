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
    assert app.metric[-1].label == "Data quality score (heuristic)"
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

    app.selectbox[0].select("Fill missing values").run()
    app.selectbox[1].select(0).run()
    app.selectbox[2].select("mean").run()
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
