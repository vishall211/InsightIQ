"""Run one synthetic CSV or Excel workload per process on macOS or Linux."""

import argparse
import json
import random
import resource
import string
import sys
from io import BytesIO
from time import perf_counter

from openpyxl import Workbook

from insightiq.ingestion.loader import MAX_UPLOAD_BYTES, load_dataset
from insightiq.insights.engine import generate_insights
from insightiq.quality.engine import investigate_quality
from insightiq.reporting.engine import (
    build_session_report,
    report_json_bytes,
    report_markdown_bytes,
)


def workbook_payload() -> tuple[bytes, int]:
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Orders")
    sheet.append(["region", "units", "reference"])
    rng = random.Random(2027)
    rows = 47000
    for index in range(rows):
        reference = "".join(rng.choices(string.ascii_letters + string.digits, k=256))
        sheet.append(["East" if index % 2 else "West", index % 17, "ref-" + reference])
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue(), rows


def csv_payload(shape: str) -> tuple[bytes, int]:
    if shape == "long":
        header = b"region,day,units,revenue,discount,reference\n"
        block = (
            b"East,2025-02-01,4,100.50,0.05,order-123456789\n"
            b"West,2025-03-01,2,70.20,,order-987654321\n"
        )
    else:
        header = (",".join(f"value_{i}" for i in range(128)) + "\n").encode()
        block = b"123456," * 127 + b"654321\n"
    data = header + block * ((MAX_UPLOAD_BYTES - len(header)) // len(block))
    return data, data.count(b"\n") - 1


def measure(shape: str) -> None:
    filename = "sample.xlsx" if shape == "excel" else "sample.csv"
    data, rows = workbook_payload() if shape == "excel" else csv_payload(shape)
    assert 0.95 * MAX_UPLOAD_BYTES <= len(data) <= MAX_UPLOAD_BYTES, len(data)
    start = perf_counter()
    loaded_data = load_dataset(filename, data)
    frame = loaded_data.dataframe
    loaded = perf_counter()
    quality = investigate_quality(frame)
    insights = generate_insights(frame, profile=quality["profiles"])
    analyzed = perf_counter()
    report = build_session_report(
        frame,
        filename=filename,
        sheet_name=loaded_data.sheet_name,
        source_version="Current version",
        source_revision=0,
        quality=quality,
        cleaning_history=[],
        insights=insights,
    )
    assert json.loads(report_json_bytes(report))["overview"]["rows"] == rows
    assert report_markdown_bytes(report)
    end = perf_counter()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    mib = peak / (1024**2 if sys.platform == "darwin" else 1024)
    print(
        shape,
        len(data),
        frame.shape,
        f"load {loaded - start:.3f}s analysis {analyzed - loaded:.3f}s",
        f"report {end - analyzed:.3f}s peak {mib:.1f} MiB",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shape", choices=["long", "wide", "excel"])
    measure(parser.parse_args().shape)
