# Data Quality & Edge-Case Verification Report

## 1. Raw Dataset Profile
- **Source:** UCI Machine Learning Repository — Online Retail Transactions (`Online Retail.xlsx`)
- **Date Range:** `2010-12-01` to `2011-12-09`
- **Analysis Reference Date ($D_{\text{ref}}$):** `2011-12-10` ($\max(\text{InvoiceDay}) + 1\text{ day}$)
- **Raw Records Loaded:** `541,909`

---

## 2. Cleaning Funnel & Audit Summary

| Stage | Rule / Condition | Rows Affected | % of Raw | Action Taken |
|---|---|---:|---:|---|
| `01_Raw_Loaded` | Total raw input records | 541,909 | 100.00% | Retained for inspection |
| `02_Exact_Duplicates` | Identical across all 8 raw columns | 5,268 | 0.97% | Removed duplicate rows (kept first) |
| `03_Missing_CustomerID` | `CustomerID IS NULL` (guest/unidentified) | 135,037 | 24.92% | Excluded from customer-level RFM |
| `04_Invalid_Core_Fields` | Null `InvoiceDate` / `Quantity` / `UnitPrice` / `InvoiceNo` | 0 | 0.00% | Excluded malformed rows |
| `05_NonPositive_UnitPrice` | `UnitPrice <= 0` (free samples / write-offs) | 40 | 0.01% | Excluded from monetary valuation |
| `06_Refunds_Cancellations` | `InvoiceNo LIKE 'C%'` OR `Quantity < 0` | 8,872 | 1.64% | Isolated to `FACT_REFUNDS` for net-value tracking |
| `07_Zero_Quantity` | Non-refund rows with `Quantity <= 0` | 0 | 0.00% | Excluded |
| **`08_Clean_Valid_Sales`** | **`Quantity > 0`, `UnitPrice > 0`, `CustomerID NOT NULL`** | **392,692** | **72.46%** | **Loaded into `FACT_TRANSACTIONS`** |

---

## 3. Key Test Cases & Edge-Case Verification

| Test Case | Observed Count / Scope | How Handled & Verified |
|---|---|---|
| **1. Customers with One Order** | **1,493 customers (34.42% of base)** | Flagged via `IsOneTimeBuyer = True` (`Frequency = 1`); scored deterministically and routed to Potential Loyalists, Hibernating, or Lost based on Recency. |
| **2. Refunds & Cancellations** | **8,872 lines across 1,556 customers** (£598,278.23 refunded) | Separated into `FACT_REFUNDS` so cancelled invoices never inflate positive `Frequency` or `Monetary`, while `NetMonetary = Monetary - RefundAmount` tracks net customer value. |
| **3. Ties in RFM Scores** | **4,317 customers share tied `Frequency` values** | Both Python and Oracle SQL apply `NTILE(5) OVER (ORDER BY metric ASC|DESC, customer_id ASC)` with deterministic secondary key `CustomerID ASC`. |
| **4. Empty Segments** | **All 6 canonical segments defined** | `DIM_RFM_SEGMENT LEFT JOIN DIM_CUSTOMER` + `summarize_segments()` preserve zero-count segments (`0` customers, `0.00` revenue). Verified via `pytest` on a 5-customer subset. |
| **5. Python vs. SQL Parity** | **4,338 / 4,338 customers (100.00%)** | Automated DuckDB SQL check confirms exact row-for-row match on `Recency`, `Frequency`, `Monetary`, `R_Score`, `F_Score`, `M_Score`, and `Segment`. |
| **6. 20-Customer Manual Audit** | **20 / 20 customers (100.00% PASS)** | Live Excel formulas (`COUNTIF`, `SUMIF`, date subtraction) in `01_RFM_20_Customer_Manual_Verification.xlsx` reconcile identically against Python and SQL. |
