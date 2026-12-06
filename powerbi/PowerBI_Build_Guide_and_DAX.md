# Power BI Desktop (`.pbix`) Build Guide & DAX Specification

**Author:** Shivendra Pratap Singh  
**Target Deliverable:** `powerbi/Customer_Segmentation_RFM.pbix`  
**Source Data Folder:** `powerbi/data/` (or `data/processed/` after running `python -m src.run_pipeline`)

---

## Step 1: Import Star Schema CSV Tables into Power BI Desktop

Open **Power BI Desktop** -> **Home -> Get Data -> Text/CSV** and import these **7 tables** from `powerbi/data/`:
1. `fact_transactions.csv` (`392,692` rows — Fact sales lines)
2. `fact_refunds.csv` (`8,872` rows — Isolated cancellation/refund lines)
3. `dim_customer.csv` (`4,338` rows — Customer profile & RFM scores)
4. `dim_product.csv` (`3,665` rows — Product catalog)
5. `dim_date.csv` (`305` rows — Calendar hierarchy)
6. `dim_rfm_segment.csv` (`6` rows — Canonical segment lookup; preserves empty segments)
7. `rfm_segment_summary.csv` (`6` rows — Pre-aggregated segment metrics)

Verify data types in **Power Query Editor**:
- `customer_id`, `invoice_no`, `stock_code`: **Text**
- `date_key`, `recency_days`, `frequency_orders`, `r_score`, `f_score`, `m_score`, `quantity`: **Whole Number**
- `line_total`, `unit_price`, `monetary_total`, `refund_amount`, `net_monetary`, `avg_order_value`: **Decimal Number** (Currency `£`)
- `invoice_day`, `full_date`, `first_purchase_date`, `last_purchase_date`: **Date**
- `is_one_time_buyer`: **True/False**

---

## Step 2: Configure Star Schema Relationships (Model View)

Create **4 Many-to-One (`* : 1`) Single-Direction** relationships (turn off "Auto-detect" if needed and verify each link):

| From Table (Many `*`) | From Column | To Table (One `1`) | To Column | Cardinality | Cross-Filter Direction |
|---|---|---|---|---|---|
| `fact_transactions` | `customer_id` | `dim_customer` | `customer_id` | `Many to one (*:1)` | `Single` |
| `fact_transactions` | `stock_code` | `dim_product` | `stock_code` | `Many to one (*:1)` | `Single` |
| `fact_transactions` | `date_key` | `dim_date` | `date_key` | `Many to one (*:1)` | `Single` |
| `dim_customer` | `segment_id` | `dim_rfm_segment` | `segment_id` | `Many to one (*:1)` | `Single` |

*(Optional: link `fact_refunds[customer_id] -> dim_customer[customer_id]` as `*:1` Single if you want refund slice-filtering.)*

---

## Step 3: Create a `_Measures` Table & Paste All 10 DAX Measures

Click **Home -> Enter Data** -> create an empty table named `_Measures`, then create these 10 measures:

```dax
Total Customers = DISTINCTCOUNT(dim_customer[customer_id])

Total Gross Revenue = SUM(fact_transactions[line_total])

Total Net Revenue = SUM(dim_customer[net_monetary])

Total Refund Amount = SUM(dim_customer[refund_amount])

Total Orders = DISTINCTCOUNT(fact_transactions[invoice_no])

Average Order Value = DIVIDE([Total Gross Revenue], [Total Orders], 0)

Avg Recency (Days) = AVERAGE(dim_customer[recency_days])

Avg Frequency = AVERAGE(dim_customer[frequency_orders])

One-Time Buyer % =
DIVIDE(
    CALCULATE([Total Customers], dim_customer[is_one_time_buyer] = TRUE()),
    [Total Customers],
    0
)

Segment Revenue Share % =
DIVIDE(
    [Total Gross Revenue],
    CALCULATE([Total Gross Revenue], ALL(dim_rfm_segment[segment_name])),
    0
)
```

---

## Step 4: Add the 4 Global Slicers (Top Filter Strip)

Sync all 4 slicers across Page 1 and Page 2 (**View -> Sync slicers**):
1. **RFM Segment** (`dim_rfm_segment[segment_name]`) — Tile / Dropdown slicer
2. **Country** (`dim_customer[primary_country]`) — Searchable Dropdown slicer
3. **Year-Month** (`dim_date[year_month]`) — Dropdown / Between slicer
4. **Buyer Type** (`dim_customer[is_one_time_buyer]`) — Horizontal Tile (`False` = Repeat, `True` = One-Time)

---

## Step 5: Build Page 1 (`Executive Overview`) — 5 Visuals + KPI Banner

1. **Top KPI Card Strip (5 Cards):** `Total Customers` (`4,338`), `Total Gross Revenue` (`£8.89M`), `Average Order Value` / `Customer LTV`, `Avg Recency (Days)` (`93.1 d`), `One-Time Buyer %` (`34.4%`).
2. **Visual 1 — Pareto Donut / Ring Chart:**
   - Legend: `dim_rfm_segment[segment_name]` (sorted by `priority_order`)
   - Values: `[Total Gross Revenue]`
   - Detail labels: Category + Percent of total (`Champions` = `64.47%`, `Loyal Customers` = `17.03%`).
3. **Visual 2 — 5x5 R x F Matrix Heatmap:**
   - Rows: `dim_customer[r_score]` (Sort Descending: `5` down to `1`)
   - Columns: `dim_customer[f_score]` (Sort Ascending: `1` to `5`)
   - Values: `[Total Customers]` (apply Conditional Formatting -> Background color gradient).
4. **Visual 3 — Monthly Revenue & Active Customers (Line & Clustered Column Chart):**
   - X-axis: `dim_date[year_month]`
   - Column Y-axis: `[Total Gross Revenue]`
   - Line Y-axis: `DISTINCTCOUNT(fact_transactions[customer_id])`
5. **Visual 4 — Top 10 Countries (Clustered Bar Chart):**
   - Y-axis: `dim_customer[primary_country]` (Top N = `10` by `[Total Gross Revenue]`)
   - X-axis: `[Total Gross Revenue]`
6. **Visual 5 — Segment Size & Revenue Comparison Table / Bar Chart:**
   - Axis: `dim_rfm_segment[segment_name]` (right-click -> **Show items with no data** enabled so empty segments remain visible!).

---

## Step 6: Configure Page 2 (`Customer Drill-Through`)

1. Rename Page 2 to **`Customer Drill-Down`**.
2. Drag `dim_rfm_segment[segment_name]` into the **Drill-through** fields well on Page 2.
3. Add a **Table** visual showing: `customer_id`, `primary_country`, `segment_name`, `recency_days`, `frequency_orders`, `monetary_total`, `refund_amount`, `net_monetary`, `rfm_code`.
4. Add a **Scatter Chart**: X-axis = `recency_days`, Y-axis = `monetary_total`, Size = `frequency_orders`, Legend = `segment_name`.
5. Add a **Card** displaying `FIRSTNONBLANK(dim_rfm_segment[recommended_action], 1)` for the selected segment's playbook.

---

## Step 7: Save the Report

Click **File -> Save As** -> save inside this folder as:  
`powerbi/Customer_Segmentation_RFM.pbix`
