"""Streamlit upload and dataset preview workflow."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from insightiq.cleaning.engine import (
    CleaningError,
    CleaningPreview,
    cleaned_csv_bytes,
    preview_operation,
    preview_plan,
)
from insightiq.cleaning.recommendations import build_recommendations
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
WORKING_KEY = "insightiq_working_dataframe"
HISTORY_KEY = "insightiq_cleaning_history"
UNDO_KEY = "insightiq_cleaning_undo"
REVISION_KEY = "insightiq_cleaning_revision"
PREVIEW_KEY = "insightiq_cleaning_preview"
AUTO_PREVIEW_KEY = "insightiq_auto_cleaning_preview"


def clear_dataset() -> None:
    """Remove application-owned dataset state from this Streamlit session."""
    st.session_state.pop(DATA_KEY, None)
    st.session_state.pop(BYTES_KEY, None)
    for key in (WORKING_KEY, HISTORY_KEY, UNDO_KEY, REVISION_KEY, PREVIEW_KEY, AUTO_PREVIEW_KEY):
        st.session_state.pop(key, None)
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
                st.session_state[WORKING_KEY] = loaded.dataframe.copy(deep=True)
                st.session_state[HISTORY_KEY] = []
                st.session_state[UNDO_KEY] = []
                st.session_state[REVISION_KEY] = 0
                st.session_state.pop(PREVIEW_KEY, None)
                st.session_state.pop(AUTO_PREVIEW_KEY, None)
                st.success("Dataset loaded for this session.")
        except UploadError as exc:
            st.error(str(exc))

    loaded = st.session_state.get(DATA_KEY)
    if loaded is not None:
        frame = st.session_state.get(WORKING_KEY, loaded.dataframe)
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
                    "Score": f"{value:.1f}" if value is not None else "N/A",
                    "Effective weight": (
                        f"{quality['score_weights'][key]:.1%}"
                        if key in quality["score_weights"]
                        else "N/A"
                    ),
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

        st.subheader("Automated cleaning recommendations")
        st.caption(
            "Recommendations use deterministic, explainable rules on this session's data. "
            "No external AI service receives the dataset. Review each suggestion before previewing."
        )
        recommendations = build_recommendations(frame)
        selected_steps: list[dict[str, object]] = []
        for suggestion in recommendations["suggestions"]:
            checked = st.checkbox(
                f"{suggestion['label']} · {suggestion['affected_rows']} affected",
                value=True,
                key=f"insightiq_auto_{st.session_state.get(REVISION_KEY, 0)}_{suggestion['id']}",
                help=suggestion["reason"],
            )
            if checked:
                selected_steps.append(suggestion["step"])
        for note in recommendations["review_notes"]:
            st.warning(f"Review only — {note['column']}: {note['reason']}")
        if not recommendations["suggestions"]:
            st.info(
                "No automatic cleaning operations are recommended for the current working copy."
            )
        if st.button("Preview selected recommendations", key="insightiq_auto_preview_button"):
            try:
                automatic_preview = preview_plan(frame, selected_steps)
                st.session_state.pop(PREVIEW_KEY, None)
                st.session_state[AUTO_PREVIEW_KEY] = {
                    "base_revision": st.session_state.get(REVISION_KEY, 0),
                    "preview": automatic_preview,
                }
            except CleaningError as exc:
                st.session_state.pop(AUTO_PREVIEW_KEY, None)
                st.error(str(exc))

        automatic_pending = st.session_state.get(AUTO_PREVIEW_KEY)
        if automatic_pending is not None:
            automatic_preview = automatic_pending["preview"]
            st.write("Proposed operations", automatic_preview.operations)
            st.info(
                "Review the combined result below. Each operation is applied only to an isolated "
                "preview until you approve the whole plan."
            )
            impact = st.columns(3)
            impact[0].metric(
                "Rows", f"{automatic_preview.rows_before:,} → {automatic_preview.rows_after:,}"
            )
            impact[1].metric(
                "Missing cells",
                f"{automatic_preview.missing_before:,} → {automatic_preview.missing_after:,}",
            )
            impact[2].metric("Changed cells / removed rows", f"{automatic_preview.changed_cells:,}")
            st.dataframe(
                automatic_preview.dataframe.head(PREVIEW_ROWS), width="stretch", hide_index=True
            )
            apply_col, discard_col = st.columns(2)
            if apply_col.button("Apply all selected recommendations", type="primary"):
                if automatic_pending["base_revision"] != st.session_state.get(REVISION_KEY, 0):
                    st.error("The working data changed after this preview. Create a fresh preview.")
                else:
                    st.session_state[UNDO_KEY].append(frame.copy(deep=True))
                    st.session_state[HISTORY_KEY].append(
                        {
                            "operation": {
                                "action": "automated_cleaning_plan",
                                "steps": automatic_preview.operations,
                            },
                            "rows_before": automatic_preview.rows_before,
                            "rows_after": automatic_preview.rows_after,
                            "columns_before": frame.shape[1],
                            "columns_after": automatic_preview.dataframe.shape[1],
                            "missing_before": automatic_preview.missing_before,
                            "missing_after": automatic_preview.missing_after,
                        }
                    )
                    st.session_state[WORKING_KEY] = automatic_preview.dataframe
                    st.session_state[REVISION_KEY] += 1
                    st.session_state.pop(AUTO_PREVIEW_KEY, None)
                    st.success("Approved recommendation plan applied to the working copy.")
                    st.rerun()
            if discard_col.button("Discard recommendation preview"):
                st.session_state.pop(AUTO_PREVIEW_KEY, None)
                st.rerun()

        st.subheader("Controlled cleaning")
        st.caption(
            "Changes are prepared on a working copy. Review the impact and approve each operation. "
            "The uploaded original stays unchanged."
        )
        actions = {
            "Remove exact duplicate rows": "remove_duplicates",
            "Fill missing values": "fill_missing",
            "Parse column as number": "parse_numeric",
            "Parse column as date": "parse_datetime",
            "Map one category value": "map_category",
        }
        action_label = st.selectbox("Cleaning operation", list(actions), key="cleaning_action")
        action = actions[action_label]
        column_position: int | None = None
        strategy: str | None = None
        value: str | None = None
        source_value: str | None = None
        target_value: str | None = None
        if action != "remove_duplicates":
            column_positions = list(range(len(frame.columns)))
            if action == "map_category":
                column_positions = [
                    position
                    for position in column_positions
                    if pd.api.types.is_object_dtype(frame.dtypes.iloc[position])
                    or pd.api.types.is_string_dtype(frame.dtypes.iloc[position])
                    or isinstance(frame.dtypes.iloc[position], pd.CategoricalDtype)
                ]
            column_position = st.selectbox(
                "Column",
                column_positions,
                format_func=lambda position: (
                    f"{frame.columns[position]} ({frame.dtypes.iloc[position]})"
                ),
                key="cleaning_column",
            )
        if action == "fill_missing":
            strategy = st.selectbox("Fill strategy", ["mean", "median", "mode", "constant"])
            if strategy == "constant":
                value = st.text_input("Replacement value", value="")
        elif action == "map_category" and column_position is not None:
            column = frame.iloc[:, column_position]
            category_values = [str(item) for item in column.dropna().unique()]
            if len(category_values) <= 200:
                source_value = (
                    st.selectbox("Category value to replace", category_values)
                    if category_values
                    else None
                )
            else:
                source_value = st.text_input("Source category (exact value)")
            target_value = st.text_input("Replace with")

        if st.button("Preview cleaning change"):
            try:
                preview = preview_operation(
                    frame,
                    action,
                    column_position=column_position,
                    strategy=strategy,
                    value=value,
                    source_value=source_value,
                    target_value=target_value,
                )
                st.session_state[PREVIEW_KEY] = {
                    "base_revision": st.session_state.get(REVISION_KEY, 0),
                    "preview": preview,
                }
                st.session_state.pop(AUTO_PREVIEW_KEY, None)
            except CleaningError as exc:
                st.session_state.pop(PREVIEW_KEY, None)
                st.session_state.pop(AUTO_PREVIEW_KEY, None)
                st.error(str(exc))

        pending = st.session_state.get(PREVIEW_KEY)
        if pending is not None:
            preview: CleaningPreview = pending["preview"]
            st.write("Proposed operation", preview.operation)
            st.info(preview.operation["rationale"])
            st.caption("This operation can be undone during the current session.")
            impact = st.columns(4)
            impact[0].metric("Rows", f"{preview.rows_before:,} → {preview.rows_after:,}")
            impact[1].metric(
                "Missing cells", f"{preview.missing_before:,} → {preview.missing_after:,}"
            )
            change_label = (
                "Rows removed"
                if preview.operation["action"] == "remove_duplicates"
                else "Changed cells"
            )
            impact[2].metric(change_label, f"{preview.changed_cells:,}")
            impact[3].metric("Input changed", "No")
            st.dataframe(preview.dataframe.head(PREVIEW_ROWS), width="stretch", hide_index=True)
            approve_col, reject_col = st.columns(2)
            if approve_col.button("Approve and apply"):
                if pending["base_revision"] != st.session_state.get(REVISION_KEY, 0):
                    st.error("The working data changed after this preview. Create a fresh preview.")
                else:
                    history = st.session_state[HISTORY_KEY]
                    st.session_state[UNDO_KEY].append(frame.copy(deep=True))
                    history.append(
                        {
                            "operation": preview.operation,
                            "rows_before": preview.rows_before,
                            "rows_after": preview.rows_after,
                            "columns_before": frame.shape[1],
                            "columns_after": preview.dataframe.shape[1],
                            "missing_before": preview.missing_before,
                            "missing_after": preview.missing_after,
                        }
                    )
                    st.session_state[WORKING_KEY] = preview.dataframe
                    st.session_state[REVISION_KEY] += 1
                    st.session_state.pop(PREVIEW_KEY, None)
                    st.success("Approved change applied to the working copy.")
                    st.rerun()
            if reject_col.button("Reject preview"):
                st.session_state.pop(PREVIEW_KEY, None)
                st.rerun()

        history = st.session_state.get(HISTORY_KEY, [])
        if history:
            st.subheader("Cleaning history")
            st.dataframe(history, width="stretch", hide_index=True)
        if st.session_state.get(UNDO_KEY):
            if st.button("Undo last operation"):
                st.session_state[WORKING_KEY] = st.session_state[UNDO_KEY].pop()
                st.session_state[HISTORY_KEY].pop()
                st.session_state[REVISION_KEY] += 1
                st.session_state.pop(PREVIEW_KEY, None)
                st.rerun()
        st.download_button(
            "Download cleaned CSV",
            cleaned_csv_bytes(st.session_state.get(WORKING_KEY, frame)),
            file_name=f"{loaded.filename.rsplit('.', 1)[0]}_cleaned.csv",
            mime="text/csv",
        )


if __name__ == "__main__":
    main()
