-- =============================================================================
-- Project 2: Customer Segmentation Using RFM (Oracle SQL)
-- Author: Shivendra Pratap Singh
-- Script: 01_ddl_star_schema.sql
-- Purpose: Drop and recreate Staging + Star Schema tables, constraints, & indexes
-- =============================================================================

-- Clean up existing objects safely (Oracle 12c+ / 19c / 21c compatible)
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'FACT_TRANSACTIONS', 'FACT_REFUNDS', 'DIM_CUSTOMER',
            'DIM_PRODUCT', 'DIM_DATE', 'DIM_RFM_SEGMENT', 'STG_ONLINE_RETAIL'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS PURGE';
    END LOOP;
END;
/

-- -----------------------------------------------------------------------------
-- 1. Staging Table (Raw Online Retail Ingestion)
-- -----------------------------------------------------------------------------
CREATE TABLE STG_ONLINE_RETAIL (
    invoice_no      VARCHAR2(20),
    stock_code      VARCHAR2(30),
    description     VARCHAR2(255),
    quantity        NUMBER(10, 0),
    invoice_ts      TIMESTAMP,
    unit_price      NUMBER(12, 4),
    customer_id     VARCHAR2(20),
    country         VARCHAR2(80),
    loaded_at       TIMESTAMP DEFAULT SYSTIMESTAMP
);

-- -----------------------------------------------------------------------------
-- 2. Dimension: Canonical RFM Segments (Preserves Empty Segments in Reporting)
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_RFM_SEGMENT (
    segment_id          NUMBER(2)       CONSTRAINT pk_dim_rfm_segment PRIMARY KEY,
    segment_name        VARCHAR2(40)    NOT NULL UNIQUE,
    priority_order      NUMBER(2)       NOT NULL,
    rule_description    VARCHAR2(150)   NOT NULL,
    recommended_action  VARCHAR2(300)   NOT NULL
);

-- -----------------------------------------------------------------------------
-- 3. Dimension: Customers (Enriched with RFM Metrics & Scores)
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_CUSTOMER (
    customer_id          VARCHAR2(20)   CONSTRAINT pk_dim_customer PRIMARY KEY,
    primary_country      VARCHAR2(80)   NOT NULL,
    first_purchase_date  DATE,
    last_purchase_date   DATE,
    recency_days         NUMBER(6),
    frequency_orders     NUMBER(8),
    monetary_total       NUMBER(14, 2),
    refund_orders        NUMBER(8)      DEFAULT 0 NOT NULL,
    refund_amount        NUMBER(14, 2)  DEFAULT 0 NOT NULL,
    net_monetary         NUMBER(14, 2)  DEFAULT 0 NOT NULL,
    avg_order_value      NUMBER(12, 2),
    is_one_time_buyer    NUMBER(1)      DEFAULT 0 CHECK (is_one_time_buyer IN (0, 1)),
    r_score              NUMBER(1)      CHECK (r_score BETWEEN 1 AND 5),
    f_score              NUMBER(1)      CHECK (f_score BETWEEN 1 AND 5),
    m_score              NUMBER(1)      CHECK (m_score BETWEEN 1 AND 5),
    rfm_composite        NUMBER(3),
    rfm_code             VARCHAR2(3),
    segment_id           NUMBER(2)      CONSTRAINT fk_cust_segment REFERENCES DIM_RFM_SEGMENT(segment_id),
    segment_name         VARCHAR2(40),
    updated_at           TIMESTAMP      DEFAULT SYSTIMESTAMP
);

-- -----------------------------------------------------------------------------
-- 4. Dimension: Products
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_PRODUCT (
    stock_code           VARCHAR2(30)   CONSTRAINT pk_dim_product PRIMARY KEY,
    product_description  VARCHAR2(255)  NOT NULL
);

-- -----------------------------------------------------------------------------
-- 5. Dimension: Calendar Date
-- -----------------------------------------------------------------------------
CREATE TABLE DIM_DATE (
    date_key        NUMBER(8)       CONSTRAINT pk_dim_date PRIMARY KEY,
    full_date       DATE            NOT NULL UNIQUE,
    year_num        NUMBER(4)       NOT NULL,
    quarter_num     NUMBER(1)       NOT NULL,
    month_num       NUMBER(2)       NOT NULL,
    month_name      VARCHAR2(10)    NOT NULL,
    year_month      VARCHAR2(7)     NOT NULL,
    day_of_week     VARCHAR2(15)    NOT NULL,
    is_weekend      NUMBER(1)       CHECK (is_weekend IN (0, 1))
);

-- -----------------------------------------------------------------------------
-- 6. Fact: Valid Completed Sales Transactions
-- -----------------------------------------------------------------------------
CREATE TABLE FACT_TRANSACTIONS (
    transaction_id  NUMBER(12)      CONSTRAINT pk_fact_transactions PRIMARY KEY,
    invoice_no      VARCHAR2(20)    NOT NULL,
    stock_code      VARCHAR2(30)    NOT NULL CONSTRAINT fk_fact_product REFERENCES DIM_PRODUCT(stock_code),
    customer_id     VARCHAR2(20)    NOT NULL CONSTRAINT fk_fact_customer REFERENCES DIM_CUSTOMER(customer_id),
    date_key        NUMBER(8)       NOT NULL CONSTRAINT fk_fact_date REFERENCES DIM_DATE(date_key),
    invoice_day     DATE            NOT NULL,
    invoice_ts      TIMESTAMP       NOT NULL,
    quantity        NUMBER(10)      NOT NULL CHECK (quantity > 0),
    unit_price      NUMBER(12, 4)   NOT NULL CHECK (unit_price > 0),
    line_total      NUMBER(14, 2)   NOT NULL,
    country         VARCHAR2(80)    NOT NULL
);

-- -----------------------------------------------------------------------------
-- 7. Fact: Isolated Cancellations / Refunds (Audit & Net Monetary Tracking)
-- -----------------------------------------------------------------------------
CREATE TABLE FACT_REFUNDS (
    refund_id       NUMBER(12)      GENERATED BY DEFAULT AS IDENTITY CONSTRAINT pk_fact_refunds PRIMARY KEY,
    invoice_no      VARCHAR2(20)    NOT NULL,
    stock_code      VARCHAR2(30)    NOT NULL,
    customer_id     VARCHAR2(20)    NOT NULL,
    invoice_day     DATE            NOT NULL,
    quantity        NUMBER(10)      NOT NULL,
    unit_price      NUMBER(12, 4)   NOT NULL,
    refund_total    NUMBER(14, 2)   NOT NULL,
    country         VARCHAR2(80)    NOT NULL
);

-- Analytical Indexes
CREATE INDEX idx_fact_cust_day    ON FACT_TRANSACTIONS(customer_id, invoice_day);
CREATE INDEX idx_fact_date_key    ON FACT_TRANSACTIONS(date_key);
CREATE INDEX idx_fact_stock_code  ON FACT_TRANSACTIONS(stock_code);
CREATE INDEX idx_fact_invoice_no  ON FACT_TRANSACTIONS(invoice_no);
CREATE INDEX idx_refund_cust      ON FACT_REFUNDS(customer_id);
CREATE INDEX idx_cust_segment     ON DIM_CUSTOMER(segment_name);
