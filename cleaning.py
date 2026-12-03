"""
Data Cleaning & Reporting Automation Module.

Provides end-to-end dataset loading (CSV/Excel), profiling, data cleaning,
invalid value detection, automated reporting, and visualization generation.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, BinaryIO

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

GENDER_MAP: dict[str, str] = {
    "m": "Male",
    "male": "Male",
    "man": "Male",
    "f": "Female",
    "female": "Female",
    "woman": "Female",
    "other": "Other",
    "non-binary": "Other",
    "nonbinary": "Other",
}

MISSING_TOKENS = {"", "na", "n/a", "null", "none", "nan", "unknown", "-", "--"}


@dataclass
class CleaningResult:
    """Container for original data, cleaned data, metrics, and output paths."""

    raw_df: pd.DataFrame
    cleaned_df: pd.DataFrame
    column_mapping: dict[str, str]
    before_stats: dict[str, Any]
    after_stats: dict[str, Any]
    missing_analysis: pd.DataFrame
    duplicate_analysis: dict[str, Any]
    invalid_values: dict[str, dict[str, Any]]
    actions_log: list[str] = field(default_factory=list)
    report_text: str = ""
    output_files: dict[str, str] = field(default_factory=dict)


def load_dataset(file_source: str | Path | BinaryIO, filename: str | None = None) -> pd.DataFrame:
    """Load a CSV or Excel dataset from a file path or file-like object."""
    if isinstance(file_source, (str, Path)):
        path = Path(file_source)
        ext = path.suffix.lower()
        if ext == ".csv":
            return pd.read_csv(path)
        if ext in {".xlsx", ".xls"}:
            return pd.read_excel(path)
        raise ValueError(f"Unsupported file format: {ext}. Please upload a CSV or Excel file.")

    name = filename or getattr(file_source, "name", "")
    ext = Path(name).suffix.lower()
    if ext == ".csv":
        return pd.read_csv(file_source)
    if ext in {".xlsx", ".xls"}:
        return pd.read_excel(file_source)
    raise ValueError(f"Unsupported file format: {ext}. Please upload a CSV or Excel file.")


def standardize_column_name(col: str) -> str:
    """Convert a column name to snake_case without extra whitespace."""
    cleaned = re.sub(r"\s+", " ", str(col)).strip().lower()
    cleaned = re.sub(r"[^a-z0-9]+", "_", cleaned)
    return cleaned.strip("_") or "unnamed_column"


def analyze_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """Return per-column missing value counts and percentages."""
    total_rows = len(df)
    missing_counts = df.isna().sum()
    missing_pct = (missing_counts / total_rows * 100).round(2) if total_rows > 0 else 0.0
    summary = pd.DataFrame(
        {
            "Column": df.columns,
            "Data Type": [str(dtype) for dtype in df.dtypes],
            "Missing Count": missing_counts.values,
            "Missing (%)": missing_pct.values if isinstance(missing_pct, pd.Series) else missing_pct,
        }
    )
    return summary.sort_values(by="Missing Count", ascending=False).reset_index(drop=True)


def analyze_duplicates(df: pd.DataFrame) -> dict[str, Any]:
    """Return duplicate record count, percentage, and sample duplicate rows."""
    dup_mask = df.duplicated(keep="first")
    dup_count = int(dup_mask.sum())
    total_rows = len(df)
    dup_pct = round((dup_count / total_rows * 100), 2) if total_rows > 0 else 0.0
    return {
        "duplicate_count": dup_count,
        "duplicate_percentage": dup_pct,
        "total_rows": total_rows,
        "unique_rows": total_rows - dup_count,
        "duplicate_rows_df": df[df.duplicated(keep=False)].copy(),
    }


def compute_dataset_stats(df: pd.DataFrame) -> dict[str, Any]:
    """Compute high-level summary statistics for a DataFrame."""
    total_cells = int(df.shape[0] * df.shape[1])
    missing_cells = int(df.isna().sum().sum())
    missing_pct = round((missing_cells / total_cells * 100), 2) if total_cells > 0 else 0.0
    return {
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "total_cells": total_cells,
        "missing_cells": missing_cells,
        "missing_percentage": missing_pct,
        "duplicate_rows": int(df.duplicated().sum()),
        "numeric_columns": len(df.select_dtypes(include=[np.number]).columns),
        "categorical_columns": len(df.select_dtypes(exclude=[np.number]).columns),
    }


def _clean_text_series(series: pd.Series) -> pd.Series:
    """Strip and collapse internal spaces in string values while preserving NaNs."""
    def _normalize(val: Any) -> Any:
        if pd.isna(val):
            return np.nan
        text = re.sub(r"\s+", " ", str(val)).strip()
        if text.lower() in MISSING_TOKENS:
            return np.nan
        return text

    return series.map(_normalize)


def _detect_and_fix_invalid_values(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, dict[str, Any]], list[str]]:
    """Detect invalid values in known domain columns and convert them to NaN for imputation."""
    invalid_report: dict[str, dict[str, Any]] = {}
    logs: list[str] = []

    if "age" in df.columns:
        df["age"] = pd.to_numeric(df["age"], errors="coerce")
        invalid_age_mask = df["age"].notna() & ((df["age"] < 0) | (df["age"] > 120))
        count = int(invalid_age_mask.sum())
        if count > 0:
            samples = df.loc[invalid_age_mask, "age"].tolist()
            invalid_report["age"] = {
                "rule": "Must be between 0 and 120",
                "count": count,
                "samples": samples,
            }
            df.loc[invalid_age_mask, "age"] = np.nan
            logs.append(f"Flagged {count} invalid 'age' value(s) outside [0, 120]: {samples}")

    for col in ("salary", "purchase_amount"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            invalid_neg_mask = df[col].notna() & (df[col] < 0)
            count = int(invalid_neg_mask.sum())
            if count > 0:
                samples = df.loc[invalid_neg_mask, col].tolist()
                invalid_report[col] = {
                    "rule": "Must be non-negative (>= 0)",
                    "count": count,
                    "samples": samples,
                }
                df.loc[invalid_neg_mask, col] = np.nan
                logs.append(f"Flagged {count} negative '{col}' value(s): {samples}")

    if "email" in df.columns:
        non_null_email = df["email"].notna()
        invalid_email_mask = non_null_email & ~df["email"].astype(str).str.match(EMAIL_REGEX)
        count = int(invalid_email_mask.sum())
        if count > 0:
            samples = df.loc[invalid_email_mask, "email"].tolist()
            invalid_report["email"] = {
                "rule": "Must match valid email format (user@domain.tld)",
                "count": count,
                "samples": samples,
            }
            df.loc[invalid_email_mask, "email"] = np.nan
            logs.append(f"Flagged {count} invalid 'email' value(s): {samples}")

    return df, invalid_report, logs


def _standardize_domain_values(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Standardize inconsistent casing and categorical labels."""
    logs: list[str] = []

    if "gender" in df.columns:
        def _map_gender(val: Any) -> Any:
            if pd.isna(val):
                return np.nan
            key = str(val).strip().lower()
            return GENDER_MAP.get(key, str(val).strip().title())

        df["gender"] = df["gender"].map(_map_gender)
        logs.append("Standardized 'gender' values (e.g., m/MALE -> Male, f/female -> Female).")

    for col in ("customer_name", "city"):
        if col in df.columns:
            df[col] = df[col].map(lambda v: str(v).title() if pd.notna(v) else np.nan)
            logs.append(f"Standardized '{col}' to Title Case.")

    if "email" in df.columns:
        df["email"] = df["email"].map(lambda v: str(v).lower() if pd.notna(v) else np.nan)
        logs.append("Normalized 'email' addresses to lowercase.")

    return df, logs


