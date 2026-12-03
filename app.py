"""
Interactive Streamlit Dashboard for Data Cleaning & Reporting Automation.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from cleaning import (
    CleaningResult,
    analyze_duplicates,
    analyze_missing_values,
    clean_dataset,
    compute_dataset_stats,
    load_dataset,
    save_outputs,
)

BASE_DIR = Path(__file__).resolve().parent
SAMPLE_DATA_PATH = BASE_DIR / "data" / "sample_data.csv"
OUTPUT_DIR = BASE_DIR / "output"


st.set_page_config(
    page_title="Data Cleaning & Reporting Automation",
    page_icon="🧹",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .main-header {
        background: linear-gradient(135deg, #1e3a8a 0%, #2563eb 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 1.5rem;
    }
    .main-header h1 {
        margin: 0;
        font-size: 1.9rem;
        font-weight: 700;
    }
    .main-header p {
        margin: 0.4rem 0 0 0;
        opacity: 0.9;
        font-size: 0.98rem;
    }
    div[data-testid="stMetric"] {
        background-color: rgba(37, 99, 235, 0.06);
        border: 1px solid rgba(37, 99, 235, 0.18);
        padding: 0.9rem 1rem;
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _render_header() -> None:
    st.markdown(
        """
        <div class="main-header">
            <h1>🧹 Data Cleaning & Reporting Automation</h1>
            <p>Upload CSV or Excel datasets, detect anomalies, automate cleaning, and export audit-ready reports.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _init_session_state() -> None:
    if "raw_df" not in st.session_state:
        st.session_state.raw_df = None
    if "dataset_name" not in st.session_state:
        st.session_state.dataset_name = None
    if "cleaning_result" not in st.session_state:
        st.session_state.cleaning_result = None


def _render_sidebar() -> tuple[str, str, bool, bool]:
    with st.sidebar:
        st.header("1. Data Source")
        uploaded_file = st.file_uploader(
            "Upload CSV or Excel file",
            type=["csv", "xlsx", "xls"],
            help="Supported formats: .csv, .xlsx, .xls",
        )

        if uploaded_file is not None:
            file_sig = f"{uploaded_file.name}_{uploaded_file.size}"
            if st.session_state.get("file_sig") != file_sig:
                try:
                    df = load_dataset(uploaded_file, filename=uploaded_file.name)
                    st.session_state.raw_df = df
                    st.session_state.dataset_name = uploaded_file.name
                    st.session_state.file_sig = file_sig
                    st.session_state.cleaning_result = None
                except Exception as exc:
                    st.error(f"Failed to load file: {exc}")

        if st.button("Load Sample Dataset", use_container_width=True):
            if SAMPLE_DATA_PATH.exists():
                st.session_state.raw_df = load_dataset(SAMPLE_DATA_PATH)
                st.session_state.dataset_name = SAMPLE_DATA_PATH.name
                st.session_state.file_sig = "sample_data.csv"
                st.session_state.cleaning_result = None
            else:
                st.error("Sample dataset not found at data/sample_data.csv.")

        st.divider()
        st.header("2. Cleaning Configuration")
        numeric_strategy = st.selectbox(
            "Numeric Missing Values",
            options=["median", "mean", "drop"],
            index=0,
            help="Strategy to handle missing values in numeric columns.",
        )
        categorical_strategy = st.selectbox(
            "Categorical Missing Values",
            options=["mode", "unknown", "drop"],
            index=0,
            help="Strategy to handle missing values in text/categorical columns.",
        )
        remove_duplicates = st.checkbox(
            "Remove Duplicate Records",
            value=True,
            help="Drops duplicate rows after whitespace and casing normalization.",
        )

        st.divider()
        run_cleaning_clicked = st.button(
            "✨ Run Data Cleaning",
            type="primary",
            use_container_width=True,
            disabled=st.session_state.raw_df is None,
        )

    return numeric_strategy, categorical_strategy, remove_duplicates, run_cleaning_clicked


