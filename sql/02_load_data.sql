-- =============================================================================
-- Project 2: Customer Segmentation Using RFM (Oracle SQL)
-- Author: Shivendra Pratap Singh
-- Script: 02_load_data.sql
-- Purpose: Seed DIM_RFM_SEGMENT and transform STG_ONLINE_RETAIL into Star Schema
-- =============================================================================

-- 1. Seed the 6 Canonical RFM Segments
MERGE INTO DIM_RFM_SEGMENT tgt
USING (
    SELECT 1 AS segment_id, 'Champions' AS segment_name, 1 AS priority_order,
           'R >= 4 AND F >= 4 AND M >= 4' AS rule_description,
           'Reward with VIP tiers, early product access, and referral incentives.' AS recommended_action FROM DUAL UNION ALL
    SELECT 2, 'Loyal Customers', 2,
           'R >= 3 AND F >= 3 (excluding Champions)',
           'Upsell higher-margin bundles and enroll in loyalty points programs.' FROM DUAL UNION ALL
    SELECT 3, 'Potential Loyalists', 3,
           'R >= 3 AND F <= 2',
           'Send onboarding sequences, second-purchase coupons, and product recommendations.' FROM DUAL UNION ALL
    SELECT 4, 'At Risk', 4,
           'R <= 2 AND F >= 3',
           'Trigger win-back campaigns with personalized discounts and feedback surveys.' FROM DUAL UNION ALL
    SELECT 5, 'Hibernating', 5,
           'R = 2 AND F <= 2',
           'Re-engage with seasonal offers and curated bestsellers.' FROM DUAL UNION ALL
    SELECT 6, 'Lost', 6,
           'R = 1 AND F <= 2',
           'Run low-cost automated reactivation or suppress from high-cost mailers.' FROM DUAL
) src
ON (tgt.segment_id = src.segment_id)
WHEN MATCHED THEN
    UPDATE SET tgt.segment_name = src.segment_name,
               tgt.priority_order = src.priority_order,
               tgt.rule_description = src.rule_description,
               tgt.recommended_action = src.recommended_action
WHEN NOT MATCHED THEN
    INSERT (segment_id, segment_name, priority_order, rule_description, recommended_action)
    VALUES (src.segment_id, src.segment_name, src.priority_order, src.rule_description, src.recommended_action);

-- 2. Deduplicate Staging & Populate DIM_PRODUCT
MERGE INTO DIM_PRODUCT tgt
USING (
    SELECT stock_code, product_description
    FROM (
        SELECT
            UPPER(TRIM(stock_code)) AS stock_code,
            NVL(TRIM(description), 'UNKNOWN ITEM') AS product_description,
            ROW_NUMBER() OVER (
                PARTITION BY UPPER(TRIM(stock_code))
                ORDER BY COUNT(*) DESC, NVL(TRIM(description), 'UNKNOWN ITEM') ASC
            ) AS rn
        FROM STG_ONLINE_RETAIL
        WHERE stock_code IS NOT NULL
          AND customer_id IS NOT NULL
          AND unit_price > 0
          AND quantity > 0
          AND UPPER(TRIM(invoice_no)) NOT LIKE 'C%'
        GROUP BY UPPER(TRIM(stock_code)), NVL(TRIM(description), 'UNKNOWN ITEM')
    )
    WHERE rn = 1
) src
ON (tgt.stock_code = src.stock_code)
WHEN MATCHED THEN
    UPDATE SET tgt.product_description = src.product_description
WHEN NOT MATCHED THEN
    INSERT (stock_code, product_description)
    VALUES (src.stock_code, src.product_description);

-- 3. Populate DIM_DATE
MERGE INTO DIM_DATE tgt
USING (
    SELECT DISTINCT
        TO_NUMBER(TO_CHAR(TRUNC(invoice_ts), 'YYYYMMDD')) AS date_key,
        TRUNC(invoice_ts) AS full_date,
        EXTRACT(YEAR FROM TRUNC(invoice_ts)) AS year_num,
        TO_NUMBER(TO_CHAR(TRUNC(invoice_ts), 'Q')) AS quarter_num,
        EXTRACT(MONTH FROM TRUNC(invoice_ts)) AS month_num,
        TO_CHAR(TRUNC(invoice_ts), 'Mon') AS month_name,
        TO_CHAR(TRUNC(invoice_ts), 'YYYY-MM') AS year_month,
        RTRIM(TO_CHAR(TRUNC(invoice_ts), 'Day')) AS day_of_week,
        CASE WHEN TO_CHAR(TRUNC(invoice_ts), 'DY', 'NLS_DATE_LANGUAGE=ENGLISH') IN ('SAT', 'SUN') THEN 1 ELSE 0 END AS is_weekend
    FROM STG_ONLINE_RETAIL
    WHERE invoice_ts IS NOT NULL
      AND customer_id IS NOT NULL
      AND unit_price > 0
      AND quantity > 0
      AND UPPER(TRIM(invoice_no)) NOT LIKE 'C%'
) src
ON (tgt.date_key = src.date_key)
WHEN NOT MATCHED THEN
    INSERT (date_key, full_date, year_num, quarter_num, month_num, month_name, year_month, day_of_week, is_weekend)
    VALUES (src.date_key, src.full_date, src.year_num, src.quarter_num, src.month_num, src.month_name, src.year_month, src.day_of_week, src.is_weekend);

