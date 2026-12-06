-- =============================================================================
-- Project 2: Customer Segmentation Using RFM (Oracle SQL)
-- Author: Shivendra Pratap Singh
-- Script: 03_rfm_analytics_queries.sql
-- Purpose: Analytical NTILE(5) scoring, segment KPIs, trends, and edge-case QA
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Query 1: Compute Customer RFM Metrics & NTILE(5) Scores with Deterministic Ties
-- -----------------------------------------------------------------------------
WITH ref_anchor AS (
    SELECT MAX(invoice_day) + 1 AS ref_date
    FROM FACT_TRANSACTIONS
),
customer_sales AS (
    SELECT
        f.customer_id,
        MIN(f.invoice_day) AS first_purchase_date,
        MAX(f.invoice_day) AS last_purchase_date,
        (SELECT ref_date FROM ref_anchor) - MAX(f.invoice_day) AS recency_days,
        COUNT(DISTINCT f.invoice_no) AS frequency_orders,
        ROUND(SUM(f.line_total), 2) AS monetary_total,
        ROUND(SUM(f.line_total) / COUNT(DISTINCT f.invoice_no), 2) AS avg_order_value
    FROM FACT_TRANSACTIONS f
    GROUP BY f.customer_id
),
customer_refunds AS (
    SELECT
        customer_id,
        COUNT(DISTINCT invoice_no) AS refund_orders,
        ROUND(ABS(SUM(refund_total)), 2) AS refund_amount
    FROM FACT_REFUNDS
    GROUP BY customer_id
),
rfm_scored AS (
    SELECT
        cs.customer_id,
        cs.first_purchase_date,
        cs.last_purchase_date,
        cs.recency_days,
        cs.frequency_orders,
        cs.monetary_total,
        NVL(cr.refund_orders, 0) AS refund_orders,
        NVL(cr.refund_amount, 0) AS refund_amount,
        ROUND(cs.monetary_total - NVL(cr.refund_amount, 0), 2) AS net_monetary,
        cs.avg_order_value,
        NTILE(5) OVER (ORDER BY cs.recency_days DESC, cs.customer_id ASC) AS r_score,
        NTILE(5) OVER (ORDER BY cs.frequency_orders ASC, cs.customer_id ASC) AS f_score,
        NTILE(5) OVER (ORDER BY cs.monetary_total ASC, cs.customer_id ASC) AS m_score
    FROM customer_sales cs
    LEFT JOIN customer_refunds cr
        ON cs.customer_id = cr.customer_id
)
SELECT
    customer_id,
    recency_days,
    frequency_orders,
    monetary_total,
    refund_orders,
    refund_amount,
    net_monetary,
    r_score,
    f_score,
    m_score,
    (r_score * 100 + f_score * 10 + m_score) AS rfm_composite,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
        WHEN r_score >= 3 AND f_score >= 3 THEN 'Loyal Customers'
        WHEN r_score >= 3 AND f_score <= 2 THEN 'Potential Loyalists'
        WHEN r_score <= 2 AND f_score >= 3 THEN 'At Risk'
        WHEN r_score = 2 AND f_score <= 2 THEN 'Hibernating'
        ELSE 'Lost'
    END AS segment_name
FROM rfm_scored
ORDER BY rfm_composite DESC, monetary_total DESC, customer_id ASC
FETCH FIRST 25 ROWS ONLY;

-- -----------------------------------------------------------------------------
-- Query 2: Segment Summary KPIs (Preserves Empty Segments via LEFT JOIN)
-- -----------------------------------------------------------------------------
SELECT
    s.segment_id,
    s.segment_name,
    COUNT(c.customer_id) AS customer_count,
    ROUND(COUNT(c.customer_id) * 100.0 / NULLIF(SUM(COUNT(c.customer_id)) OVER (), 0), 2) AS customer_share_pct,
    NVL(ROUND(SUM(c.monetary_total), 2), 0) AS total_revenue,
    NVL(ROUND(SUM(c.monetary_total) * 100.0 / NULLIF(SUM(SUM(c.monetary_total)) OVER (), 0), 2), 0) AS revenue_share_pct,
    NVL(ROUND(SUM(c.net_monetary), 2), 0) AS total_net_revenue,
    NVL(ROUND(AVG(c.recency_days), 2), 0) AS avg_recency_days,
    NVL(ROUND(AVG(c.frequency_orders), 2), 0) AS avg_frequency_orders,
    NVL(ROUND(AVG(c.monetary_total), 2), 0) AS avg_monetary_value