def _render_kpis(raw_df: pd.DataFrame, result: CleaningResult | None) -> None:
    raw_stats = compute_dataset_stats(raw_df)
    if result is None:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Rows", raw_stats["rows"])
        c2.metric("Total Columns", raw_stats["columns"])
        c3.metric("Missing Cells", f"{raw_stats['missing_cells']} ({raw_stats['missing_percentage']}%)")
        c4.metric("Duplicate Rows", raw_stats["duplicate_rows"])
    else:
        after = result.after_stats
        before = result.before_stats
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Rows", after["rows"], delta=after["rows"] - before["rows"])
        c2.metric("Total Columns", after["columns"])
        c3.metric(
            "Missing Cells",
            f"{after['missing_cells']} ({after['missing_percentage']}%)",
            delta=after["missing_cells"] - before["missing_cells"],
            delta_color="inverse",
        )
        c4.metric(
            "Duplicate Rows",
            after["duplicate_rows"],
            delta=after["duplicate_rows"] - before["duplicate_rows"],
            delta_color="inverse",
        )


def _render_preview_tab(raw_df: pd.DataFrame, result: CleaningResult | None) -> None:
    st.subheader("Original Dataset Preview (Preserved)")
    st.dataframe(raw_df, use_container_width=True, height=280)

    if result is not None:
        st.subheader("Cleaned Dataset Preview")
        st.dataframe(result.cleaned_df, use_container_width=True, height=280)

        with st.expander("Column Name Standardization Mapping"):
            mapping_df = pd.DataFrame(
                list(result.column_mapping.items()),
                columns=["Original Column", "Standardized Column"],
            )
            st.dataframe(mapping_df, use_container_width=True, hide_index=True)
    else:
        st.info("Click **✨ Run Data Cleaning** in the sidebar to generate the cleaned dataset.")


def _render_quality_tab(raw_df: pd.DataFrame, result: CleaningResult | None) -> None:
    col_left, col_right = st.columns(2)

    missing_df = result.missing_analysis if result is not None else analyze_missing_values(raw_df)
    dup_info = result.duplicate_analysis if result is not None else analyze_duplicates(raw_df)

    with col_left:
        st.subheader("Missing Values Analysis")
        st.dataframe(missing_df, use_container_width=True, hide_index=True)

    with col_right:
        st.subheader("Duplicate Records Analysis")
        st.write(f"- **Exact Duplicates Detected:** {dup_info['duplicate_count']} ({dup_info['duplicate_percentage']}%)")
        st.write(f"- **Unique Rows in Original:** {dup_info['unique_rows']}")
        if result is not None:
            st.write(
                f"- **Duplicates Removed After Normalization:** "
                f"{dup_info.get('duplicates_removed_after_normalization', dup_info['duplicate_count'])}"
            )
        if not dup_info["duplicate_rows_df"].empty:
            with st.expander("View Duplicate Rows in Original Dataset"):
                st.dataframe(dup_info["duplicate_rows_df"], use_container_width=True)
        else:
            st.success("No exact duplicate rows found in the original dataset.")

    if result is not None:
        st.subheader("Invalid Values Detected & Remediated")
        if result.invalid_values:
            inv_rows = [
                {
                    "Column": col,
                    "Count": info["count"],
                    "Validation Rule": info["rule"],
                    "Flagged Samples": ", ".join(map(str, info["samples"])),
                }
                for col, info in result.invalid_values.items()
            ]
            st.dataframe(pd.DataFrame(inv_rows), use_container_width=True, hide_index=True)
        else:
            st.success("No invalid domain values detected.")


