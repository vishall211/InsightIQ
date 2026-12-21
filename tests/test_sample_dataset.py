from pathlib import Path

from insightiq.ingestion.loader import MAX_UPLOAD_BYTES, load_dataset
from insightiq.quality.engine import investigate_quality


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
