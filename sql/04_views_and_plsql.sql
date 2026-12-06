-- =============================================================================
-- Project 2: Customer Segmentation Using RFM (Oracle SQL)
-- Author: Shivendra Pratap Singh
-- Script: 04_views_and_plsql.sql
-- Purpose: Power BI reporting views + PL/SQL procedure to refresh RFM scores
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. PL/SQL Procedure: Recompute RFM Metrics, NTILE(5) Scores & Segments
-- -----------------------------------------------------------------------------
CREATE OR REPLACE PROCEDURE SP_REFRESH_RFM_SEGMENTS (
    p_ref_date IN DATE DEFAULT NULL
) AS
    v_ref_date DATE;
BEGIN
    IF p_ref_date IS NULL THEN
        SELECT MAX(invoice_day) + 1 INTO v_ref_date FROM FACT_TRANSACTIONS;
    ELSE
        v_ref_date := TRUNC(p_ref_date);
    END IF;

    MERGE INTO DIM_CUSTOMER tgt
    USING (
        WITH customer_sales AS (
            SELECT
                f.customer_id,
                MIN(f.invoice_day) AS first_purchase_date,
                MAX(f.invoice_day) AS last_purchase_date,
                v_ref_date - MAX(f.invoice_day) AS recency_days,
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
        scored AS (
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
                CASE WHEN cs.frequency_orders = 1 THEN 1 ELSE 0 END AS is_one_time_buyer,
                NTILE(5) OVER (ORDER BY cs.recency_days DESC, cs.customer_id ASC) AS r_score,
                NTILE(5) OVER (ORDER BY cs.frequency_orders ASC, cs.customer_id ASC) AS f_score,
                NTILE(5) OVER (ORDER BY cs.monetary_total ASC, cs.customer_id ASC) AS m_score
            FROM customer_sales cs
            LEFT JOIN customer_refunds cr
                ON cs.customer_id = cr.customer_id
        ),
        segmented AS (
            SELECT
                s.*,
                (s.r_score * 100 + s.f_score * 10 + s.m_score) AS rfm_composite,
                TO_CHAR(s.r_score) || TO_CHAR(s.f_score) || TO_CHAR(s.m_score) AS rfm_code,
                CASE
                    WHEN s.r_score >= 4 AND s.f_score >= 4 AND s.m_score >= 4 THEN 'Champions'
                    WHEN s.r_score >= 3 AND s.f_score >= 3 THEN 'Loyal Customers'
                    WHEN s.r_score >= 3 AND s.f_score <= 2 THEN 'Potential Loyalists'
                    WHEN s.r_score <= 2 AND s.f_score >= 3 THEN 'At Risk'
                    WHEN s.r_score = 2 AND s.f_score <= 2 THEN 'Hibernating'
                    ELSE 'Lost'
                END AS segment_name
            FROM scored s
        )
        SELECT
            seg.*,
            ds.segment_id
        FROM segmented seg
        JOIN DIM_RFM_SEGMENT ds
            ON seg.segment_name = ds.segment_name
    ) src
    ON (tgt.customer_id = src.customer_id)
    WHEN MATCHED THEN
        UPDATE SET
            tgt.first_purchase_date = src.first_purchase_date,
            tgt.last_purchase_date  = src.last_purchase_date,
            tgt.recency_days        = src.recency_days,
            tgt.frequency_orders    = src.frequency_orders,
            tgt.monetary_total      = src.monetary_total,
            tgt.refund_orders       = src.refund_orders,
            tgt.refund_amount       = src.refund_amount,
            tgt.net_monetary        = src.net_monetary,
            tgt.avg_order_value     = src.avg_order_value,
            tgt.is_one_time_buyer   = src.is_one_time_buyer,
            tgt.r_score             = src.r_score,
            tgt.f_score             = src.f_score,
            tgt.m_score             = src.m_score,
            tgt.rfm_composite       = src.rfm_composite,
            tgt.rfm_code            = src.rfm_code,
            tgt.segment_id          = src.segment_id,
            tgt.segment_name        = src.segment_name,
            tgt.updated_at          = SYSTIMESTAMP;

    COMMIT;
END SP_REFRESH_RFM_SEGMENTS;
/

-- Execute procedure using max(invoice_day) + 1
EXEC SP_REFRESH_RFM_SEGMENTS(NULL);

-- -----------------------------------------------------------------------------
-- 2. Analytical & Power BI Reporting Views
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW VW_RFM_CUSTOMER_SEGMENTS AS
SELECT
    c.customer_id,
    c.primary_country,
    c.first_purchase_date,
    c.last_purchase_date,
    c.recency_days,
    c.frequency_orders,
    c.monetary_total,
    c.refund_orders,
    c.refund_amount,
    c.net_monetary,
    c.avg_order_value,
    c.is_one_time_buyer,
    c.r_score,
    c.f_score,
    c.m_score,
    c.rfm_composite,
    c.rfm_code,
    s.segment_id,
    s.segment_name,
    s.recommended_action
FROM DIM_CUSTOMER c
JOIN DIM_RFM_SEGMENT s
    ON c.segment_id = s.segment_id;

CREATE OR REPLACE VIEW VW_SEGMENT_KPI_SUMMARY AS
SELECT
    s.segment_id,
    s.segment_name,
    s.rule_description,
    s.recommended_action,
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
GROUP BY s.segment_id, s.segment_name, s.priority_order, s.rule_description, s.recommended_action
ORDER BY s.priority_order;

CREATE OR REPLACE VIEW VW_COUNTRY_SEGMENT_REVENUE AS
SELECT
    c.primary_country AS country,
    s.segment_name,
    COUNT(c.customer_id) AS customer_count,
    ROUND(SUM(c.monetary_total), 2) AS total_revenue,
    ROUND(SUM(c.net_monetary), 2) AS net_revenue,
    ROUND(AVG(c.avg_order_value), 2) AS avg_order_value
FROM DIM_CUSTOMER c
JOIN DIM_RFM_SEGMENT s
    ON c.segment_id = s.segment_id
GROUP BY c.primary_country, s.segment_name;

CREATE OR REPLACE VIEW VW_MONTHLY_SALES_TREND AS
SELECT
    d.year_month,
    d.year_num,
    d.month_num,
    d.month_name,
    c.segment_name,
    COUNT(DISTINCT f.customer_id) AS active_customers,
    COUNT(DISTINCT f.invoice_no) AS distinct_orders,
    SUM(f.quantity) AS total_units,
    ROUND(SUM(f.line_total), 2) AS gross_revenue
FROM FACT_TRANSACTIONS f
JOIN DIM_DATE d
    ON f.date_key = d.date_key
JOIN DIM_CUSTOMER c
    ON f.customer_id = c.customer_id
GROUP BY d.year_month, d.year_num, d.month_num, d.month_name, c.segment_name;