def _render_visualizations_tab(raw_df: pd.DataFrame, result: CleaningResult | None) -> None:
    missing_df = result.missing_analysis if result is not None else analyze_missing_values(raw_df)

    c1, c2 = st.columns(2)
    with c1:
        fig_missing = px.bar(
            missing_df,
            x="Missing Count",
            y="Column",
            orientation="h",
            title="Missing Values by Column (Original Dataset)",
            color="Missing Count",
            color_continuous_scale="Reds",
        )
        fig_missing.update_layout(yaxis={"categoryorder": "total ascending"}, height=380)
        st.plotly_chart(fig_missing, use_container_width=True)

    with c2:
        if result is not None:
            metrics = ["Total Rows", "Missing Cells", "Duplicate Rows"]
            before_vals = [
                result.before_stats["rows"],
                result.before_stats["missing_cells"],
                result.before_stats["duplicate_rows"],
            ]
            after_vals = [
                result.after_stats["rows"],
                result.after_stats["missing_cells"],
                result.after_stats["duplicate_rows"],
            ]
            fig_comp = go.Figure(
                data=[
                    go.Bar(name="Before Cleaning", x=metrics, y=before_vals, marker_color="#f59e0b"),
                    go.Bar(name="After Cleaning", x=metrics, y=after_vals, marker_color="#2563eb"),
                ]
            )
            fig_comp.update_layout(
                barmode="group",
                title="Before vs After Data Quality Comparison",
                height=380,
            )
            st.plotly_chart(fig_comp, use_container_width=True)
        else:
            st.info("Run data cleaning to view Before vs After comparison charts.")

    if result is not None:
        cleaned = result.cleaned_df
        num_cols = [c for c in cleaned.select_dtypes(include=[np.number]).columns if c != "customer_id"]
        cat_cols = [
            c for c in cleaned.select_dtypes(exclude=[np.number]).columns
            if cleaned[c].nunique() <= 20
        ]

        c3, c4 = st.columns(2)
        with c3:
            if num_cols:
                selected_num = st.selectbox("Select Numeric Column Distribution", num_cols)
                fig_hist = px.histogram(
                    cleaned,
                    x=selected_num,
                    nbins=15,
                    title=f"Distribution of {selected_num} (Cleaned)",
                    color_discrete_sequence=["#4f46e5"],
                )
                fig_hist.update_layout(height=360)
                st.plotly_chart(fig_hist, use_container_width=True)
        with c4:
            if cat_cols:
                selected_cat = st.selectbox("Select Categorical Breakdown", cat_cols)
                counts = cleaned[selected_cat].value_counts().reset_index()
                counts.columns = [selected_cat, "Count"]
                fig_cat = px.bar(
                    counts,
                    x=selected_cat,
                    y="Count",
                    title=f"Category Counts: {selected_cat} (Cleaned)",
                    color=selected_cat,
                )
                fig_cat.update_layout(height=360, showlegend=False)
                st.plotly_chart(fig_cat, use_container_width=True)


def _render_report_tab(result: CleaningResult | None) -> None:
    if result is None:
        st.info("Run data cleaning to generate the automated report and download files.")
        return

    col1, col2 = st.columns(2)
    csv_bytes = result.cleaned_df.to_csv(index=False).encode("utf-8")
    report_bytes = result.report_text.encode("utf-8")

    with col1:
        st.download_button(
            label="⬇️ Download Cleaned CSV (cleaned_data.csv)",
            data=csv_bytes,
            file_name="cleaned_data.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with col2:
        st.download_button(
            label="⬇️ Download Cleaning Report (cleaning_report.txt)",
            data=report_bytes,
            file_name="cleaning_report.txt",
            mime="text/plain",
            use_container_width=True,
        )

    st.subheader("Automated Cleaning Report")
    st.code(result.report_text, language="text")


def main() -> None:
    _init_session_state()
    _render_header()

    numeric_strategy, categorical_strategy, remove_duplicates, run_clicked = _render_sidebar()

    if st.session_state.raw_df is None and SAMPLE_DATA_PATH.exists():
        st.session_state.raw_df = load_dataset(SAMPLE_DATA_PATH)
        st.session_state.dataset_name = SAMPLE_DATA_PATH.name
        st.session_state.file_sig = "sample_data.csv"

    raw_df = st.session_state.raw_df
    if raw_df is None:
        st.warning("Please upload a CSV or Excel dataset from the sidebar to begin.")
        return

    if run_clicked:
        with st.spinner("Running automated data cleaning and generating reports..."):
            result = clean_dataset(
                raw_df,
                numeric_strategy=numeric_strategy,
                categorical_strategy=categorical_strategy,
                remove_duplicates=remove_duplicates,
            )
            save_outputs(result, output_dir=OUTPUT_DIR)
            st.session_state.cleaning_result = result
        st.success(f"Data cleaning completed! Outputs saved to `{OUTPUT_DIR.name}/`.")

    result: CleaningResult | None = st.session_state.cleaning_result
    st.caption(f"Active Dataset: **{st.session_state.dataset_name}**")
    _render_kpis(raw_df, result)
    st.write("")

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "📋 Dataset Preview",
            "🔍 Quality & Missingness",
            "📊 Visualizations",
            "📄 Report & Downloads",
        ]
    )

    with tab1:
        _render_preview_tab(raw_df, result)
    with tab2:
        _render_quality_tab(raw_df, result)
    with tab3:
        _render_visualizations_tab(raw_df, result)
    with tab4:
        _render_report_tab(result)


if __name__ == "__main__":
    main()
