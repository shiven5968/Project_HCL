# Customer Segmentation Using RFM (Python | Oracle SQL | Power BI)

**Author:** Shivendra Pratap Singh  

An industry-grade **RFM (Recency, Frequency, Monetary)** customer segmentation and data warehousing project built on **541,909** real e-commerce transactions from the UCI Online Retail dataset.

![Star Schema ER Diagram](docs/images/er_star_schema.png)

---

## Key Results & Verification Highlights
- **Dataset Scope:** `541,909` raw lines -> `392,692` valid purchase lines (`8,872` refund/cancellation lines isolated; `5,268` exact duplicates removed; `135,037` guest rows without `CustomerID` audited & excluded; `40` zero/negative price rows excluded).
- **Customer Base:** `4,338` active customers | **Gross Revenue:** `£8,887,208.89` | **Net Revenue (after refunds):** `£8,288,930.66` | **Reference Date:** `2011-12-10`.
- **Top Pareto Finding:** **Champions** (`942` customers, `21.72%`) drive **`64.47%` of total revenue (`£5,729,483.37`)**, while **659 At Risk** customers represent **`£819,564.97` (`9.22%`)** in recoverable churn exposure.
- **100% Python–SQL–Manual Parity:**
  - `4,338 / 4,338` exact customer-level match between Python (`src/rfm_engine.py`) and SQL `NTILE(5) OVER (...)` (`src/verify_sql_parity.py`).
  - `20 / 20` sample customers verified with live Excel formulas (`01_RFM_20_Customer_Manual_Verification.xlsx`).
  - `4 / 4` `pytest` edge-case tests passing (one-time buyers, refunds/cancellations, score ties, empty segments).

---

## Repository Structure

```text
rfm-customer-segmentation/
├── data/
│   ├── raw/                        # UCI Online Retail raw dataset
│   └── processed/                  # Star-schema CSVs & audit tables
├── docs/
│   ├── images/                     # ER diagram & analytical PNG charts
│   ├── 01_Problem_Statement_and_KPIs.md
│   ├── 02_Data_Quality_Report.md
│   ├── 03_Insights_and_Recommendations.md
│   ├── 04_Power_BI_Dashboard_Blueprint.md
│   └── 05_Demo_Video_Script.md
├── notebooks/
│   └── rfm_customer_segmentation_analysis.ipynb
├── sql/
│   ├── 01_ddl_star_schema.sql      # Oracle DDL (Star Schema + FACT_REFUNDS + Indexes)
│   ├── 02_load_data.sql            # Staging deduplication & MERGE load scripts
│   ├── 03_rfm_analytics_queries.sql# Oracle NTILE(5), MoM growth, country & edge-case SQL
│   ├── 04_views_and_plsql.sql      # Reporting Views & PL/SQL SP_REFRESH_RFM_SEGMENTS
│   └── sqlldr_fact_transactions.ctl
├── src/
│   ├── config.py                   # Paths & 6 canonical segment definitions
│   ├── cleaning.py                 # Transaction cleaning & audit logger
│   ├── rfm_engine.py               # Deterministic NTILE(5) RFM & segment engine
│   ├── star_schema.py              # Star-schema CSV builder
│   ├── verify_sql_parity.py        # DuckDB SQL parity & 20-customer selector
│   ├── generate_visuals.py         # ER diagram & Matplotlib/Seaborn charts
│   ├── generate_deliverables.py    # Live-formula Excel, DOCX & PDF generator
│   └── run_pipeline.py             # End-to-end orchestrator
├── submission_output_files/        # Curated .xlsx, .docx, .pdf, .csv LMS deliverables
├── tests/
│   └── test_rfm_pipeline.py        # Pytest suite for all edge cases & SQL parity
├── pyproject.toml
└── README.md
```

---

## Analytical Visuals

| Segment Distribution & Revenue | R vs. F Score Heatmaps |
|---|---|
| ![Segment Distribution](docs/images/rfm_segment_distribution.png) | ![RF Matrix](docs/images/rfm_recency_frequency_matrix.png) |

| Monthly Revenue Trend | Top 10 Countries |
|---|---|
| ![Monthly Trend](docs/images/monthly_revenue_trend.png) | ![Top Countries](docs/images/top_countries_revenue.png) |

---

## How to Run Locally

```bash
# 1. Install dependencies using uv (or pip)
uv sync

# 2. Run the full cleaning, RFM scoring, SQL parity & deliverables pipeline
uv run python -m src.run_pipeline

# 3. Run automated edge-case & parity unit tests
uv run pytest -v
```

### Oracle SQL Execution Order
Run the scripts in `sql/` sequentially in Oracle SQL Developer, SQL*Plus, or Oracle Live SQL:
1. `sql/01_ddl_star_schema.sql`
2. Load `STG_ONLINE_RETAIL` (or load processed CSVs via `sqlldr_fact_transactions.ctl`) and run `sql/02_load_data.sql`
3. `sql/04_views_and_plsql.sql` (creates `SP_REFRESH_RFM_SEGMENTS` & Power BI views)
4. `sql/03_rfm_analytics_queries.sql` (runs verification & KPI queries)

### Power BI Dashboard Setup
Follow [docs/04_Power_BI_Dashboard_Blueprint.md](docs/04_Power_BI_Dashboard_Blueprint.md) to connect Power BI Desktop to the exported CSVs in `data/processed/` (or the Oracle views) and apply the provided DAX measures, 4 global slicers, and Segment Drill-Through page.