FROM DIM_RFM_SEGMENT s
LEFT JOIN DIM_CUSTOMER c
    ON s.segment_id = c.segment_id
GROUP BY s.segment_id, s.segment_name, s.priority_order
ORDER BY s.priority_order;

-- -----------------------------------------------------------------------------
-- Query 3: Monthly Revenue, Active Customers & MoM Growth (Window Functions)
-- -----------------------------------------------------------------------------
WITH monthly_metrics AS (
    SELECT
        d.year_month,
        COUNT(DISTINCT f.customer_id) AS active_customers,
        COUNT(DISTINCT f.invoice_no) AS total_orders,
        SUM(f.quantity) AS total_units,
        ROUND(SUM(f.line_total), 2) AS monthly_revenue
    FROM FACT_TRANSACTIONS f
    JOIN DIM_DATE d
        ON f.date_key = d.date_key
    GROUP BY d.year_month
)
SELECT
    year_month,
    active_customers,
    total_orders,
    total_units,
    monthly_revenue,
    ROUND(
        (monthly_revenue - LAG(monthly_revenue) OVER (ORDER BY year_month))
        * 100.0 / NULLIF(LAG(monthly_revenue) OVER (ORDER BY year_month), 0),
        2
    ) AS mom_revenue_growth_pct,
    SUM(monthly_revenue) OVER (ORDER BY year_month) AS cumulative_revenue
FROM monthly_metrics
ORDER BY year_month;

-- -----------------------------------------------------------------------------
-- Query 4: Top 10 Countries by Revenue & Champion Concentration
-- -----------------------------------------------------------------------------
SELECT
    c.primary_country,
    COUNT(c.customer_id) AS total_customers,
    SUM(CASE WHEN c.segment_name = 'Champions' THEN 1 ELSE 0 END) AS champion_customers,
    ROUND(SUM(c.monetary_total), 2) AS total_revenue,
    ROUND(RATIO_TO_REPORT(SUM(c.monetary_total)) OVER () * 100, 2) AS revenue_share_pct,
    ROUND(AVG(c.monetary_total), 2) AS avg_customer_ltv
FROM DIM_CUSTOMER c
GROUP BY c.primary_country
ORDER BY total_revenue DESC
FETCH FIRST 10 ROWS ONLY;

-- -----------------------------------------------------------------------------
-- Query 5: Edge-Case Audit — One-Time Buyers, Score Ties & Refund Impact
-- -----------------------------------------------------------------------------
-- 5A. One-time buyers vs Repeat buyers
SELECT
    CASE WHEN frequency_orders = 1 THEN 'One-Time Buyer (F=1)' ELSE 'Repeat Buyer (F>=2)' END AS buyer_type,
    COUNT(*) AS customer_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS customer_pct,
    ROUND(SUM(monetary_total), 2) AS total_revenue,
    ROUND(AVG(recency_days), 2) AS avg_recency_days
FROM DIM_CUSTOMER
GROUP BY CASE WHEN frequency_orders = 1 THEN 'One-Time Buyer (F=1)' ELSE 'Repeat Buyer (F>=2)' END;

-- 5B. F-score tie distribution check (verifying deterministic tie-breaking across NTILE buckets)
SELECT
    f_score,
    COUNT(*) AS customers_in_bucket,
    MIN(frequency_orders) AS min_orders,
    MAX(frequency_orders) AS max_orders
FROM DIM_CUSTOMER
GROUP BY f_score
ORDER BY f_score;
