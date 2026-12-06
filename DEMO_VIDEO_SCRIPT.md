# 3-Minute Demo Video Walkthrough Script — Customer Segmentation Using RFM

**Author:** Shivendra Pratap Singh  
**Project:** Project No. 2 — Customer Segmentation Using RFM (`https://github.com/shiven5968/Project_HCL`)  
**Total Duration:** ~3 minutes (`0:00 – 3:00`)

---

### [0:00 – 0:45] Part 1: Business Problem, Dataset & Star Schema Architecture
- **On Screen:** Open `README.md` and `docs/images/er_star_schema.png` (plus `sql/01_ddl_star_schema.sql`).
- **Speaking Points:**
  - "Hello, I'm Shivendra Pratap Singh, presenting Project 2: **Customer Segmentation using RFM** built with Python, Oracle SQL, and Power BI."
  - "Starting from **541,909** raw transactions in the UCI Online Retail dataset, the goal is to replace generic marketing with behaviour-driven RFM segmentation."
  - "As shown in our Star Schema diagram, `FACT_TRANSACTIONS` connects via foreign keys to `DIM_CUSTOMER`, `DIM_PRODUCT`, `DIM_DATE`, and `DIM_RFM_SEGMENT`, while **8,872** cancellation/refund lines are isolated into `FACT_REFUNDS` so they never corrupt valid order frequency while preserving `NetMonetary`."

---

### [0:45 – 1:30] Part 2: Running `pytest` & Python–SQL Parity Check
- **On Screen:** Terminal window inside `rfm-customer-segmentation/`, run:
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  .\.venv\Scripts\python.exe -m src.run_pipeline
  ```
- **Speaking Points:**
  - "In `src/cleaning.py`, we audit and remove **5,268** exact duplicates, **135,037** guest rows missing `CustomerID`, and **40** non-positive price rows, leaving **392,692** clean lines across **4,338** customers."
  - "In `src/rfm_engine.py`, `compute_sql_ntile()` matches Oracle's `NTILE(5) OVER (ORDER BY metric, customer_id ASC)` tie-breaking rule."
  - "Running `pytest -v` confirms **4/4 tests pass**, verifying single-order buyers (`1,493`), refund isolation, deterministic score ties (`4,317` customers), and empty-segment preservation."
  - "Running `verify_sql_parity.py` via DuckDB confirms **4,338 out of 4,338** exact row-by-row matches between Python and SQL."

---

### [1:30 – 2:15] Part 3: Manual 20-Customer Excel Verification Audit
- **On Screen:** Open `submission_output_files/01_RFM_20_Customer_Manual_Verification.xlsx` and click into `20_Customer_Audit`, `Sample_20_Invoices`, `Sample_20_Transactions`, and `Sample_20_Refunds`.
- **Speaking Points:**
  - "To independently audit our pipeline, we selected 20 diverse customers across all 6 segments, including one-time buyers and customers with refunds like Customer `12590`."
  - "Click any Manual cell in `20_Customer_Audit`—Recency uses `=$B$2-C5`, Frequency uses `COUNTIF` over distinct invoices, and Monetary uses `SUMIF` over raw line items."
  - "All 20 customers show **`PASS`** across Manual Excel, Python, and SQL."

---

### [2:15 – 3:00] Part 4: Interactive Dashboard Slicing, Customer Drill-Through & Business Insights
- **On Screen:** Open `dashboard/index.html` (or `powerbi/Customer_Segmentation_RFM.pbix`), click **Champions**, toggle the **R×F Heatmap**, and open **Customer Explorer** -> click Customer `#14646` (or `#12590`) to show the slide-over inspector drawer.
- **Speaking Points:**
  - "In the interactive dashboard, all 5 KPI cards update dynamically with the 4 slicers: `4,338` customers, `£8,887,208.89` gross revenue, and `£8,288,930.66` net revenue."
  - "Our key Pareto insight: **Champions** are just **21.72%** of customers (`942`) yet generate **64.47%** of revenue (`£5.73M`). Together with **Loyal Customers**, `44.8%` of buyers drive `81.5%` of total revenue."
  - "Meanwhile, **659 At Risk** customers hold **`£819,564.97` (9.22%)** in slipping revenue—making them our top win-back priority."
  - "Clicking any customer row opens the full RFM profile and recommended action playbook. Thank you!"