-- 4. Populate DIM_CUSTOMER base keys (scores updated by SP_REFRESH_RFM_SEGMENTS)
MERGE INTO DIM_CUSTOMER tgt
USING (
    SELECT customer_id, primary_country
    FROM (
        SELECT
            TRIM(customer_id) AS customer_id,
            NVL(TRIM(country), 'Unspecified') AS primary_country,
            ROW_NUMBER() OVER (
                PARTITION BY TRIM(customer_id)
                ORDER BY SUM(quantity * unit_price) DESC, NVL(TRIM(country), 'Unspecified') ASC
            ) AS rn
        FROM STG_ONLINE_RETAIL
        WHERE customer_id IS NOT NULL
          AND unit_price > 0
          AND quantity > 0
          AND UPPER(TRIM(invoice_no)) NOT LIKE 'C%'
        GROUP BY TRIM(customer_id), NVL(TRIM(country), 'Unspecified')
    )
    WHERE rn = 1
) src
ON (tgt.customer_id = src.customer_id)
WHEN MATCHED THEN
    UPDATE SET tgt.primary_country = src.primary_country
WHEN NOT MATCHED THEN
    INSERT (customer_id, primary_country)
    VALUES (src.customer_id, src.primary_country);

-- 5. Isolate Refunds / Cancellations into FACT_REFUNDS (deduplicated)
INSERT INTO FACT_REFUNDS (
    invoice_no, stock_code, customer_id, invoice_day, quantity, unit_price, refund_total, country
)
SELECT
    invoice_no, stock_code, customer_id, TRUNC(invoice_ts), quantity, unit_price,
    ROUND(quantity * unit_price, 2), country
FROM (
    SELECT
        TRIM(invoice_no) AS invoice_no,
        UPPER(TRIM(stock_code)) AS stock_code,
        TRIM(customer_id) AS customer_id,
        invoice_ts,
        quantity,
        unit_price,
        NVL(TRIM(country), 'Unspecified') AS country,
        ROW_NUMBER() OVER (
            PARTITION BY TRIM(invoice_no), UPPER(TRIM(stock_code)), TRIM(customer_id), invoice_ts, quantity, unit_price, NVL(TRIM(country), 'Unspecified')
            ORDER BY ROWID
        ) AS rn
    FROM STG_ONLINE_RETAIL
    WHERE customer_id IS NOT NULL
      AND unit_price > 0
      AND (UPPER(TRIM(invoice_no)) LIKE 'C%' OR quantity < 0)
)
WHERE rn = 1;

-- 6. Load Valid Completed Sales into FACT_TRANSACTIONS (deduplicated)
INSERT INTO FACT_TRANSACTIONS (
    transaction_id, invoice_no, stock_code, customer_id, date_key,
    invoice_day, invoice_ts, quantity, unit_price, line_total, country
)
SELECT
    ROW_NUMBER() OVER (ORDER BY invoice_ts, invoice_no, stock_code, customer_id) AS transaction_id,
    invoice_no,
    stock_code,
    customer_id,
    TO_NUMBER(TO_CHAR(TRUNC(invoice_ts), 'YYYYMMDD')) AS date_key,
    TRUNC(invoice_ts) AS invoice_day,
    invoice_ts,
    quantity,
    unit_price,
    ROUND(quantity * unit_price, 2) AS line_total,
    country
FROM (
    SELECT
        TRIM(invoice_no) AS invoice_no,
        UPPER(TRIM(stock_code)) AS stock_code,
        TRIM(customer_id) AS customer_id,
        invoice_ts,
        quantity,
        unit_price,
        NVL(TRIM(country), 'Unspecified') AS country,
        ROW_NUMBER() OVER (
            PARTITION BY TRIM(invoice_no), UPPER(TRIM(stock_code)), TRIM(customer_id), invoice_ts, quantity, unit_price, NVL(TRIM(country), 'Unspecified')
            ORDER BY ROWID
        ) AS rn
    FROM STG_ONLINE_RETAIL
    WHERE customer_id IS NOT NULL
      AND invoice_ts IS NOT NULL
      AND unit_price > 0
      AND quantity > 0
      AND UPPER(TRIM(invoice_no)) NOT LIKE 'C%'
)
WHERE rn = 1;

COMMIT;
