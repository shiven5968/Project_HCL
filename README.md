# Customer Segmentation Using RFM (Python | Oracle SQL | Power BI)

**Author:** Shivendra Pratap Singh  
**Repository:** https://github.com/shiven5968/Project_HCL  

An industry-grade **RFM (Recency, Frequency, Monetary)** customer intelligence and Star Schema data warehousing project built on **541,909** real transactions from the UCI Online Retail dataset (`2010-12-01` to `2011-12-09`, Reference Date `2011-12-10`).

![Star Schema ER Diagram](docs/images/er_star_schema.png)

---

## 1. Project Overview & Business Problem
Online retail businesses process hundreds of thousands of transactions without differentiating between high-value VIPs, rising repeat buyers, and silently churning accounts. Without behavioural segmentation:
- **Champions** are under-nurtured or given unnecessary margin-eroding discounts.
- **At Risk** high-frequency buyers slip away without timely win-back intervention.
- **One-Time Buyers** receive generic blasts instead of targeted second-order onboarding.

**Solution:** An end-to-end, deterministic pipeline across **Python**, **Oracle SQL**, **Power BI**, and **Live-Formula Excel Verification** that cleans anomalies, isolates refunds, computes `NTILE(5)` scores with deterministic `CustomerID` tie-breaking, maps 100% of active customers to 6 mutually exclusive segments, and reconciles every customer across Python, SQL, and manual calculation.

---

## 2. Star Schema Architecture & Data Dictionary

| Table | Type | Grain / Key | Key Columns |
|---|---|---|---|
| `FACT_TRANSACTIONS` | Fact | 1 valid line item (`transaction_id` PK) | `invoice_no`, `customer_id` (FK), `stock_code` (FK), `date_key` (FK), `quantity > 0`, `unit_price > 0`, `line_total` |
| `FACT_REFUNDS` | Audit Fact | 1 refund/cancellation line (`refund_id` PK) | `invoice_no` (`C%` or `qty < 0`), `customer_id`, `stock_code`, `refund_total` |
| `DIM_CUSTOMER` | Dimension | 1 active customer (`customer_id` PK) | `primary_country`, `recency_days`, `frequency_orders`, `monetary_total`, `refund_orders`, `refund_amount`, `net_monetary`, `r_score`, `f_score`, `m_score`, `segment_id` (FK) |
| `DIM_PRODUCT` | Dimension | 1 SKU (`stock_code` PK) | `product_description` |
| `DIM_DATE` | Dimension | 1 calendar day (`date_key` PK) | `full_date`, `year_num`, `quarter_num`, `month_num`, `year_month`, `day_of_week`, `is_weekend` |
| `DIM_RFM_SEGMENT` | Lookup | 1 canonical segment (`segment_id` PK) | `segment_name`, `priority_order`, `rule_description`, `recommended_action` (preserves empty segments via `LEFT JOIN`) |

---

## 3. Data Quality Audit Cascade (`541,909` -> `392,692` Valid Lines)

| Stage | Cleaning Rule | Rows Affected | % of Raw | Action |
|---|---|---:|---:|---|
| `01_Raw_Loaded` | Total raw input records | 541,909 | 100.00% | Retained for inspection |
| `02_Exact_Duplicates` | Identical across all 8 raw columns | 5,268 | 0.97% | Removed duplicate rows |
| `03_Missing_CustomerID` | `CustomerID IS NULL` (guest checkouts) | 135,037 | 24.92% | Excluded from customer RFM |
| `04_Invalid_Core_Fields` | Null `InvoiceDate` / `Quantity` / `UnitPrice` / `InvoiceNo` | 0 | 0.00% | Excluded malformed rows |
| `05_NonPositive_UnitPrice` | `UnitPrice <= 0` (free samples / adjustments) | 40 | 0.01% | Excluded from valuation |
| `06_Refunds_Cancellations` | `InvoiceNo LIKE 'C%' OR Quantity < 0` | 8,872 | 1.64% | Isolated to `FACT_REFUNDS` (`£598,278.23`) |
| `07_Zero_Quantity` | Non-refund rows with `Quantity <= 0` | 0 | 0.00% | Excluded |
| **`08_Clean_Valid_Sales`** | **`Quantity > 0`, `UnitPrice > 0`, `CustomerID NOT NULL`** | **392,692** | **72.46%** | **Loaded into `FACT_TRANSACTIONS`** |

---

## 4. Segment Performance Summary & Marketing Playbooks

