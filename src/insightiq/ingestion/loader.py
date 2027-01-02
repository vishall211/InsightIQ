"""Validated CSV and Excel ingestion helpers."""

from __future__ import annotations

import csv
import warnings
from dataclasses import dataclass
from io import BytesIO, StringIO
from itertools import chain

import pandas as pd
from openpyxl import load_workbook

from insightiq.ingestion.errors import UploadError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
SUPPORTED_SUFFIXES = {".csv", ".xlsx"}
PREVIEW_ROWS = 100


@dataclass(frozen=True)
class LoadedDataset:
    """Parsed sheet/data and upload metadata, held by the caller's session."""

    dataframe: pd.DataFrame
    filename: str
    sheet_name: str | None = None
    source_duplicate_columns: tuple[str, ...] = ()


def validate_upload(filename: str, content: bytes) -> str:
    """Validate size and extension before invoking a file parser."""
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if len(content) > MAX_UPLOAD_BYTES:
        raise UploadError("File exceeds the 10 MiB upload limit.")
    if not content:
        raise UploadError("The uploaded file is empty.")
    if suffix in {".xls", ".xlsm"}:
        raise UploadError(
            "This release supports .csv and .xlsx files; "
            "legacy .xls and macro-enabled .xlsm are not supported."
        )
    if suffix not in SUPPORTED_SUFFIXES:
        raise UploadError("Unsupported file type. Upload a .csv or .xlsx file.")
    if suffix == ".xlsx" and not content.startswith(b"PK\x03\x04"):
        raise UploadError("The .xlsx file does not have a valid Excel workbook signature.")
    if suffix == ".csv" and any(
        byte == 0 or (byte < 32 and byte not in (9, 10, 13)) for byte in content
    ):
        raise UploadError("The .csv file contains binary or unsupported control characters.")
    return suffix


def visible_worksheets(content: bytes) -> list[str]:
    """Return visible worksheet names without loading sheet data."""
    try:
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
        try:
            names = [ws.title for ws in workbook.worksheets if ws.sheet_state == "visible"]
        finally:
            workbook.close()
    except Exception as exc:
        raise UploadError(
            "Could not read this Excel workbook. Check that it is a valid .xlsx file."
        ) from exc
    if not names:
        raise UploadError("The workbook has no visible worksheets to analyze.")
    return names


def _csv_headers(content: bytes) -> list[str]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252")
    # Match read_csv's blank-line handling without discarding quoted empty fields.
    lines = StringIO(text, newline="")
    for line in lines:
        if line.strip(" \t\r\n"):
            return next(csv.reader(chain((line,), lines)))
    return []


def _duplicate_headers(headers: list[str]) -> tuple[str, ...]:
    seen: set[str] = set()
    duplicates: list[str] = []
    for header in headers:
        if header in seen and header not in duplicates:
            duplicates.append(header)
        seen.add(header)
    return tuple(duplicates)


def load_dataset(filename: str, content: bytes, sheet_name: str | None = None) -> LoadedDataset:
    """Parse a validated file into one in-memory dataframe."""
    suffix = validate_upload(filename, content)
    source_duplicate_columns: tuple[str, ...] = ()
    try:
        if suffix == ".csv":
            source_duplicate_columns = _duplicate_headers(_csv_headers(content))
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", pd.errors.ParserWarning)
                    frame = pd.read_csv(
                        BytesIO(content),
                        encoding="utf-8-sig",
                        on_bad_lines="error",
                        index_col=False,
                    )
            except UnicodeDecodeError:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", pd.errors.ParserWarning)
                    frame = pd.read_csv(
                        BytesIO(content), encoding="cp1252", on_bad_lines="error", index_col=False
                    )
            selected_sheet = None
        else:
            available = visible_worksheets(content)
            selected_sheet = sheet_name or available[0]
            if selected_sheet not in available:
                raise UploadError("Selected worksheet is unavailable or hidden.")
            workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
            try:
                header_row = next(
                    workbook[selected_sheet].iter_rows(min_row=1, max_row=1, values_only=True), ()
                )
                source_duplicate_columns = _duplicate_headers(
                    ["" if value is None else str(value) for value in header_row]
                )
            finally:
                workbook.close()
            frame = pd.read_excel(BytesIO(content), sheet_name=selected_sheet, engine="openpyxl")
    except UploadError:
        raise
    except pd.errors.EmptyDataError as exc:
        raise UploadError("The file contains no tabular data.") from exc
    except Exception as exc:
        raise UploadError("Could not parse this file. Check its format and contents.") from exc

    if frame.empty and len(frame.columns) == 0:
        raise UploadError("The file contains no rows or columns to analyze.")
    if len(frame.columns) == 0:
        raise UploadError("The file contains no columns to analyze.")
    return LoadedDataset(
        dataframe=frame,
        filename=filename,
        sheet_name=selected_sheet,
        source_duplicate_columns=source_duplicate_columns,
    )
