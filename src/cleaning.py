"""Data ingestion, cleaning, and data-quality auditing for Online Retail transactions."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import pandas as pd


REQUIRED_COLUMNS = [
    "InvoiceNo",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "UnitPrice",
    "CustomerID",
    "Country",
]


@dataclass
class CleaningResult:
    """Container for cleaned sales, separated refunds, and data-quality audit metrics."""

    clean_sales: pd.DataFrame
    refunds: pd.DataFrame
    quality_summary: pd.DataFrame
    raw_row_count: int


def load_raw_retail_data(raw_dir: Path) -> pd.DataFrame:
    """Load the Online Retail dataset from CSV (preferred) or XLSX."""
    csv_path = raw_dir / "online_retail.csv"
    xlsx_path = raw_dir / "Online Retail.xlsx"

    if csv_path.exists():
        df = pd.read_csv(
            csv_path,
            dtype={"InvoiceNo": "string", "StockCode": "string", "Description": "string", "Country": "string"},
            parse_dates=["InvoiceDate"],
        )
        return df

    if xlsx_path.exists():
        df = pd.read_excel(
            xlsx_path,
            dtype={"InvoiceNo": "string", "StockCode": "string", "Description": "string", "Country": "string"},
        )
        df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
        df.to_csv(csv_path, index=False)
        return df

    raise FileNotFoundError(f"Neither {csv_path} nor {xlsx_path} was found.")


def clean_retail_transactions(raw_df: pd.DataFrame) -> CleaningResult:
    """Clean raw transactions, isolate refunds, and log every data-quality issue."""
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in raw_df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    df = raw_df.copy()
    raw_count = len(df)

    # Normalize strings and datetimes consistently before quality checks.
    df["InvoiceNo"] = df["InvoiceNo"].astype("string").str.strip()
    df["StockCode"] = df["StockCode"].astype("string").str.strip().str.upper()
    df["Description"] = df["Description"].astype("string").str.strip().fillna("UNKNOWN ITEM")
    df["Country"] = df["Country"].astype("string").str.strip().fillna("Unspecified")
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
    df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")

    audit_rows: list[dict[str, object]] = [
        {"stage": "01_Raw_Loaded", "rule": "Total raw input records", "rows_affected": raw_count, "action": "Retained for inspection"}
    ]

    # 1. Exact duplicate rows
    dup_mask = df.duplicated(keep="first")
    dup_count = int(dup_mask.sum())
    df = df.loc[~dup_mask].copy()
    audit_rows.append(
        {"stage": "02_Exact_Duplicates", "rule": "Identical across all 8 raw columns", "rows_affected": dup_count, "action": "Removed duplicate rows"}
    )

    # 2. Missing CustomerID
    null_cust_mask = df["CustomerID"].isna()
    null_cust_count = int(null_cust_mask.sum())
    df = df.loc[~null_cust_mask].copy()
    df["CustomerID"] = df["CustomerID"].astype("int64").astype("string")
    audit_rows.append(
        {"stage": "03_Missing_CustomerID", "rule": "CustomerID IS NULL (guest/unidentified)", "rows_affected": null_cust_count, "action": "Excluded from customer-level RFM"}
    )

    # 3. Invalid dates or missing numeric values
    invalid_core_mask = df["InvoiceDate"].isna() | df["Quantity"].isna() | df["UnitPrice"].isna() | df["InvoiceNo"].isna()
    invalid_core_count = int(invalid_core_mask.sum())
    df = df.loc[~invalid_core_mask].copy()
    audit_rows.append(
        {"stage": "04_Invalid_Core_Fields", "rule": "Null InvoiceDate / Quantity / UnitPrice / InvoiceNo", "rows_affected": invalid_core_count, "action": "Excluded malformed rows"}
    )

    # 4. Non-positive UnitPrice (adjustments, free samples, bad debt, zero-price entries)
    non_pos_price_mask = df["UnitPrice"] <= 0
    non_pos_price_count = int(non_pos_price_mask.sum())
    df = df.loc[~non_pos_price_mask].copy()
    audit_rows.append(
        {"stage": "05_NonPositive_UnitPrice", "rule": "UnitPrice <= 0 (free samples / write-offs)", "rows_affected": non_pos_price_count, "action": "Excluded from monetary valuation"}
    )

    # 5. Separate cancellations / refunds (InvoiceNo starting with 'C' or Quantity < 0)
    is_refund_mask = df["InvoiceNo"].str.upper().str.startswith("C") | (df["Quantity"] < 0)
    refunds = df.loc[is_refund_mask].copy()
    refunds["LineTotal"] = (refunds["Quantity"] * refunds["UnitPrice"]).round(2)
    refund_count = len(refunds)
    audit_rows.append(
        {"stage": "06_Refunds_Cancellations", "rule": "InvoiceNo LIKE 'C%' OR Quantity < 0", "rows_affected": refund_count, "action": "Isolated to refunds table for net-value tracking"}
    )

    # 6. Zero quantity remaining (if any)
    zero_qty_mask = (~is_refund_mask) & (df["Quantity"] <= 0)
    zero_qty_count = int(zero_qty_mask.sum())
    audit_rows.append(
        {"stage": "07_Zero_Quantity", "rule": "Non-refund rows with Quantity <= 0", "rows_affected": zero_qty_count, "action": "Excluded"}
    )

    clean_sales = df.loc[(~is_refund_mask) & (df["Quantity"] > 0)].copy()
    clean_sales["LineTotal"] = (clean_sales["Quantity"] * clean_sales["UnitPrice"]).round(2)
    clean_sales["InvoiceDay"] = clean_sales["InvoiceDate"].dt.floor("D")

    audit_rows.append(
        {"stage": "08_Clean_Valid_Sales", "rule": "Valid completed purchase lines (Quantity > 0, UnitPrice > 0, CustomerID NOT NULL)", "rows_affected": len(clean_sales), "action": "Loaded into FACT_TRANSACTIONS"}
    )

    quality_summary = pd.DataFrame(audit_rows)
    quality_summary["pct_of_raw"] = (quality_summary["rows_affected"] / max(raw_count, 1) * 100).round(2)

    return CleaningResult(
        clean_sales=clean_sales,
        refunds=refunds,
        quality_summary=quality_summary,
        raw_row_count=raw_count,
    )