def _handle_missing_values(
    df: pd.DataFrame,
    numeric_strategy: str = "median",
    categorical_strategy: str = "mode",
) -> tuple[pd.DataFrame, list[str]]:
    """Impute or drop missing values across numeric and categorical columns."""
    logs: list[str] = []

    if numeric_strategy == "drop" or categorical_strategy == "drop":
        before = len(df)
        df = df.dropna().reset_index(drop=True)
        logs.append(f"Dropped {before - len(df)} row(s) containing missing values.")
        return df, logs

    for col in df.columns:
        missing_count = int(df[col].isna().sum())
        if missing_count == 0:
            continue

        if pd.api.types.is_numeric_dtype(df[col]):
            if numeric_strategy == "mean":
                fill_val = df[col].mean()
            else:
                fill_val = df[col].median()

            if pd.isna(fill_val):
                fill_val = 0
            if col == "age":
                fill_val = int(round(float(fill_val)))
            else:
                fill_val = round(float(fill_val), 2)

            df[col] = df[col].fillna(fill_val)
            logs.append(f"Imputed {missing_count} missing value(s) in '{col}' with {numeric_strategy} ({fill_val}).")
        else:
            if col == "email":
                fill_val = "not_provided@unknown.com"
            elif categorical_strategy == "unknown":
                fill_val = "Unknown"
            else:
                mode_series = df[col].dropna().mode()
                fill_val = mode_series.iloc[0] if not mode_series.empty else "Unknown"

            df[col] = df[col].fillna(fill_val)
            logs.append(f"Imputed {missing_count} missing value(s) in '{col}' with '{fill_val}'.")

    if "age" in df.columns and pd.api.types.is_numeric_dtype(df["age"]):
        df["age"] = df["age"].round().astype("Int64")

    return df, logs


