# 2-Minute Demo Video Script — Customer Segmentation Using RFM

**Target Length:** ~2 minutes  
**Screen Flow:** Problem & Architecture -> Python Pipeline & Tests -> Oracle SQL -> 20-Customer Excel Audit -> Power BI / Visual Insights

---

### [0:00 – 0:20] Introduction & Problem Statement
- **Show:** `README.md` + `docs/images/er_star_schema.png`
- **Narration:**  
  "Hi, I'm presenting my end-to-end **Customer Segmentation Using RFM** project built with **Python, Oracle SQL, and Power BI**. The business processes 541,909 raw online retail transactions without differentiating between loyal VIPs and churning buyers. To solve this, I built a Star Schema warehouse and deterministic RFM scoring pipeline across 4,338 active customers."

### [0:20 – 0:50] Data Cleaning, Edge Cases & Python Automation
- **Show:** `src/cleaning.py`, `src/rfm_engine.py`, and run `pytest -v` in terminal.
- **Narration:**  
  "In Python, `cleaning.py` audits every raw row: it removes 5,268 exact duplicates, isolates 135,037 guest rows without a CustomerID, filters 40 zero-price rows, and separates 8,872 refund/cancellation lines (`C` invoices and negative quantities) so they don't corrupt purchase frequency while still tracking Net Monetary value.  
  In `rfm_engine.py`, I implemented deterministic `NTILE(5)` scoring with `CustomerID` tie-breaking, and my `pytest` suite passes all 4 key edge cases: one-time buyers, refunds, score ties, and empty-segment preservation."

### [0:50 – 1:15] Oracle SQL Star Schema & PL/SQL
- **Show:** `sql/01_ddl_star_schema.sql`, `sql/03_rfm_analytics_queries.sql`, `sql/04_views_and_plsql.sql`
- **Narration:**  
  "In Oracle SQL, the data is modeled as a Star Schema—`FACT_TRANSACTIONS` linked to `DIM_CUSTOMER`, `DIM_PRODUCT`, `DIM_DATE`, and `DIM_RFM_SEGMENT`, plus `FACT_REFUNDS`. I implemented `NTILE(5)` window-function scoring, reporting views, and a reusable PL/SQL procedure `SP_REFRESH_RFM_SEGMENTS`. Using DuckDB, I verified 100% row-by-row parity across all 4,338 customers between Python and SQL."

### [1:15 – 1:40] 20-Customer Manual Verification (Excel)
- **Show:** `submission_output_files/01_RFM_20_Customer_Manual_Verification.xlsx`
- **Narration:**  
  "To prove accuracy, I created a live-formula Excel audit for 20 diverse sample customers. Using `COUNTIF` on distinct invoices and `SUMIF` on transaction lines, Excel independently computes Recency, Frequency, Monetary, and Refunds—and matches both Python and SQL with 20 out of 20 `PASS` results."

### [1:40 – 2:00] Dashboard Insights & Business Recommendations
- **Show:** `docs/images/rfm_segment_distribution.png` & `docs/images/rfm_recency_frequency_matrix.png` (or Power BI `.pbix` if opened)
- **Narration:**  
  "Key finding: our **Champions** represent just 21.7% of customers (942) yet generate **64.5% of total revenue (£5.73M)**, while 659 **At Risk** customers represent **£819.6K** in slipping revenue that should be targeted with immediate win-back campaigns. Thank you!"
