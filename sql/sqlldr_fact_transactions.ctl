-- SQL*Loader Control File for FACT_TRANSACTIONS
-- Usage: sqlldr userid=username/password@db control=sqlldr_fact_transactions.ctl
OPTIONS (SKIP=1, DIRECT=TRUE)
LOAD DATA
INFILE '../data/processed/fact_transactions.csv'
TRUNCATE
INTO TABLE FACT_TRANSACTIONS
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    transaction_id,
    invoice_no,
    stock_code,
    customer_id,
    date_key,
    invoice_day DATE "YYYY-MM-DD",
    invoice_ts TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
    quantity,
    unit_price,
    line_total,
    country
)
