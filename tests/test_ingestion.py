from io import BytesIO

import pytest
from openpyxl import Workbook

from insightiq.ingestion.errors import UploadError
from insightiq.ingestion.loader import (
    MAX_UPLOAD_BYTES,
    load_dataset,
    validate_upload,
    visible_worksheets,
)


def workbook_bytes() -> bytes:
    workbook = Workbook()
    first = workbook.active
    first.title = "Visible"
    first.append(["item", "count"])
    first.append(["pen", 3])
    hidden = workbook.create_sheet("Hidden")
    hidden.sheet_state = "hidden"
    hidden.append(["secret"])
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def workbook_with_duplicate_headers() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["same", "same"])
    sheet.append([1, 2])
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_validate_upload_checks_extension_empty_and_limit() -> None:
    assert validate_upload("data.csv", b"a,b\n1,2") == ".csv"
    boundary_csv = b"value\n" + b"x" * (MAX_UPLOAD_BYTES - 7) + b"\n"
    assert len(boundary_csv) == MAX_UPLOAD_BYTES
    assert load_dataset("limit.csv", boundary_csv).dataframe.shape == (1, 1)
    with pytest.raises(UploadError, match="empty"):
        validate_upload("data.csv", b"")
    with pytest.raises(UploadError, match="10 MiB"):
        validate_upload("large.csv", b"x" * (MAX_UPLOAD_BYTES + 1))
    with pytest.raises(UploadError, match="not supported"):
        validate_upload("legacy.xls", b"not empty")
    with pytest.raises(UploadError, match="binary"):
        validate_upload("renamed.csv", b"\x00\x01\x02")
    with pytest.raises(UploadError, match="signature"):
        validate_upload("renamed.xlsx", b"plain text")


def test_load_csv_and_reject_empty_or_malformed() -> None:
    loaded = load_dataset("data.csv", b"name,value\na,2\nb,4\n")
    assert loaded.dataframe.to_dict("records") == [
        {"name": "a", "value": 2},
        {"name": "b", "value": 4},
    ]
    with pytest.raises(UploadError, match="empty"):
        load_dataset("empty.csv", b"")


def test_duplicate_source_csv_headers_are_preserved_as_metadata() -> None:
    loaded = load_dataset("duplicates.csv", b"value,value\n1,2\n")
    assert loaded.source_duplicate_columns == ("value",)


def test_visible_worksheets_excludes_hidden_and_loads_selected_sheet() -> None:
    content = workbook_bytes()
    assert visible_worksheets(content) == ["Visible"]
    loaded = load_dataset("book.xlsx", content, "Visible")
    assert loaded.sheet_name == "Visible"
    assert loaded.dataframe.iloc[0].to_dict() == {"item": "pen", "count": 3}
    with pytest.raises(UploadError, match="unavailable or hidden"):
        load_dataset("book.xlsx", content, "Hidden")


def test_duplicate_source_excel_headers_are_reported() -> None:
    loaded = load_dataset("duplicate.xlsx", workbook_with_duplicate_headers(), "Sheet")
    assert loaded.source_duplicate_columns == ("same",)


def test_corrupt_workbook_has_safe_error() -> None:
    with pytest.raises(UploadError, match="Could not read this Excel workbook"):
        visible_worksheets(b"not an xlsx")


def test_malformed_csv_is_rejected_instead_of_skipping_rows() -> None:
    with pytest.raises(UploadError, match="Could not parse"):
        load_dataset("bad.csv", b"a,b\n1,2,3\n")
