from pathlib import Path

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

    app.button[-1].click().run()
    assert "insightiq_dataset" not in app.session_state
    assert "insightiq_upload_bytes" not in app.session_state
    assert app.get("file_uploader")[0].value is None
