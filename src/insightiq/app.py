"""InsightIQ Streamlit dashboard and session workflows."""

from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from insightiq.ai.advisory import OllamaEvidenceAdvisor
from insightiq.ai.ollama import AIAdapterError, OllamaQuestionClassifier
from insightiq.ai.question_resolution import resolve_question
from insightiq.analysis.engine import (
    AnalysisError,
    category_summary,
    missingness_summary,
    monthly_trend,
    numeric_correlations,
    numeric_summary,
)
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
from insightiq.insights.engine import INSIGHT_RULE_VERSION, generate_insights
from insightiq.profiling.engine import profile_dataframe
from insightiq.quality.engine import investigate_quality
from insightiq.questions.engine import QuestionError, execute_question
from insightiq.reporting.engine import (
    build_session_report,
    report_json_bytes,
    report_markdown_bytes,
)
from insightiq.ui.charts import DARK_PALETTE, PALETTE, style_chart

DATA_KEY = "insightiq_dataset"
BYTES_KEY = "insightiq_upload_bytes"
UPLOAD_GENERATION_KEY = "insightiq_upload_generation"
WORKING_KEY = "insightiq_working_dataframe"
HISTORY_KEY = "insightiq_cleaning_history"
UNDO_KEY = "insightiq_cleaning_undo"
REVISION_KEY = "insightiq_cleaning_revision"
PREVIEW_KEY = "insightiq_cleaning_preview"
AUTO_PREVIEW_KEY = "insightiq_auto_cleaning_preview"
DERIVED_CACHE_KEY = "insightiq_derived_cache"
QUESTIONS_KEY = "insightiq_question_answer"
QUESTION_TEXT_KEY = "insightiq_question_text"
AI_CLEANING_GUIDANCE_KEY = "insightiq_ai_cleaning_guidance"


def clear_dataset() -> None:
    """Remove application-owned dataset state from this Streamlit session."""
    st.session_state.pop(DATA_KEY, None)
    st.session_state.pop(BYTES_KEY, None)
    for key in (
        WORKING_KEY,
        HISTORY_KEY,
        UNDO_KEY,
        REVISION_KEY,
        PREVIEW_KEY,
        AUTO_PREVIEW_KEY,
        DERIVED_CACHE_KEY,
        QUESTIONS_KEY,
        QUESTION_TEXT_KEY,
        AI_CLEANING_GUIDANCE_KEY,
        "insightiq_report_version",
    ):
        st.session_state.pop(key, None)
    st.session_state[UPLOAD_GENERATION_KEY] = st.session_state.get(UPLOAD_GENERATION_KEY, 0) + 1


def _select_chart_palette(theme: str, system_theme: str | None) -> dict[str, str]:
    """Choose chart colors that follow explicit or effective Streamlit theme mode."""
    if theme == "Dark" or (theme == "System" and system_theme == "dark"):
        return DARK_PALETTE
    return PALETTE


def _show_dataframe(data: object, **kwargs: object) -> object:
    """Render a data grid with explicit colors matching the selected app theme."""
    theme = st.session_state.get("insightiq_theme", "System")
    palette = _select_chart_palette(theme, st.context.theme.type)
    frame = data if isinstance(data, pd.DataFrame) else pd.DataFrame(data)
    styled = frame.style.set_properties(
        **{
            "background-color": palette["surface"],
            "color": palette["text"],
            "border-color": palette["grid"],
        }
    ).set_table_styles(
        [
            {
                "selector": "th",
                "props": [
                    ("background-color", palette["surface"]),
                    ("color", palette["text"]),
                    ("border-color", palette["grid"]),
                ],
            }
        ]
    )
    return st.dataframe(styled, **kwargs)


def _format_insight_evidence(key: str, value: object) -> str:
    """Format aggregate values for readers without changing stored evidence."""
    if key.endswith("_share") and isinstance(value, (int, float, np.number)):
        return f"{float(value):.1%}"
    if key == "pearson_r" and isinstance(value, (int, float, np.number)):
        return f"{float(value):.2f}"
    if key == "peak_to_median_ratio" and isinstance(value, (int, float, np.number)):
        return f"{float(value):.2f}×"
    if key == "peak_month" and isinstance(value, str):
        return pd.Timestamp(value).strftime("%B %Y")
    if isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_)):
        return f"{int(value):,}"
    if isinstance(value, (float, np.floating)) and np.isfinite(value):
        return f"{float(value):,.0f}" if float(value).is_integer() else f"{float(value):,.2f}"
    return str(value)


