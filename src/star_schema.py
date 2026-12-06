"""Export Star Schema dimension and fact tables for Oracle SQL and Power BI."""

from __future__ import annotations

from pathlib import Path
import pandas as pd

from src.config import CANONICAL_SEGMENTS


def build_star_schema_tables(
    clean_sales: pd.DataFrame,
    rfm: pd.DataFrame,
    output_dir: Path,
) -> dict[str, Path]:
    """Create DIM_CUSTOMER, DIM_PRODUCT, DIM_DATE, DIM_RFM_SEGMENT, and FACT_TRANSACTIONS CSV files."""
    output_dir.mkdir(parents=True, exist_ok=True)

    dim_rfm_segment = pd.DataFrame(CANONICAL_SEGMENTS)[
        ["segment_id", "segment_name", "priority", "rule_description", "recommended_action"]
    ].rename(columns={"priority": "priority_order"})

    # DIM_CUSTOMER enriched with RFM attributes for Power BI & Oracle reporting
    dim_customer = rfm[
        [
            "CustomerID",
            "PrimaryCountry",
            "FirstPurchaseDate",
            "LastPurchaseDate",
            "Recency",
            "Frequency",
            "Monetary",
            "RefundOrders",
            "RefundAmount",
            "NetMonetary",
            "AvgOrderValue",
            "IsOneTimeBuyer",
            "R_Score",
            "F_Score",
            "M_Score",
            "RFM_Composite",
            "RFM_Code",
            "Segment",
        ]
    ].rename(
        columns={
            "CustomerID": "customer_id",
            "PrimaryCountry": "primary_country",
            "FirstPurchaseDate": "first_purchase_date",
            "LastPurchaseDate": "last_purchase_date",
            "Recency": "recency_days",
            "Frequency": "frequency_orders",
            "Monetary": "monetary_total",
            "RefundOrders": "refund_orders",
            "RefundAmount": "refund_amount",
            "NetMonetary": "net_monetary",
            "AvgOrderValue": "avg_order_value",
            "IsOneTimeBuyer": "is_one_time_buyer",
            "R_Score": "r_score",
            "F_Score": "f_score",
            "M_Score": "m_score",
            "RFM_Composite": "rfm_composite",
            "RFM_Code": "rfm_code",
            "Segment": "segment_name",
        }
    )

    # DIM_PRODUCT: deterministic one description per StockCode (most frequent, then alphabetical)
    dim_product = (
        clean_sales.groupby(["StockCode", "Description"], as_index=False)
        .size()
        .sort_values(by=["StockCode", "size", "Description"], ascending=[True, False, True])
        .drop_duplicates(subset=["StockCode"], keep="first")
        .rename(columns={"StockCode": "stock_code", "Description": "product_description"})[
            ["stock_code", "product_description"]
        ]
        .reset_index(drop=True)
    )

    # DIM_DATE: unique calendar dates present in transactions
    unique_dates = pd.Series(sorted(clean_sales["InvoiceDay"].unique()))
    dim_date = pd.DataFrame(
        {
            "date_key": unique_dates.dt.strftime("%Y%m%d").astype("int64"),
            "full_date": unique_dates.dt.strftime("%Y-%m-%d"),
            "year_num": unique_dates.dt.year,
            "quarter_num": unique_dates.dt.quarter,
            "month_num": unique_dates.dt.month,
            "month_name": unique_dates.dt.strftime("%b"),
            "year_month": unique_dates.dt.strftime("%Y-%m"),
            "day_of_week": unique_dates.dt.day_name(),
            "is_weekend": unique_dates.dt.day_of_week.isin([5, 6]).astype("int64"),
        }
    )

    # FACT_TRANSACTIONS
    fact_transactions = clean_sales[
        [
            "InvoiceNo",
            "StockCode",
            "CustomerID",
            "InvoiceDay",
            "InvoiceDate",
            "Quantity",
            "UnitPrice",
            "LineTotal",
            "Country",
        ]
    ].copy()
    fact_transactions.insert(0, "transaction_id", range(1, len(fact_transactions) + 1))
    fact_transactions["date_key"] = fact_transactions["InvoiceDay"].dt.strftime("%Y%m%d").astype("int64")
    fact_transactions["invoice_day"] = fact_transactions["InvoiceDay"].dt.strftime("%Y-%m-%d")
    fact_transactions["invoice_ts"] = fact_transactions["InvoiceDate"].dt.strftime("%Y-%m-%d %H:%M:%S")
    fact_transactions = fact_transactions[
        [
            "transaction_id",
            "InvoiceNo",
            "StockCode",
            "CustomerID",
            "date_key",
            "invoice_day",
            "invoice_ts",
            "Quantity",
            "UnitPrice",
            "LineTotal",
            "Country",
        ]
    ].rename(
        columns={
            "InvoiceNo": "invoice_no",
            "StockCode": "stock_code",
            "CustomerID": "customer_id",
            "Quantity": "quantity",
            "UnitPrice": "unit_price",
            "LineTotal": "line_total",
            "Country": "country",
        }
    )

    paths = {
        "dim_customer": output_dir / "dim_customer.csv",
        "dim_product": output_dir / "dim_product.csv",
        "dim_date": output_dir / "dim_date.csv",
        "dim_rfm_segment": output_dir / "dim_rfm_segment.csv",
        "fact_transactions": output_dir / "fact_transactions.csv",
    }
    dim_customer.to_csv(paths["dim_customer"], index=False)
    dim_product.to_csv(paths["dim_product"], index=False)
    dim_date.to_csv(paths["dim_date"], index=False)
    dim_rfm_segment.to_csv(paths["dim_rfm_segment"], index=False)
    fact_transactions.to_csv(paths["fact_transactions"], index=False)
    return paths
