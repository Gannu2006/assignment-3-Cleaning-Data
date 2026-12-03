# Data Cleaning & Reporting Automation

An end-to-end Python and Streamlit application that automates dataset profiling, data cleaning, anomaly detection, visual analytics, and audit-ready reporting for CSV and Excel files.

---

## Project Overview

Raw datasets collected from real-world systems frequently contain missing values, duplicate records, inconsistent text formatting, extra whitespace, and invalid entries (such as negative ages or malformed email addresses). Manually cleaning these files is repetitive and error-prone.

**Data Cleaning & Reporting Automation** provides both a reusable Python cleaning engine (`cleaning.py`) and an interactive Streamlit web dashboard (`app.py`) to transform raw CSV/Excel datasets into clean, standardized data while automatically generating summary reports and visualizations.

---

## Objectives

- Automate the ingestion of CSV (`.csv`) and Excel (`.xlsx`, `.xls`) datasets while preserving the original uploaded data.
- Detect and remediate missing values, duplicate records, whitespace issues, inconsistent casing/labels, and invalid domain values.
- Standardize column headers into clean `snake_case` format.
- Generate automated text reports (`cleaning_report.txt`), cleaned datasets (`cleaned_data.csv`), and visual charts.
- Provide an intuitive, interactive Streamlit dashboard for non-technical and technical users alike.

---

## Technologies Used

- **Python 3.10+**
- **Pandas & NumPy** — Data manipulation, profiling, imputation, and deduplication
- **OpenPyXL** — Excel (`.xlsx` / `.xls`) file support
- **Streamlit** — Interactive web dashboard and file download controls
- **Plotly** — Interactive dashboard charts and distributions
- **Matplotlib** — Automated static report charts saved to `output/`

---

## Features

### Automated Data Cleaning (`cleaning.py`)
- **Multi-format Loading:** Supports `.csv`, `.xlsx`, and `.xls` files.
- **Original Data Preservation:** Operates on deep copies so the original dataset remains untouched.
- **Column Standardization:** Converts headers to clean `snake_case` (e.g., `Purchase Amount` → `purchase_amount`).
- **Whitespace & Text Normalization:** Trims leading/trailing spaces, collapses multiple internal spaces, and normalizes missing tokens (`N/A`, `null`, `unknown`, etc.).
- **Inconsistent Data Standardization:** Maps gender variants (`m`, `MALE`, `f`, `female` → `Male`, `Female`), title-cases names and cities, and lowercases emails.
- **Invalid Value Detection:** Flags and remediates out-of-range ages (`< 0` or `> 120`), negative salaries/purchase amounts, and malformed email addresses.
- **Duplicate Removal:** Identifies exact duplicates and removes duplicates remaining after text normalization.
- **Configurable Missing Value Handling:** Supports `median` / `mean` / `drop` for numeric columns and `mode` / `unknown` / `drop` for categorical columns.

### Automated Reporting & Visualizations
- Exports `output/cleaned_data.csv`
- Exports `output/cleaning_report.txt` with before-and-after metrics, column mappings, missing value analysis, duplicate analysis, invalid values, and an action log
- Exports PNG charts to `output/`:
  - `missing_values_analysis.png`
  - `before_after_comparison.png`
  - `cleaned_distributions.png`

### Interactive Streamlit Dashboard (`app.py`)
- Upload CSV/Excel files or load the built-in `data/sample_data.csv`
- Configure missing-value and deduplication strategies in the sidebar
- View KPI cards with before-vs-after deltas
- Inspect Original vs. Cleaned datasets, Missingness & Duplicate tables, Interactive Plotly charts, and download buttons for `cleaned_data.csv` and `cleaning_report.txt`

---

## Project Structure

```text
Data-Cleaning-Reporting-Automation/
├── app.py                  # Interactive Streamlit dashboard
├── cleaning.py             # Core data cleaning, reporting & visualization engine
├── requirements.txt        # Python dependencies
├── README.md               # Project documentation
├── .gitignore              # Git ignore rules
├── data/
│   └── sample_data.csv     # Realistic sample dataset with anomalies
└── output/                 # Generated cleaned CSV, report, and PNG charts
```

---

## Installation Instructions

1. **Clone the repository** (or navigate to the project folder):
   ```bash
   cd Data-Cleaning-Reporting-Automation
   ```

2. **Create and activate a virtual environment** (recommended):
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS/Linux
   source .venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

---

## How to Run the Application

### Option 1: Run the Interactive Streamlit Dashboard
```bash
streamlit run app.py
```
Then open the local URL shown in your terminal (typically `http://localhost:8501`).

### Option 2: Run the Automated CLI Pipeline on `sample_data.csv`
```bash
python cleaning.py
```
This processes `data/sample_data.csv` and writes all outputs to the `output/` directory.

---

## Sample Output

Running `python cleaning.py` on `data/sample_data.csv` produces:

```text
======================================================================
DATA CLEANING & REPORTING AUTOMATION - EXECUTION REPORT
======================================================================
1. BEFORE vs AFTER SUMMARY
----------------------------------------------------------------------
Metric                                  Before           After
Total Rows                                  30              26
Total Columns                                8               8
Missing Cells                                8               0
Missing Percentage (%)                    3.33            0.00
Duplicate Rows                               4               0
```

Generated files in `output/`:
- `output/cleaned_data.csv`
- `output/cleaning_report.txt`
- `output/missing_values_analysis.png`
- `output/before_after_comparison.png`
- `output/cleaned_distributions.png`

---

## Screenshots & Visualizations

### Missing Values Analysis
![Missing Values Analysis](output/missing_values_analysis.png)

### Before vs After Data Quality Comparison
![Before vs After Comparison](output/before_after_comparison.png)

### Cleaned Numeric Distributions
![Cleaned Distributions](output/cleaned_distributions.png)