def clean_dataset(
    raw_df: pd.DataFrame,
    numeric_strategy: str = "median",
    categorical_strategy: str = "mode",
    remove_duplicates: bool = True,
) -> CleaningResult:
    """
    Execute the complete data cleaning pipeline on a copy of raw_df.
    The original raw_df is never mutated.
    """
    original_df = raw_df.copy(deep=True)
    df = raw_df.copy(deep=True)
    actions_log: list[str] = []

    before_stats = compute_dataset_stats(original_df)
    missing_analysis = analyze_missing_values(original_df)
    duplicate_analysis = analyze_duplicates(original_df)

    # 1. Standardize column names
    column_mapping = {str(col): standardize_column_name(str(col)) for col in df.columns}
    df.columns = [column_mapping[str(col)] for col in df.columns]
    actions_log.append(f"Standardized {len(df.columns)} column names to snake_case.")

    # 2. Remove unnecessary whitespace in text columns
    text_cols = df.select_dtypes(include=["object", "string"]).columns.tolist()
    for col in text_cols:
        df[col] = _clean_text_series(df[col])
    if text_cols:
        actions_log.append(f"Trimmed and normalized whitespace in {len(text_cols)} text column(s).")

    # 3. Standardize inconsistent categorical/text formatting
    df, domain_logs = _standardize_domain_values(df)
    actions_log.extend(domain_logs)

    # 4. Detect and neutralize invalid values
    df, invalid_values, invalid_logs = _detect_and_fix_invalid_values(df)
    actions_log.extend(invalid_logs)

    # 5. Remove duplicate records (after text & casing normalization so near-duplicates match)
    if remove_duplicates:
        before_dup = len(df)
        df = df.drop_duplicates(keep="first").reset_index(drop=True)
        removed_dups = before_dup - len(df)
        duplicate_analysis["duplicates_removed_after_normalization"] = removed_dups
        actions_log.append(f"Removed {removed_dups} duplicate record(s) (after text normalization).")
    else:
        duplicate_analysis["duplicates_removed_after_normalization"] = 0

    # 6. Handle missing values
    df, missing_logs = _handle_missing_values(
        df,
        numeric_strategy=numeric_strategy,
        categorical_strategy=categorical_strategy,
    )
    actions_log.extend(missing_logs)

    after_stats = compute_dataset_stats(df)

    result = CleaningResult(
        raw_df=original_df,
        cleaned_df=df,
        column_mapping=column_mapping,
        before_stats=before_stats,
        after_stats=after_stats,
        missing_analysis=missing_analysis,
        duplicate_analysis=duplicate_analysis,
        invalid_values=invalid_values,
        actions_log=actions_log,
    )
    result.report_text = generate_cleaning_report(result)
    return result


def generate_cleaning_report(result: CleaningResult) -> str:
    """Format a comprehensive plain-text data cleaning report."""
    b = result.before_stats
    a = result.after_stats
    dup = result.duplicate_analysis
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        "=" * 70,
        "DATA CLEANING & REPORTING AUTOMATION - EXECUTION REPORT",
        "=" * 70,
        f"Generated At: {timestamp}",
        "",
        "1. BEFORE vs AFTER SUMMARY",
        "-" * 70,
        f"{'Metric':<30} {'Before':>15} {'After':>15}",
        f"{'Total Rows':<30} {b['rows']:>15} {a['rows']:>15}",
        f"{'Total Columns':<30} {b['columns']:>15} {a['columns']:>15}",
        f"{'Missing Cells':<30} {b['missing_cells']:>15} {a['missing_cells']:>15}",
        f"{'Missing Percentage (%)':<30} {b['missing_percentage']:>15.2f} {a['missing_percentage']:>15.2f}",
        f"{'Duplicate Rows':<30} {b['duplicate_rows']:>15} {a['duplicate_rows']:>15}",
        "",
        "2. COLUMN NAME STANDARDIZATION",
        "-" * 70,
    ]
    for orig, std in result.column_mapping.items():
        lines.append(f"  {orig}  ->  {std}")

    lines.extend([
        "",
        "3. MISSING VALUE ANALYSIS (ORIGINAL DATASET)",
        "-" * 70,
        result.missing_analysis.to_string(index=False),
        "",
        "4. DUPLICATE RECORD ANALYSIS",
        "-" * 70,
        f"Exact Duplicates in Original Data      : {dup['duplicate_count']} ({dup['duplicate_percentage']}%)",
        f"Duplicates Removed After Normalization : {dup.get('duplicates_removed_after_normalization', dup['duplicate_count'])}",
        "",
        "5. INVALID VALUES DETECTED & REMEDIATED",
        "-" * 70,
    ])

    if result.invalid_values:
        for col, info in result.invalid_values.items():
            lines.append(f"  - {col}: {info['count']} invalid value(s) | Rule: {info['rule']} | Samples: {info['samples']}")
    else:
        lines.append("  No invalid values detected.")

    lines.extend([
        "",
        "6. CLEANING ACTIONS LOG",
        "-" * 70,
    ])
    for idx, action in enumerate(result.actions_log, start=1):
        lines.append(f"  {idx}. {action}")

    lines.extend(["", "=" * 70, "END OF REPORT", "=" * 70])
    return "\n".join(lines)


