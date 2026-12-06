# Problem Statement & KPI Definitions — Customer Segmentation Using RFM

**Author:** Shivendra Pratap Singh  

## 1. Business Problem Statement
An online retail business processes hundreds of thousands of transactions across multiple countries, products, and customer cohorts, yet treats its entire customer base with uniform marketing campaigns. Without behavioural segmentation:
- High-value loyal customers ("Champions") are not adequately retained or rewarded.
- Customers showing early churn signals ("At Risk") go unnoticed until they stop buying.
- Promotional budgets are wasted on low-engagement or one-time buyers ("Hibernating" / "Lost") instead of targeted reactivation.

**Objective:** Build an end-to-end, auditable **RFM (Recency, Frequency, Monetary) Customer Segmentation** pipeline using **Python**, **Oracle SQL**, and **Power BI** to clean raw transactional data (including refunds, cancelled orders, and missing IDs), score every customer on a 1–5 scale, assign mutually exclusive behavioural segments, and verify calculations across Python, SQL, and manual hand-checks.

---

## 2. Scope & Architecture
1. **Python (`pandas`, `numpy`)**: Raw data ingestion, data-quality auditing, handling of cancellations/refunds and edge cases, star-schema export, and RFM computation.
2. **Oracle SQL**: Normalized Star Schema (`DIM_CUSTOMER`, `DIM_PRODUCT`, `DIM_DATE`, `FACT_TRANSACTIONS`), staging tables, analytical `NTILE(5)` window-function scoring, views, and a PL/SQL refresh procedure.
3. **Power BI**: Interactive executive dashboard with KPI cards, segment distribution, R-vs-F matrix, country/date/segment slicers, and customer-level drill-down.
4. **Verification**: Exact 20-customer manual Excel reconciliation + automated `pytest` edge-case suite + SQL-to-Python parity check.

---

## 3. Core KPI & Metric Definitions

| KPI / Metric | Formula / Definition | Business Meaning |
|---|---|---|
| **Analysis Reference Date ($D_{\text{ref}}$)** | $\max(\text{InvoiceDate}) + 1\text{ day}$ | Snapshot anchor date for measuring recency cleanly ($\ge 1$ day). |
| **Recency ($R$)** | $\text{ROUND}(D_{\text{ref}} - \max(\text{InvoiceDate}_{\text{valid}}))$ (in days) | Days elapsed since the customer's most recent completed purchase. Lower is better. |
| **Frequency ($F$)** | $\text{COUNT}(\text{DISTINCT InvoiceNo}_{\text{valid}})$ | Number of distinct completed purchase invoices placed by the customer. Higher is better. |
| **Monetary ($M$)** | $\sum (\text{Quantity} \times \text{UnitPrice})$ across valid sales | Total gross purchase spend by the customer. Higher is better. |
| **Refund Amount & Net Monetary** | $\text{Refund Amount} = \sum |\text{Quantity} \times \text{UnitPrice}|$ for returns (`C` invoices / `Quantity < 0`); $\text{Net Monetary} = M - \text{Refund Amount}$ | Tracks return behaviour separately so refunds do not corrupt valid purchase counts while still surfacing net value. |
| **R Score ($1\text{–}5$)** | `NTILE(5) OVER (ORDER BY Recency DESC, CustomerID ASC)` | 5 = most recent buyers; 1 = least recent. |
| **F Score ($1\text{–}5$)** | `NTILE(5) OVER (ORDER BY Frequency ASC, CustomerID ASC)` | 5 = most frequent buyers; 1 = lowest frequency. |
| **M Score ($1\text{–}5$)** | `NTILE(5) OVER (ORDER BY Monetary ASC, CustomerID ASC)` | 5 = highest spenders; 1 = lowest spenders. |
| **RFM Composite Score** | `R_Score * 100 + F_Score * 10 + M_Score` (e.g. `555`) | Compact 3-digit score used for sorting and profiling. |
| **Segment Revenue Share (%)** | $\frac{\text{Segment Total Monetary}}{\text{All Customers Total Monetary}} \times 100$ | Identifies Pareto revenue concentration across segments. |
| **Segment Customer Share (%)** | $\frac{\text{Segment Customer Count}}{\text{Total Active Customers}} \times 100$ | Measures customer base distribution across lifecycle stages. |
| **Average Order Value (AOV)** | $\frac{\text{Total Monetary}}{\text{Total Distinct Invoices}}$ | Average spend per completed invoice. |
| **One-Time Buyer Rate (%)** | $\frac{\text{Customers with } F = 1}{\text{Total Active Customers}} \times 100$ | Measures conversion/repeat-purchase opportunity. |

---

## 4. Mutually Exclusive RFM Segment Rules (6 Segments)

Every active customer is deterministically mapped to **exactly one** segment in strict evaluation order (no unmapped customers; zero-count segments preserved in reporting dimensions):

1. **Champions** — `R_Score >= 4 AND F_Score >= 4 AND M_Score >= 4`  
   *Bought recently, buy often, and spend the most.*
2. **Loyal Customers** — `R_Score >= 3 AND F_Score >= 3` (excluding Champions)  
   *Consistent repeat buyers with strong engagement.*
3. **Potential Loyalists** — `R_Score >= 3 AND F_Score <= 2`  
   *Recent-to-moderate recency customers with 1–2 orders who can be nurtured into repeat buyers.*
4. **At Risk** — `R_Score <= 2 AND F_Score >= 3`  
   *Historically frequent/high-value customers who have not purchased recently.*
5. **Hibernating** — `R_Score = 2 AND F_Score <= 2`  
   *Low-frequency customers slipping toward churn.*
6. **Lost** — `R_Score = 1 AND F_Score <= 2`  
   *Oldest recency and lowest frequency; lowest reactivation probability.*

*(Mathematical partition proof: Every $(R, F) \in \{1..5\}^2$ is exhaustively and exclusively partitioned: $R \ge 3, F \ge 3 \rightarrow$ Champions / Loyal Customers; $R \ge 3, F \le 2 \rightarrow$ Potential Loyalists; $R \le 2, F \ge 3 \rightarrow$ At Risk; $R = 2, F \le 2 \rightarrow$ Hibernating; $R = 1, F \le 2 \rightarrow$ Lost.)*
