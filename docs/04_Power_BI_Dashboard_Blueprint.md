# Power BI Dashboard Blueprint — Customer Segmentation Using RFM

Use this blueprint to build (or refresh) the `.pbix` Power BI Desktop report in under 10 minutes using the exported Star Schema CSVs in `data/processed/` (or directly via Oracle Database views `VW_RFM_CUSTOMER_SEGMENTS`, `VW_SEGMENT_KPI_SUMMARY`, `VW_MONTHLY_SALES_TREND`).

---

## 1. Data Model (Star Schema Relationships)

Import the following 5 tables from `data/processed/`:
1. `fact_transactions.csv` (Fact — `392,692` rows)
2. `dim_customer.csv` (Dimension — `4,338` rows)
3. `dim_product.csv` (Dimension — `3,665` rows)
4. `dim_date.csv` (Dimension — `305` rows)
5. `rfm_segment_summary.csv` (Lookup/Summary — `6` canonical segments, preserves empty segments)

### Model Relationships (One-to-Many, Single Cross-Filter Direction)
| From Table (Many) | Column | To Table (One) | Column | Cardinality |
|---|---|---|---|---|
| `fact_transactions` | `customer_id` | `dim_customer` | `customer_id` | `* : 1` |
| `fact_transactions` | `stock_code` | `dim_product` | `stock_code` | `* : 1` |
| `fact_transactions` | `date_key` | `dim_date` | `date_key` | `* : 1` |
| `dim_customer` | `segment_name` | `rfm_segment_summary` | `Segment` | `* : 1` |

---

## 2. Core DAX Measures (Create a `_Measures` Table)

```dax
Total Customers = DISTINCTCOUNT(dim_customer[customer_id])

Total Gross Revenue = SUM(fact_transactions[line_total])

Total Net Revenue = SUM(dim_customer[net_monetary])

Total Refund Amount = SUM(dim_customer[refund_amount])

Total Orders = DISTINCTCOUNT(fact_transactions[invoice_no])

Average Order Value = DIVIDE([Total Gross Revenue], [Total Orders], 0)

Avg Recency (Days) = AVERAGE(dim_customer[recency_days])

Avg Frequency = AVERAGE(dim_customer[frequency_orders])

Segment Revenue Share % =
DIVIDE(
    [Total Gross Revenue],
    CALCULATE([Total Gross Revenue], ALL(dim_customer[segment_name])),
    0
)

Segment Customer Share % =
DIVIDE(
    [Total Customers],
    CALCULATE([Total Customers], ALL(dim_customer[segment_name])),
    0
)

One-Time Buyer % =
DIVIDE(
    CALCULATE([Total Customers], dim_customer[is_one_time_buyer] = TRUE()),
    [Total Customers],
    0
)
```

---

## 3. Report Pages, Slicers, & Drill-Down Setup

### Global Slicers (Top Filter Bar on Page 1 & Page 2)
1. **RFM Segment** (`dim_customer[segment_name]`) — Dropdown / Tile slicer
2. **Country** (`dim_customer[primary_country]`) — Searchable dropdown
3. **Year-Month** (`dim_date[year_month]`) — Range / Dropdown slicer
4. **Buyer Type** (`dim_customer[is_one_time_buyer]`) — Toggle (`One-Time` vs `Repeat`)

### Page 1: Executive RFM Overview
- **Top KPI Cards (5+)**:
  1. `Total Customers`
  2. `Total Gross Revenue (£)`
  3. `Average Order Value (£)`
  4. `Avg Recency (Days)`
  5. `One-Time Buyer %`
- **Visual 1 (Clustered Bar Chart)**: Customers & Revenue Share % by `Segment` (sorted by priority 1–6).
- **Visual 2 (Treemap)**: Revenue contribution by `Segment` (click any segment to cross-filter).
- **Visual 3 (Matrix Heatmap)**: `R_Score` (rows, 5 -> 1) vs `F_Score` (columns, 1 -> 5), Values = `Total Customers` and `Total Gross Revenue`, conditional background formatting.
- **Visual 4 (Combo Line & Column Chart)**: Monthly Revenue (`year_month`) vs Active Customers.

### Page 2: Segment Drill-Down & Customer Action Table
- **Drill-Through Configuration**: Add `dim_customer[segment_name]` as a Drill-Through field on Page 2 so right-clicking any segment bar on Page 1 drills straight into that segment's customers!
- **Visual 1 (Scatter Chart)**: X = `recency_days`, Y = `monetary_total`, Size = `frequency_orders`, Legend = `segment_name`.
- **Visual 2 (Customer Action Table)**: `customer_id`, `primary_country`, `segment_name`, `recency_days`, `frequency_orders`, `monetary_total`, `refund_amount`, `net_monetary`, `rfm_code` — sorted descending by `monetary_total`.
- **Visual 3 (Card / Table)**: Recommended Action from `rfm_segment_summary[recommended_action]`.