| Segment | Rule | Customers | Cust % | Gross Revenue (£) | Rev % | Net Revenue (£) | Avg Recency | Avg Freq | Marketing Playbook |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **Champions** | `R>=4, F>=4, M>=4` | 942 | 21.72% | £5,729,483.37 | 64.47% | £5,557,481.44 | 13.00 d | 11.20 | VIP tiers, early access, referral incentives |
| **Loyal Customers** | `R>=3, F>=3` (excl. Champions) | 1,001 | 23.08% | £1,513,070.63 | 17.03% | £1,270,182.63 | 33.95 d | 3.76 | Bundle upsells & loyalty point milestones |
| **Potential Loyalists** | `R>=3, F<=2` | 659 | 15.19% | £300,274.82 | 3.38% | £291,114.33 | 36.71 d | 1.20 | Second-order onboarding & coupon nudges |
| **At Risk** | `R<=2, F>=3` | 659 | 15.19% | £819,564.97 | 9.22% | £737,519.56 | 151.42 d | 3.41 | Urgent win-back offers & feedback outreach |
| **Hibernating** | `R=2, F<=2` | 409 | 9.43% | £207,899.80 | 2.34% | £201,889.20 | 116.85 d | 1.16 | Seasonal clearance & bestseller highlights |
| **Lost** | `R=1, F<=2` | 668 | 15.40% | £316,915.30 | 3.57% | £230,743.50 | 277.99 d | 1.06 | Low-cost automated reactivation / suppress |
| **Total** | **100% Partition** | **4,338** | **100.00%** | **£8,887,208.89** | **100.00%** | **£8,288,930.66** | **93.1 d** | **4.27** | — |

---

## 5. Verification & Reconciliation Proof
- **Python vs. SQL `NTILE(5)` Parity:** **`4,338 / 4,338` exact customer-level matches** across `Recency`, `Frequency`, `Monetary`, `R_Score`, `F_Score`, `M_Score`, and `Segment` (`src/verify_sql_parity.py`).
- **20-Customer Manual Verification:** **`20 / 20 PASS`** in [01_RFM_20_Customer_Manual_Verification.xlsx](submission_output_files/01_RFM_20_Customer_Manual_Verification.xlsx) using live Excel `COUNTIF`, `SUMIF`, and date formulas reconciled against Python and SQL.
- **Automated `pytest` Suite (`4 / 4` Passed):** Covers one-time buyers (`1,493`), refunds/cancellations (`8,872` lines across `1,556` customers), `NTILE(5)` score ties (`4,317` tied frequency buyers), and empty-segment preservation (`tests/test_rfm_pipeline.py`).

| Segment Distribution & Revenue | R vs. F Score Heatmaps |
|---|---|
| ![Segment Distribution](docs/images/rfm_segment_distribution.png) | ![RF Matrix](docs/images/rfm_recency_frequency_matrix.png) |

---

## 6. Setup & Execution Commands

### Python Pipeline & Tests
```bash
# 1. Install dependencies (via uv or pip)
uv sync
# OR: pip install pandas numpy openpyxl matplotlib seaborn python-docx reportlab nbformat pytest duckdb

# 2. Run the complete pipeline (cleaning, RFM scoring, SQL parity, charts, Excel/DOCX/PDF, Power BI CSVs)
python -m src.run_pipeline

# 3. Run edge-case & parity unit tests
pytest -v
```

### Oracle SQL Execution Order
Run scripts in `sql/` sequentially in Oracle SQL Developer, SQL*Plus, or Oracle Live SQL:
1. `sql/01_ddl_star_schema.sql` — Creates Staging, Star Schema tables, `FACT_REFUNDS`, constraints, & indexes.
2. `sql/02_load_data.sql` (and `sql/sqlldr_fact_transactions.ctl`) — Seeds `DIM_RFM_SEGMENT` and loads deduplicated Star Schema tables.
3. `sql/04_views_and_plsql.sql` — Compiles `SP_REFRESH_RFM_SEGMENTS` and creates 4 analytical views (`VW_RFM_CUSTOMER_SEGMENTS`, `VW_SEGMENT_KPI_SUMMARY`, `VW_COUNTRY_SEGMENT_REVENUE`, `VW_MONTHLY_SALES_TREND`).
4. `sql/03_rfm_analytics_queries.sql` — Runs `NTILE(5)` scoring, segment KPIs, MoM growth, top countries, and edge-case QA queries.

### Power BI Desktop (`.pbix`) & Interactive Dashboard
- **Power BI Build Guide:** Follow [powerbi/PowerBI_Build_Guide_and_DAX.md](powerbi/PowerBI_Build_Guide_and_DAX.md) using the clean CSVs in `powerbi/data/` (or `data/processed/`) to save `powerbi/Customer_Segmentation_RFM.pbix`.
- **Interactive Web Preview:** Open [dashboard/index.html](dashboard/index.html) directly in any browser to explore KPIs, slicers, R×F matrix, and customer drill-down.
- **Demo Walkthrough Script:** See [DEMO_VIDEO_SCRIPT.md](DEMO_VIDEO_SCRIPT.md).
