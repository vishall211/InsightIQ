"""Streamlit upload and dataset preview workflow."""

from __future__ import annotations

import streamlit as st

from insightiq.ingestion.errors import UploadError
from insightiq.ingestion.loader import (
    MAX_UPLOAD_BYTES,
    PREVIEW_ROWS,
    load_dataset,
    visible_worksheets,
)
from insightiq.profiling.engine import profile_dataframe
from insightiq.quality.engine import investigate_quality

DATA_KEY = "insightiq_dataset"
BYTES_KEY = "insightiq_upload_bytes"
UPLOAD_GENERATION_KEY = "insightiq_upload_generation"


def clear_dataset() -> None:
    """Remove application-owned dataset state from this Streamlit session."""
    st.session_state.pop(DATA_KEY, None)
    st.session_state.pop(BYTES_KEY, None)
    st.session_state[UPLOAD_GENERATION_KEY] = st.session_state.get(UPLOAD_GENERATION_KEY, 0) + 1


def main() -> None:
    st.set_page_config(page_title="InsightIQ", page_icon="📊", layout="wide")
    st.title("InsightIQ")
    st.caption("Where Data Meets Intelligence.")
    st.info(
        "Upload data is kept in this active app session. Use **Clear dataset** to remove it now. "
        "Hosting infrastructure may have its own transient retention behavior."
    )

    generation = st.session_state.setdefault(UPLOAD_GENERATION_KEY, 0)
    upload = st.file_uploader(
        "Upload a CSV or Excel workbook",
        type=["csv", "xlsx"],
        key=f"insightiq_upload_{generation}",
        help=(
            "Maximum file size: 10 MiB. Excel workbooks are analyzed "
            "one visible worksheet at a time."
        ),
    )
    if upload is not None:
        content = upload.getvalue()
        try:
            if len(content) > MAX_UPLOAD_BYTES:
                raise UploadError("File exceeds the 10 MiB upload limit.")
            if upload.name.lower().endswith(".xlsx"):
                names = visible_worksheets(content)
                sheet = st.selectbox("Worksheet", names, key=f"insightiq_sheet_choice_{generation}")
            else:
                sheet = None
            if st.button("Load dataset", type="primary"):
                loaded = load_dataset(upload.name, content, sheet)
                st.session_state[DATA_KEY] = loaded
                st.session_state[BYTES_KEY] = content
                st.success("Dataset loaded for this session.")
        except UploadError as exc:
            st.error(str(exc))

    loaded = st.session_state.get(DATA_KEY)
    if loaded is not None:
        frame = loaded.dataframe
        cols = st.columns(3)
        cols[0].metric("Rows", f"{len(frame):,}")
        cols[1].metric("Columns", f"{len(frame.columns):,}")
        cols[2].metric("Memory", f"{frame.memory_usage(deep=True).sum() / 1024:.1f} KiB")
        st.subheader("Dataset preview")
        st.caption(f"{loaded.filename}" + (f" · {loaded.sheet_name}" if loaded.sheet_name else ""))
        st.dataframe(frame.head(PREVIEW_ROWS), width="stretch", hide_index=True)
        st.subheader("Columns and inferred types")
        st.dataframe(
            [
                {
                    "Column": str(name),
                    "Inferred type": str(frame.dtypes.iloc[index]),
                    "Distinct values": int(frame.iloc[:, index].nunique(dropna=True)),
                }
                for index, name in enumerate(frame.columns)
            ],
            width="stretch",
            hide_index=True,
        )
        source = st.session_state.get(BYTES_KEY, b"")
        st.download_button("Download original file", source, file_name=loaded.filename)
        st.button("Clear dataset", on_click=clear_dataset)

        st.subheader("Data profile")
        profile = profile_dataframe(frame)
        st.dataframe(profile, width="stretch", hide_index=True)

        st.subheader("Data quality")
        quality = investigate_quality(frame, loaded.source_duplicate_columns)
        score_label = f"{quality['score']:.1f} / 100" if quality["score"] is not None else "N/A"
        st.metric("Data quality score (heuristic)", score_label)
        st.caption(quality["score_note"])
        st.dataframe(
            [
                {
                    "Component": key.replace("_", " ").title(),
                    "Score": value if value is not None else "N/A",
                    "Effective weight": quality["score_weights"].get(key, "N/A"),
                }
                for key, value in quality["score_components"].items()
            ],
            width="stretch",
            hide_index=True,
        )
        if quality["findings"]:
            st.dataframe(quality["findings"], width="stretch", hide_index=True)
        else:
            st.success("No issues were detected by the current checks.")


if __name__ == "__main__":
    main()