def generate_visualizations(result: CleaningResult, output_dir: str | Path) -> dict[str, str]:
    """Generate and save matplotlib summary charts to output_dir."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    saved_charts: dict[str, str] = {}

    # Chart 1: Missing Values per Column (Before Cleaning)
    missing_df = result.missing_analysis
    if not missing_df.empty:
        fig, ax = plt.subplots(figsize=(9, 4.5))
        colors = ["#ef4444" if c > 0 else "#10b981" for c in missing_df["Missing Count"]]
        ax.barh(missing_df["Column"], missing_df["Missing Count"], color=colors)
        ax.invert_yaxis()
        ax.set_xlabel("Missing Value Count")
        ax.set_title("Missing Values by Column (Original Dataset)")
        ax.grid(axis="x", linestyle="--", alpha=0.4)
        plt.tight_layout()
        chart1 = out_path / "missing_values_analysis.png"
        fig.savefig(chart1, dpi=150)
        plt.close(fig)
        saved_charts["missing_values_chart"] = str(chart1)

    # Chart 2: Before vs After Quality Metrics
    fig, ax = plt.subplots(figsize=(7, 4.5))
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
    x = np.arange(len(metrics))
    width = 0.35
    ax.bar(x - width / 2, before_vals, width, label="Before Cleaning", color="#f59e0b")
    ax.bar(x + width / 2, after_vals, width, label="After Cleaning", color="#3b82f6")
    ax.set_xticks(x)
    ax.set_xticklabels(metrics)
    ax.set_ylabel("Count")
    ax.set_title("Data Quality Comparison: Before vs After Cleaning")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    chart2 = out_path / "before_after_comparison.png"
    fig.savefig(chart2, dpi=150)
    plt.close(fig)
    saved_charts["before_after_chart"] = str(chart2)

    # Chart 3: Cleaned Numeric Distributions (if numeric columns exist)
    num_cols = [
        c for c in result.cleaned_df.select_dtypes(include=[np.number]).columns
        if c != "customer_id"
    ][:3]
    if num_cols:
        fig, axes = plt.subplots(1, len(num_cols), figsize=(4.5 * len(num_cols), 4))
        if len(num_cols) == 1:
            axes = [axes]
        for ax, col in zip(axes, num_cols):
            ax.hist(result.cleaned_df[col].dropna(), bins=10, color="#6366f1", edgecolor="white", alpha=0.85)
            ax.set_title(f"{col} Distribution")
            ax.set_xlabel(col)
            ax.set_ylabel("Frequency")
            ax.grid(axis="y", linestyle="--", alpha=0.35)
        plt.tight_layout()
        chart3 = out_path / "cleaned_distributions.png"
        fig.savefig(chart3, dpi=150)
        plt.close(fig)
        saved_charts["distributions_chart"] = str(chart3)

    return saved_charts


def save_outputs(result: CleaningResult, output_dir: str | Path = "output") -> dict[str, str]:
    """Save cleaned_data.csv, cleaning_report.txt, and PNG charts to output_dir."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    cleaned_csv_path = out_path / "cleaned_data.csv"
    report_txt_path = out_path / "cleaning_report.txt"

    result.cleaned_df.to_csv(cleaned_csv_path, index=False)
    report_txt_path.write_text(result.report_text, encoding="utf-8")

    output_files = {
        "cleaned_csv": str(cleaned_csv_path),
        "cleaning_report": str(report_txt_path),
    }
    output_files.update(generate_visualizations(result, out_path))
    result.output_files = output_files
    return output_files


def run_pipeline(
    file_source: str | Path | BinaryIO,
    output_dir: str | Path = "output",
    filename: str | None = None,
    numeric_strategy: str = "median",
    categorical_strategy: str = "mode",
    remove_duplicates: bool = True,
) -> CleaningResult:
    """Load dataset, run cleaning pipeline, and persist all outputs."""
    raw_df = load_dataset(file_source, filename=filename)
    result = clean_dataset(
        raw_df,
        numeric_strategy=numeric_strategy,
        categorical_strategy=categorical_strategy,
        remove_duplicates=remove_duplicates,
    )
    save_outputs(result, output_dir=output_dir)
    return result


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent
    sample_path = base_dir / "data" / "sample_data.csv"
    out_dir = base_dir / "output"
    res = run_pipeline(sample_path, output_dir=out_dir)
    print(res.report_text)
    print("\nSaved output files:")
    for key, val in res.output_files.items():
        print(f"  - {key}: {val}")