def _render_theme_styles(theme: str) -> None:
    """Apply accessible application styling for the selected display theme."""
    light = """
    --iq-bg: #f4f7fb; --iq-surface: #ffffff; --iq-surface-soft: #f8fafc;
    --iq-text: #172b3a; --iq-muted: #627487; --iq-border: #dce5ed;
    --iq-primary: #176b87; --iq-primary-contrast: #ffffff;
    --iq-shadow: 0 10px 28px rgba(24, 54, 76, .07);
    """
    dark = """
    --iq-bg: #101923; --iq-surface: #17232f; --iq-surface-soft: #1d2b38;
    --iq-text: #e8f0f5; --iq-muted: #a8b8c5; --iq-border: #304252;
    --iq-primary: #62c3d1; --iq-primary-contrast: #101923;
    --iq-shadow: 0 10px 28px rgba(0, 0, 0, .22);
    """
    variables = dark if theme == "Dark" else light
    color_scheme = "dark" if theme == "Dark" else "light dark" if theme == "System" else "light"
    system_rule = (
        """
    @media (prefers-color-scheme: dark) {
      :root { --iq-bg:#101923; --iq-surface:#17232f; --iq-surface-soft:#1d2b38;
        --iq-text:#e8f0f5; --iq-muted:#a8b8c5; --iq-border:#304252;
        --iq-primary:#62c3d1; --iq-primary-contrast:#101923;
        --iq-shadow:0 10px 28px rgba(0,0,0,.22); }
    }
    """
        if theme == "System"
        else ""
    )
    st.markdown(
        f"""<style>
        :root {{ {variables} color-scheme: {color_scheme}; }}
        {system_rule}
        [data-testid="stAppViewContainer"] {{ background:var(--iq-bg); color:var(--iq-text); }}
        [data-testid="stHeader"] {{ background:transparent; }}
        [data-testid="stSidebar"] {{ background:var(--iq-surface);
          border-right:1px solid var(--iq-border); }}
        [data-testid="stMainBlockContainer"] {{ max-width:1440px; padding-top:2rem; }}
        [data-testid="stMetric"] {{ background:var(--iq-surface); border:1px solid var(--iq-border);
          border-radius:16px; padding:1rem 1.15rem; box-shadow:var(--iq-shadow); }}
        [data-testid="stVerticalBlockBorderWrapper"] {{ border-color:var(--iq-border); }}
        h1,h2,h3,p,label,[data-testid="stMarkdownContainer"] {{ color:var(--iq-text); }}
        small,[data-testid="stCaptionContainer"] {{ color:var(--iq-muted) !important; }}
        [data-testid="stTabs"] [role="tablist"] {{
          display:grid; grid-template-columns:repeat(4,minmax(0,1fr));
          gap:.75rem; border-bottom:0; margin:1rem 0 .75rem; }}
        main [data-testid="stTabs"] [data-testid="stTab"] {{
          min-height:3.5rem !important; justify-content:center !important;
          padding:.85rem 1rem !important; border:1px solid var(--iq-border) !important;
          border-radius:14px !important; background:var(--iq-surface) !important;
          font-size:1rem !important; font-weight:650 !important; white-space:normal; }}
        main [data-testid="stTabs"] [data-testid="stTab"][aria-selected="true"] {{
          color:var(--iq-primary) !important; background:var(--iq-surface-soft) !important;
          border:2px solid var(--iq-primary) !important; }}
        [role="tabpanel"] {{ padding-top:.65rem; }}
        [data-testid="stTabPanel"] > [data-testid="stVerticalBlock"] {{ gap:1.25rem; }}
        [data-testid="stSubheader"] {{ margin-top:.65rem; }}
        [data-testid="stDataFrame"] {{ border:1px solid var(--iq-border);
          border-radius:12px; overflow:hidden; }}
        [data-testid="stExpander"] details {{
          background:var(--iq-surface) !important; border:1px solid var(--iq-border) !important;
          border-radius:12px; color:var(--iq-text) !important; }}
        [data-testid="stExpander"] summary {{
          background:var(--iq-surface) !important; color:var(--iq-text) !important;
          border-radius:12px; }}
        [data-testid="stExpander"] summary:hover {{
          background:var(--iq-surface-soft) !important; }}
        [data-testid="stExpander"] summary:focus-visible {{
          outline:2px solid var(--iq-primary); outline-offset:2px; }}
        [data-testid="stTextInput"] input,
        [data-testid="stTextArea"] textarea,
        [data-testid="stSelectbox"] input {{
          border-radius:10px; background:var(--iq-surface) !important;
          color:var(--iq-text) !important; border-color:var(--iq-border) !important; }}
        [data-testid="stSelectbox"] button[aria-label="Open"] {{
          background:var(--iq-surface) !important; color:var(--iq-text) !important; }}
        [data-testid="stRadioOption"][data-selected="true"] > div > div:first-child {{
          background:var(--iq-primary) !important; border-color:var(--iq-primary) !important; }}
        [role="listbox"] {{ background:var(--iq-surface) !important;
          color:var(--iq-text) !important; }}
        [role="option"] {{ color:var(--iq-text) !important; }}
        [data-testid="stButton"] button,
        [data-testid="stDownloadButton"] button {{
          width:100%; min-height:2.75rem; border-radius:10px; font-weight:600;
          background:var(--iq-surface); color:var(--iq-text); border-color:var(--iq-border); }}
        [data-testid="stBaseButton-primary"],
        [data-testid="stButton"] button[kind="primary"] {{
          background:var(--iq-primary) !important; border-color:var(--iq-primary) !important;
          color:var(--iq-primary-contrast) !important; }}
        [data-testid="stFileUploaderDropzone"] {{
          background:var(--iq-surface) !important; border:1px dashed var(--iq-border) !important; }}
        [data-testid="stFileUploaderDropzone"] button {{
          background:var(--iq-surface-soft) !important; color:var(--iq-text) !important;
          border-color:var(--iq-border) !important; }}
        [data-testid="stAlert"] {{ border-radius:12px; }}
        [data-testid="stAlertContainer"] {{
          background:var(--iq-surface-soft) !important; color:var(--iq-text) !important;
          border:1px solid var(--iq-border) !important; }}
        [data-testid^="stAlertContent"] {{ color:var(--iq-text) !important; }}
        @media (max-width: 720px) {{
          [data-testid="stMainBlockContainer"] {{ padding:1.1rem .9rem; }}
          [data-testid="stTabs"] [role="tablist"] {{
            grid-template-columns:repeat(2,minmax(0,1fr)); gap:.55rem; }}
          main [data-testid="stTabs"] [data-testid="stTab"] {{
            min-height:3.25rem !important; padding:.7rem .55rem !important;
            font-size:.95rem !important; }}
        }}
        </style>""",
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(page_title="InsightIQ", page_icon="📊", layout="wide")
    with st.sidebar:
        st.markdown("### 📊 InsightIQ")
        st.caption("Where Data Meets Intelligence")
        display_theme = st.selectbox(
            "Appearance", ["System", "Light", "Dark"], index=0, key="insightiq_theme"
        )
        st.markdown("---")
        st.caption("Your data stays in this active app session.")
    _render_theme_styles(display_theme)
    palette = _select_chart_palette(display_theme, st.context.theme.type)
    st.markdown(
        "<div style='padding:.45rem 0 1rem'><h1 style='margin-bottom:.1rem'>InsightIQ</h1>"
        "<div style='font-size:1.05rem;color:var(--iq-muted)'>Turn your data into clear, "
        "confident decisions.</div></div>",
        unsafe_allow_html=True,
    )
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
                st.session_state[DERIVED_CACHE_KEY] = {}
                st.session_state.pop(PREVIEW_KEY, None)
                st.session_state.pop(AUTO_PREVIEW_KEY, None)
                st.session_state.pop(QUESTIONS_KEY, None)
                st.session_state[QUESTION_TEXT_KEY] = ""
                st.success("Dataset loaded for this session.")
        except UploadError as exc:
            st.error(str(exc))

    loaded = st.session_state.get(DATA_KEY)
    if loaded is not None:
        frame = st.session_state.get(WORKING_KEY, loaded.dataframe)
        cols = st.columns(3)
        cols[0].metric("Rows", f"{len(frame):,}")
        cols[1].metric("Columns", f"{len(frame.columns):,}")
        memory_mib = frame.memory_usage(deep=True).sum() / (1024**2)
        memory_label = f"{memory_mib:.1f} MiB" if memory_mib >= 0.1 else "<0.1 MiB"
        cols[2].metric("Data size", memory_label)
        navigation = st.tabs(
            ["Overview", "Explore", "Ask", "Clean"],
            key="insightiq_navigation",
            on_change="rerun",
        )
        with navigation[0]:
            st.subheader("Dataset preview")
            st.caption(
                f"{loaded.filename}" + (f" · {loaded.sheet_name}" if loaded.sheet_name else "")
            )
            _show_dataframe(frame.head(PREVIEW_ROWS), width="stretch", hide_index=True)
            st.subheader("Columns and inferred types")
            _show_dataframe(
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
            original_actions = st.columns([1, 1], gap="medium")
            original_actions[0].download_button(
                "Download original file", source, file_name=loaded.filename
            )
            original_actions[1].button("Clear dataset", on_click=clear_dataset)

            revision = st.session_state.get(REVISION_KEY, 0)
            generation = st.session_state.get(UPLOAD_GENERATION_KEY, 0)
            cache = st.session_state.setdefault(DERIVED_CACHE_KEY, {})
            working_cache_key = (generation, "working", revision)
            if working_cache_key not in cache:
                cache[working_cache_key] = {
                    "profile": profile_dataframe(frame),
                    "quality": investigate_quality(frame, loaded.source_duplicate_columns),
                }
            working_derived = cache[working_cache_key]
            profile = working_derived["profile"]

            st.subheader("Data profile")
            _show_dataframe(profile, width="stretch", hide_index=True)

            st.subheader("Data quality")
            quality = working_derived["quality"]
            score_label = f"{quality['score']:.1f} / 100" if quality["score"] is not None else "N/A"
            st.metric("Data quality score (heuristic)", score_label)
            st.caption(quality["score_note"])
            _show_dataframe(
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
                _show_dataframe(quality["findings"], width="stretch", hide_index=True)
            else:
                st.success("No issues were detected by the current checks.")

            st.subheader("Insights")
            st.caption(
                "Evidence-backed patterns in this dataset. These findings describe the data "
                "and do not change it."
            )
            insight_source = st.radio(
                "Show insights for",
                ["Current version", "Uploaded original"],
                horizontal=True,
                key="insightiq_insight_version",
            )
            insight_version = "working" if insight_source == "Current version" else "original"
            insight_frame = frame if insight_version == "working" else loaded.dataframe
            insight_revision = revision if insight_version == "working" else 0
            insight_cache_key = (
                generation,
                insight_version,
                insight_revision,
                INSIGHT_RULE_VERSION,
            )
            if insight_cache_key not in cache:
                cache[insight_cache_key] = generate_insights(
                    insight_frame,
                    source_version=insight_source,
                    source_revision=insight_revision,
                )
            insight_findings = cache[insight_cache_key]
            if not insight_findings:
                st.info(
                    "No findings met the documented rules for this version. "
                    "That does not mean the dataset has no issues."
                )
            else:
                st.caption(
                    f"{len(insight_findings)} finding"
                    f"{'s' if len(insight_findings) != 1 else ''} · {insight_source}"
                )
                for finding in insight_findings:
                    with st.container(border=True):
                        st.markdown(f"**{finding.title}**")
                        st.write(finding.summary)
                        st.caption(
                            "Columns · "
                            + ", ".join(
                                f"{position}: {column}"
                                for position, column in zip(
                                    finding.column_positions, finding.columns, strict=True
                                )
                            )
                        )
                        with st.expander("Evidence, method, and limitations"):
                            evidence_frame = pd.DataFrame(
                                [
                                    {
                                        "Measure": key.replace("_", " ").title(),
                                        "Value": _format_insight_evidence(key, value),
                                    }
                                    for key, value in finding.evidence.items()
                                ]
                            )
                            _show_dataframe(
                                evidence_frame,
                                width="stretch",
                                hide_index=True,
                            )
                            st.caption(f"Method · {finding.method}")
                            st.caption(f"Rule · {finding.threshold}")
                            st.caption(f"Limitations · {finding.limitations}")

            st.subheader("Session report")
            st.caption(
                "Build an aggregate report for either data version. Report files are generated "
                "on demand and are not stored by InsightIQ."
            )
            report_source = st.radio(
                "Report version",
                ["Current version", "Uploaded original"],
                horizontal=True,
                key="insightiq_report_version",
            )
            report_version = "working" if report_source == "Current version" else "original"
            report_frame = frame if report_version == "working" else loaded.dataframe
            report_revision = revision if report_version == "working" else 0
            report_cache_key = (generation, report_version, report_revision)
            if report_cache_key not in cache:
                cache[report_cache_key] = {
                    "profile": profile_dataframe(report_frame),
                }
            if "quality" not in cache[report_cache_key]:
                cache[report_cache_key]["quality"] = investigate_quality(
                    report_frame, loaded.source_duplicate_columns
                )
            report_quality = cache[report_cache_key]["quality"]
            report_insight_key = (
                generation,
                report_version,
                report_revision,
                INSIGHT_RULE_VERSION,
            )
            if report_insight_key not in cache:
                cache[report_insight_key] = generate_insights(
                    report_frame,
                    source_version=report_source,
                    source_revision=report_revision,
                )
            saved_question = st.session_state.get(QUESTIONS_KEY)
            include_question = bool(
                saved_question
                and saved_question["generation"] == generation
                and saved_question["version"] == report_version
                and (report_version == "original" or saved_question["revision"] == revision)
            )
            report_answer = None
            if include_question:
                answer = saved_question["answer"]
                report_answer = {
                    "question": saved_question["question"],
                    "summary": answer.summary,
                    "method": answer.method,
                    "source_version": answer.source_version,
                    "valid_rows": answer.valid_rows,
                    "excluded_rows": answer.excluded_rows,
                    "limitations": answer.limitations,
                    "result_rows": answer.result_rows,
                }
            report = build_session_report(
                report_frame,
                filename=loaded.filename,
                sheet_name=loaded.sheet_name,
                source_version=report_source,
                source_revision=report_revision,
                quality=report_quality,
                cleaning_history=(
                    st.session_state.get(HISTORY_KEY, []) if report_version == "working" else []
                ),
                insights=cache[report_insight_key],
                question_answer=report_answer,
            )
            report_slug = loaded.filename.rsplit(".", 1)[0]
            report_actions = st.columns(2)
            report_actions[0].download_button(
                "Download Markdown report",
                report_markdown_bytes(report),
                file_name=f"{report_slug}_insightiq_report.md",
                mime="text/markdown",
                key="insightiq_download_markdown_report",
            )
            report_actions[1].download_button(
                "Download JSON report",
                report_json_bytes(report),
                file_name=f"{report_slug}_insightiq_report.json",
                mime="application/json",
                key="insightiq_download_json_report",
            )

        with navigation[1]:
            st.subheader("Explore your data")
            st.caption(
                "Choose a view to see a few clear takeaways. Hover over a chart for exact values. "
                "Exploring data never changes it."
            )
            source_choice = st.radio(
                "Use",
                ["Current version", "Uploaded original"],
                horizontal=True,
                key="insightiq_analysis_version",
            )
            analysis_version = "working" if source_choice == "Current version" else "original"
            analysis_frame = frame if analysis_version == "working" else loaded.dataframe
            analysis_revision = revision if analysis_version == "working" else 0
            analysis_cache_key = (generation, analysis_version, analysis_revision)
            if analysis_cache_key not in cache:
                cache[analysis_cache_key] = {
                    "profile": profile
                    if analysis_version == "working"
                    else profile_dataframe(analysis_frame)
                }
            analysis_profile = cache[analysis_cache_key]["profile"]
            source_note = f"Using the {source_choice.lower()}."
            numeric_positions = [
                position
                for position in range(analysis_frame.shape[1])
                if pd.api.types.is_numeric_dtype(analysis_frame.dtypes.iloc[position])
                and not pd.api.types.is_bool_dtype(analysis_frame.dtypes.iloc[position])
            ]
            category_positions = [
                position
                for position in range(analysis_frame.shape[1])
                if (
                    pd.api.types.is_object_dtype(analysis_frame.dtypes.iloc[position])
                    or pd.api.types.is_string_dtype(analysis_frame.dtypes.iloc[position])
                    or pd.api.types.is_bool_dtype(analysis_frame.dtypes.iloc[position])
                    or isinstance(analysis_frame.dtypes.iloc[position], pd.CategoricalDtype)
                )
            ]
            date_positions = [
                int(item["position"])
                for item in analysis_profile
                if item["kind"] == "date"
                or pd.api.types.is_datetime64_any_dtype(
                    analysis_frame.dtypes.iloc[int(item["position"])]
                )
            ]
            analysis_tabs = st.tabs(["Numbers", "Missing data", "Compare", "Trends"])
            with analysis_tabs[0]:
                if not numeric_positions:
                    st.info("No numeric columns are available for numeric analysis.")
                else:
                    numeric_position = st.selectbox(
                        "Numeric column",
                        numeric_positions,
                        format_func=lambda pos: f"{pos}: {analysis_frame.columns[pos]}",
                        key="insightiq_numeric_column",
                    )
                    try:
                        summary = numeric_summary(analysis_frame, numeric_position)
                        st.caption(source_note)
                        st.caption(
                            "The chart groups values into ranges. Taller bars mean more rows fall "
                            "within that range."
                        )
                        summary_cells = st.columns(3)
                        summary_cells[0].metric(
                            "Average",
                            f"{summary['mean']:,.4g}" if summary["mean"] is not None else "N/A",
                        )
                        summary_cells[1].metric(
                            "Middle value",
                            f"{summary['median']:,.4g}" if summary["median"] is not None else "N/A",
                        )
                        summary_cells[2].metric("Rows used", f"{summary['valid_count']:,}")
                        with st.expander("See the full number summary"):
                            _show_dataframe([summary], width="stretch", hide_index=True)
                        values = pd.to_numeric(
                            analysis_frame.iloc[:, numeric_position], errors="coerce"
                        )
                        values = values[np.isfinite(values)]
                        if len(values):
                            fig = px.histogram(
                                x=values,
                                nbins=30,
                                labels={
                                    "x": str(analysis_frame.columns[numeric_position]),
                                    "count": "Rows",
                                },
                                title=f"Values in {analysis_frame.columns[numeric_position]}",
                            )
                            fig.update_traces(
                                marker_color=palette["primary"],
                                marker_line_color="white",
                                marker_line_width=0.6,
                                hovertemplate=(
                                    "Value: %{x}<br>Rows in this range: %{y}<extra></extra>"
                                ),
                            )
                            st.plotly_chart(
                                style_chart(fig, palette),
                                width="stretch",
                                config={"displayModeBar": "hover"},
                            )
                        else:
                            st.info("No finite numeric values are available to plot.")
                    except AnalysisError as exc:
                        st.warning(str(exc))
            with analysis_tabs[1]:
                missing_rows = missingness_summary(analysis_frame)
                affected_columns = [item for item in missing_rows if item["missing_count"]]
                if len(analysis_frame) and affected_columns:
                    largest = max(affected_columns, key=lambda item: item["missing_pct"])
                    st.info(
                        f"{len(affected_columns)} of {len(missing_rows)} columns have blank cells. "
                        f"Most are in **{largest['column']}** "
                        f"({largest['missing_pct']:.1f}% of rows)."
                    )
                    st.caption(
                        "Bars show blank cells in each column. Hover for count and percentage."
                    )
                    visible_missing = sorted(
                        missing_rows, key=lambda item: item["missing_count"], reverse=True
                    )
                    fig = px.bar(
                        x=[item["missing_count"] for item in visible_missing],
                        y=[f"{item['position']}: {item['column']}" for item in visible_missing],
                        orientation="h",
                        custom_data=[[item["missing_pct"] for item in visible_missing]],
                        color=[item["missing_pct"] for item in visible_missing],
                        color_continuous_scale=["#DCEEF3", palette["primary"]],
                        labels={"x": "Blank cells", "y": "Column", "color": "Blank cells"},
                        title="Where values are blank",
                    )
                    fig.update_traces(
                        hovertemplate=(
                            "%{y}<br>Missing rows: %{x:,}<br>Missing: %{customdata[0]:.1f}%"
                            "<extra></extra>"
                        )
                    )
                    fig.update_layout(coloraxis_showscale=False)
                    st.plotly_chart(
                        style_chart(fig, palette),
                        width="stretch",
                        config={"displayModeBar": "hover"},
                    )
                    with st.expander("See counts for every column"):
                        _show_dataframe(missing_rows, width="stretch", hide_index=True)
                elif not len(analysis_frame):
                    st.info("Missing-value percentages are not defined for a zero-row dataset.")
                else:
                    st.success("Every column is complete. No blank cells were found.")
            with analysis_tabs[2]:
                comparison_modes = []
                if category_positions:
                    comparison_modes.append("Compare groups")
                if len(numeric_positions) >= 2:
                    comparison_modes.append("See how numbers move together")
                if not comparison_modes:
                    st.info(
                        "This dataset needs categories or at least two number columns to compare."
                    )
                else:
                    default_mode = (
                        "Compare groups"
                        if "Compare groups" in comparison_modes
                        else comparison_modes[0]
                    )
                    compare_mode = st.selectbox(
                        "What would you like to compare?",
                        comparison_modes,
                        index=comparison_modes.index(default_mode),
                        key="insightiq_compare_mode",
                    )
                    if compare_mode == "Compare groups":
                        category_position = st.selectbox(
                            "Choose a group column",
                            category_positions,
                            format_func=lambda pos: str(analysis_frame.columns[pos]),
                            key="insightiq_category_column",
                        )
                        category_metric_options: list[int | None] = [None, *numeric_positions]
                        category_metric = st.selectbox(
                            "What should the bars show?",
                            category_metric_options,
                            format_func=lambda pos: (
                                "Number of rows"
                                if pos is None
                                else f"Average {analysis_frame.columns[pos]}"
                            ),
                            key="insightiq_category_metric",
                        )
                        try:
                            comparison = category_summary(
                                analysis_frame, category_position, category_metric
                            )
                            st.caption(source_note)
                            categories = [item["category"] for item in comparison["records"]]
                            values = [
                                item["mean"] if category_metric is not None else item["count"]
                                for item in comparison["records"]
                            ]
                            if comparison["other_category_count"]:
                                categories.append("Other groups")
                                values.append(
                                    comparison["other_category_count"]
                                    if category_metric is None
                                    else None
                                )
                            plot_data = [
                                (category, value)
                                for category, value in zip(categories, values, strict=True)
                                if value is not None
                            ]
                            if plot_data:
                                top = max(plot_data, key=lambda item: item[1])
                                takeaway = (
                                    "has the most rows"
                                    if category_metric is None
                                    else "has the highest average"
                                )
                                st.info(f"**{top[0]}** {takeaway} ({top[1]:,.3g}).")
                                fig = px.bar(
                                    x=[item[1] for item in plot_data],
                                    y=[item[0] for item in plot_data],
                                    orientation="h",
                                    labels={
                                        "x": "Average value"
                                        if category_metric is not None
                                        else "Rows",
                                        "y": str(analysis_frame.columns[category_position]),
                                    },
                                    title=(f"{analysis_frame.columns[category_position]} groups"),
                                )
                                fig.update_traces(
                                    marker_color=palette["secondary"],
                                    hovertemplate="%{y}<br>Value: %{x:,.3g}<extra></extra>",
                                )
                                fig.update_yaxes(
                                    categoryorder="array",
                                    categoryarray=[item[0] for item in plot_data][::-1],
                                )
                                st.plotly_chart(
                                    style_chart(fig, palette),
                                    width="stretch",
                                    config={"displayModeBar": "hover"},
                                )
                                st.caption(
                                    "Blank group labels excluded: "
                                    f"{comparison['missing_category_count']:,}. "
                                    "Only the 20 most common groups are shown."
                                )
                            with st.expander("See exact group values"):
                                _show_dataframe(
                                    comparison["records"], width="stretch", hide_index=True
                                )
                            if category_metric is not None and comparison["other_category_count"]:
                                st.caption(
                                    "Smaller groups are not combined into an average, "
                                    "because a pooled "
                                    "average could be misleading."
                                )
                        except AnalysisError as exc:
                            st.warning(str(exc))
                    else:
                        selected_numeric = st.multiselect(
                            "Choose number columns",
                            numeric_positions,
                            default=numeric_positions[: min(8, len(numeric_positions))],
                            format_func=lambda pos: str(analysis_frame.columns[pos]),
                            key="insightiq_correlation_columns",
                            help=(
                                "Choose up to 12 columns. The app compares their "
                                "patterns, not causes."
                            ),
                        )
                        if len(selected_numeric) > 12:
                            st.warning("Choose at most 12 number columns.")
                        elif len(selected_numeric) >= 2:
                            pairs = numeric_correlations(analysis_frame, selected_numeric)
                            st.caption(
                                f"{source_note} Strong colors mean the two columns tend to move "
                                "together; opposite colors mean they often move in different "
                                "directions. "
                                "This does not show that one causes the other."
                            )
                            labels = [
                                f"{position}: {analysis_frame.columns[position]}"
                                for position in selected_numeric
                            ]
                            matrix = pd.DataFrame(np.eye(len(labels)), index=labels, columns=labels)
                            for pair in pairs:
                                left_label = f"{pair['left_position']}: {pair['left_column']}"
                                right_label = f"{pair['right_position']}: {pair['right_column']}"
                                matrix.loc[left_label, right_label] = pair["pearson_r"]
                                matrix.loc[right_label, left_label] = pair["pearson_r"]
                            correlation_figure = px.imshow(
                                matrix,
                                zmin=-1,
                                zmax=1,
                                color_continuous_scale="RdBu_r",
                                text_auto=".2f",
                                aspect="auto",
                                title="How number columns move together",
                                labels={"x": "Column", "y": "Column", "color": "Pattern"},
                            )
                            correlation_figure.update_layout(
                                coloraxis_colorbar={"title": "Move together ← → opposite"}
                            )
                            st.plotly_chart(
                                style_chart(correlation_figure),
                                width="stretch",
                                config={"displayModeBar": "hover"},
                            )
                            exact_pairs = [item for item in pairs if item["pearson_r"] is not None]
                            if exact_pairs:
                                strongest = max(
                                    exact_pairs, key=lambda item: abs(item["pearson_r"])
                                )
                                strength = (
                                    "strong"
                                    if abs(strongest["pearson_r"]) >= 0.7
                                    else "moderate"
                                    if abs(strongest["pearson_r"]) >= 0.4
                                    else "weak"
                                )
                                direction = (
                                    "tend to rise and fall together"
                                    if strongest["pearson_r"] > 0
                                    else "tend to move in opposite directions"
                                )
                                st.info(
                                    f"The clearest pattern is between "
                                    f"**{strongest['left_column']}** "
                                    f"and **{strongest['right_column']}**: "
                                    f"a {strength} tendency to "
                                    f"{direction}. This is a pattern, not proof of cause."
                                )
                            with st.expander("See exact comparison values and row counts"):
                                _show_dataframe(pairs, width="stretch", hide_index=True)
            with analysis_tabs[3]:
                if not date_positions:
                    st.info("No date-like columns are available for trend analysis.")
                else:
                    date_position = st.selectbox(
                        "Choose a date field",
                        date_positions,
                        format_func=lambda pos: str(analysis_frame.columns[pos]),
                        key="insightiq_trend_date_column",
                    )
                    numeric_options: list[int | None] = [None, *numeric_positions]
                    trend_numeric = st.selectbox(
                        "What should the chart show?",
                        numeric_options,
                        format_func=lambda pos: (
                            "Number of rows per month"
                            if pos is None
                            else f"Average {analysis_frame.columns[pos]} per month"
                        ),
                        key="insightiq_trend_measure",
                    )
                    try:
                        trend = monthly_trend(analysis_frame, date_position, trend_numeric)
                        st.caption(
                            f"{source_note} Each point represents one month. "
                            f"{trend['excluded_count']:,} rows without a usable date or value "
                            "are left out."
                        )
                        if trend["records"]:
                            highest = max(trend["records"], key=lambda item: item["value"])
                            st.info(
                                "Highest month: "
                                f"**{pd.Timestamp(highest['month']).strftime('%B %Y')}** "
                                f"({highest['value']:,.3g})."
                            )
                            fig = px.line(
                                x=[item["month"] for item in trend["records"]],
                                y=[item["value"] for item in trend["records"]],
                                markers=True,
                                labels={
                                    "x": "Month (UTC)",
                                    "y": trend["numeric_column"] or "Rows",
                                },
                                title=f"Monthly trend — {trend['date_column']}",
                            )
                            fig.update_traces(
                                line={"color": palette["primary"], "width": 3},
                                marker={"color": palette["accent"], "size": 8},
                                hovertemplate="%{x|%b %Y}<br>%{y:,.3g}<extra></extra>",
                            )
                            st.plotly_chart(
                                style_chart(fig, palette),
                                width="stretch",
                                config={"displayModeBar": "hover"},
                            )
                            with st.expander("See monthly values"):
                                _show_dataframe(trend["records"], width="stretch", hide_index=True)
                        else:
                            st.info("No valid dated observations are available for this trend.")
                    except AnalysisError as exc:
                        st.warning(str(exc))

        with navigation[2]:
            st.subheader("Ask your data")
            configured_ai_model = os.environ.get("INSIGHTIQ_AI_MODEL", "").strip()
            local_classifier = None
            local_advisor = None
            if configured_ai_model:
                use_local_ai = st.checkbox(
                    "Enable optional local AI for explanations and cleaning guidance",
                    value=False,
                    key="insightiq_use_local_ai",
                )
                st.caption(
                    "When enabled, the question and column names/types, computed answer summaries, "
                    "and cleaning recommendation metadata may go to the configured Ollama service "
                    "on this computer. Raw dataset rows and file bytes are never included. "
                    "Calculations and cleaning operations remain deterministic."
                )
                if use_local_ai:
                    local_classifier = OllamaQuestionClassifier(configured_ai_model)
                    local_advisor = OllamaEvidenceAdvisor(local_classifier)
            else:
                st.caption(
                    "This version answers exact, reproducible question patterns. Optional local AI "
                    "is off because INSIGHTIQ_AI_MODEL is not configured."
                )
            with st.expander("Question examples"):
                st.markdown(
                    "- `count rows by region`\n"
                    "- `average revenue by region`\n"
                    "- `top 5 region by count`\n"
                    "- `What are the top 5 regions by count?`\n"
                    "- `What is the total revenue for each region?`\n"
                    "- `monthly average revenue by order_date`\n"
                    "- `correlation between price and quantity`\n"
                    "- `compare revenue by region` (grouped average)\n\n"
                    "Use column names from your dataset. Natural question lead-ins, `per`/"
                    "`for each`, and simple plural category names are accepted."
                )
            question_row = st.columns([4, 1], gap="medium", vertical_alignment="bottom")
            question = question_row[0].text_input(
                "Ask a question about the selected data",
                max_chars=500,
                key=QUESTION_TEXT_KEY,
                placeholder="For example: average revenue by region",
            )
            if question_row[1].button("Get answer", key="insightiq_ask_question", type="primary"):
                try:
                    resolution = resolve_question(
                        question,
                        analysis_frame,
                        local_classifier=local_classifier,
                    )
                    answer = execute_question(analysis_frame, resolution.plan, source_choice)
                    highlight = None
                    if local_advisor is not None:
                        try:
                            highlight = local_advisor.highlight_answer(answer)
                        except AIAdapterError:
                            st.warning(
                                "Local AI explanation is unavailable. "
                                "The deterministic answer is shown."
                            )
                    st.session_state[QUESTIONS_KEY] = {
                        "answer": answer,
                        "ai_highlight": highlight,
                        "interpretation_source": resolution.source,
                        "question": question.strip(),
                        "generation": generation,
                        "version": analysis_version,
                        "revision": analysis_revision,
                    }
                except QuestionError as exc:
                    st.session_state.pop(QUESTIONS_KEY, None)
                    st.error(str(exc))
            saved_answer = st.session_state.get(QUESTIONS_KEY)
            if (
                saved_answer
                and saved_answer["generation"] == generation
                and saved_answer["version"] == analysis_version
                and saved_answer["question"] == question.strip()
            ):
                if analysis_version == "original" or saved_answer["revision"] == revision:
                    answer = saved_answer["answer"]
                    st.info(answer.summary)
                    if saved_answer.get("ai_highlight") is not None:
                        st.success(saved_answer["ai_highlight"].text)
                        st.caption(
                            "The highlighted statement was rendered from a verified row in the "
                            "deterministic result."
                        )
                    st.caption(
                        f"Source: {answer.source_version} · Method: {answer.method} · "
                        f"Rows used: {answer.valid_rows:,} · "
                        f"Rows excluded: {answer.excluded_rows:,} · "
                        f"Question interpretation: {saved_answer['interpretation_source']}"
                    )
                    st.caption(answer.limitations)
                    if answer.result_rows:
                        result_frame = pd.DataFrame(answer.result_rows)
                        _show_dataframe(result_frame, width="stretch", hide_index=True)
                        if answer.chart_kind == "bar" and len(result_frame.columns) >= 2:
                            result_figure = px.bar(
                                result_frame,
                                x=result_frame.columns[0],
                                y=result_frame.columns[-1],
                                labels={
                                    result_frame.columns[0]: str(result_frame.columns[0])
                                    .replace("_", " ")
                                    .title(),
                                    result_frame.columns[-1]: "Value",
                                },
                                title="Answer by group",
                            )
                            result_figure.update_traces(
                                marker_color=palette["primary"],
                                hovertemplate="%{x}<br>Value: %{y:,.3g}<extra></extra>",
                            )
                            st.plotly_chart(
                                style_chart(result_figure, palette),
                                width="stretch",
                                config={"displayModeBar": "hover"},
                            )
                        elif answer.chart_kind == "line":
                            result_figure = px.line(
                                result_frame,
                                x="month",
                                y="value",
                                markers=True,
                                labels={"month": "Month (UTC)", "value": "Value"},
                                title="Monthly answer",
                            )
                            result_figure.update_traces(
                                line={"color": palette["primary"], "width": 3},
                                marker={"color": palette["accent"], "size": 8},
                            )
                            st.plotly_chart(
                                style_chart(result_figure, palette),
                                width="stretch",
                                config={"displayModeBar": "hover"},
                            )

        with navigation[3]:
            st.subheader("Automated cleaning recommendations")
            st.caption(
                "Recommendations use deterministic, explainable rules on this session's data. "
                "No external AI service receives the dataset. "
                "Review each suggestion before previewing."
            )
            recommendations = build_recommendations(frame, quality=quality)
            if local_advisor is not None:
                if st.button(
                    "Prioritize existing recommendations with local AI",
                    key="insightiq_ai_cleaning_guidance_button",
                ):
                    try:
                        priority = local_advisor.prioritize_cleaning(recommendations)
                        st.session_state[AI_CLEANING_GUIDANCE_KEY] = {
                            "generation": generation,
                            "revision": analysis_revision,
                            "item_ids": priority.item_ids,
                        }
                    except AIAdapterError:
                        st.session_state.pop(AI_CLEANING_GUIDANCE_KEY, None)
                        st.warning(
                            "Local AI guidance is unavailable. The deterministic recommendations "
                            "remain available."
                        )
                guidance = st.session_state.get(AI_CLEANING_GUIDANCE_KEY)
                if (
                    guidance
                    and guidance["generation"] == generation
                    and guidance["revision"] == analysis_revision
                ):
                    labels = {
                        f"suggestion:{index}": suggestion["label"]
                        for index, suggestion in enumerate(recommendations["suggestions"])
                    }
                    labels.update(
                        {
                            f"review_note:{index}": f"Manual review — {note['column']}"
                            for index, note in enumerate(recommendations["review_notes"])
                        }
                    )
                    st.caption(
                        "AI review order uses existing deterministic suggestions and review notes. "
                        "It cannot add or apply a cleaning operation."
                    )
                    for index, item_id in enumerate(guidance["item_ids"], start=1):
                        st.markdown(f"{index}. {labels[item_id]}")
            selected_steps: list[dict[str, object]] = []
            for suggestion in recommendations["suggestions"]:
                checked = st.checkbox(
                    f"{suggestion['label']} · {suggestion['affected_rows']} affected",
                    value=True,
                    key=(
                        f"insightiq_auto_{st.session_state.get(REVISION_KEY, 0)}_{suggestion['id']}"
                    ),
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
                    "Review the combined result below. Each operation "
                    "is applied only to an isolated "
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
                impact[2].metric(
                    "Changed cells / removed rows", f"{automatic_preview.changed_cells:,}"
                )
                _show_dataframe(
                    automatic_preview.dataframe.head(PREVIEW_ROWS), width="stretch", hide_index=True
                )
                apply_col, discard_col = st.columns(2)
                if apply_col.button("Apply all selected recommendations", type="primary"):
                    if automatic_pending["base_revision"] != st.session_state.get(REVISION_KEY, 0):
                        st.error(
                            "The working data changed after this preview. Create a fresh preview."
                        )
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
                "Changes are prepared on a working copy. Review the impact "
                "and approve each operation. "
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
                _show_dataframe(
                    preview.dataframe.head(PREVIEW_ROWS), width="stretch", hide_index=True
                )
                approve_col, reject_col = st.columns(2)
                if approve_col.button("Approve and apply"):
                    if pending["base_revision"] != st.session_state.get(REVISION_KEY, 0):
                        st.error(
                            "The working data changed after this preview. Create a fresh preview."
                        )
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
                history_rows = [
                    {
                        "Operation": json.dumps(item["operation"], default=str, ensure_ascii=False),
                        "Rows": f"{item['rows_before']:,} → {item['rows_after']:,}",
                        "Columns": f"{item['columns_before']:,} → {item['columns_after']:,}",
                        "Blank cells": f"{item['missing_before']:,} → {item['missing_after']:,}",
                    }
                    for item in history
                ]
                _show_dataframe(history_rows, width="stretch", hide_index=True)
            cleaned_bytes = cleaned_csv_bytes(st.session_state.get(WORKING_KEY, frame))
            if st.session_state.get(UNDO_KEY):
                final_actions = st.columns([1, 1], gap="medium")
                if final_actions[0].button("Undo last operation"):
                    st.session_state[WORKING_KEY] = st.session_state[UNDO_KEY].pop()
                    st.session_state[HISTORY_KEY].pop()
                    st.session_state[REVISION_KEY] += 1
                    st.session_state.pop(PREVIEW_KEY, None)
                    st.rerun()
                final_actions[1].download_button(
                    "Download cleaned CSV",
                    cleaned_bytes,
                    file_name=f"{loaded.filename.rsplit('.', 1)[0]}_cleaned.csv",
                    mime="text/csv",
                )
            else:
                st.download_button(
                    "Download cleaned CSV",
                    cleaned_bytes,
                    file_name=f"{loaded.filename.rsplit('.', 1)[0]}_cleaned.csv",
                    mime="text/csv",
                )


if __name__ == "__main__":
    main()
