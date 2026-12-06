"""Unit and integration tests covering all required RFM edge cases and SQL parity."""

from __future__ import annotations

import pandas as pd

from src.cleaning import clean_retail_transactions
from src.config import SEGMENT_ORDER
from src.rfm_engine import assign_rfm_segment, build_rfm_table, summarize_segments
from src.star_schema import build_star_schema_tables
from src.verify_sql_parity import run_sql_parity_check


def _sample_raw_df() -> pd.DataFrame:
    rows = [
        # Customer 1001: 2 valid orders + 1 exact duplicate row + 1 refund
        ("500001", "A01", "ITEM A", 2, "2025-12-01 10:00:00", 10.0, 1001.0, "United Kingdom"),
        ("500001", "A01", "ITEM A", 2, "2025-12-01 10:00:00", 10.0, 1001.0, "United Kingdom"),  # duplicate
        ("500002", "A02", "ITEM B", 3, "2025-12-10 11:00:00", 20.0, 1001.0, "United Kingdom"),
        ("C500003", "A01", "ITEM A", -1, "2025-12-11 12:00:00", 10.0, 1001.0, "United Kingdom"),  # refund
        # Customer 1002: single-order customer (Frequency = 1)
        ("500004", "A01", "ITEM A", 1, "2025-12-09 09:00:00", 15.0, 1002.0, "France"),
        # Customer 1003: single-order customer tied with 1002 on Frequency = 1 & Monetary = 15
        ("500005", "A01", "ITEM A", 1, "2025-12-09 09:00:00", 15.0, 1003.0, "Germany"),
        # Customer 1004: older buyer with 3 orders
        ("500006", "A03", "ITEM C", 5, "2025-10-01 09:00:00", 10.0, 1004.0, "United Kingdom"),
        ("500007", "A03", "ITEM C", 5, "2025-10-05 09:00:00", 10.0, 1004.0, "United Kingdom"),
        ("500008", "A03", "ITEM C", 5, "2025-10-10 09:00:00", 10.0, 1004.0, "United Kingdom"),
        # Customer 1005: high-value recent buyer
        ("500009", "A04", "ITEM D", 10, "2025-12-11 15:00:00", 50.0, 1005.0, "United Kingdom"),
        ("500010", "A04", "ITEM D", 10, "2025-12-12 16:00:00", 50.0, 1005.0, "United Kingdom"),
        ("500011", "A04", "ITEM D", 10, "2025-12-13 17:00:00", 50.0, 1005.0, "United Kingdom"),
        ("500012", "A04", "ITEM D", 10, "2025-12-14 18:00:00", 50.0, 1005.0, "United Kingdom"),
        # Excluded rows: missing CustomerID, zero UnitPrice
        ("500013", "A01", "ITEM A", 1, "2025-12-14 10:00:00", 10.0, None, "United Kingdom"),
        ("500014", "A01", "ITEM A", 1, "2025-12-14 10:00:00", 0.0, 1006.0, "United Kingdom"),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "InvoiceNo",
            "StockCode",
            "Description",
            "Quantity",
            "InvoiceDate",
            "UnitPrice",
            "CustomerID",
            "Country",
        ],
    )


def test_cleaning_isolates_refunds_duplicates_and_null_customers() -> None:
    res = clean_retail_transactions(_sample_raw_df())
    assert res.raw_row_count == 15
    assert len(res.refunds) == 1
    assert len(res.clean_sales) == 11
    # Customer 1001 had 1 duplicate removed: valid LineTotal = (2*10) + (3*20) = 80
    c1001_total = res.clean_sales.loc[res.clean_sales["CustomerID"] == "1001", "LineTotal"].sum()
    assert c1001_total == 80.0


def test_single_order_and_refund_handling() -> None:
    res = clean_retail_transactions(_sample_raw_df())
    rfm, _ = build_rfm_table(res.clean_sales, res.refunds)

    c1001 = rfm.loc[rfm["CustomerID"] == "1001"].iloc[0]
    assert c1001["Frequency"] == 2
    assert c1001["Monetary"] == 80.0
    assert c1001["RefundOrders"] == 1
    assert c1001["RefundAmount"] == 10.0
    assert c1001["NetMonetary"] == 70.0
    assert bool(c1001["IsOneTimeBuyer"]) is False

    c1002 = rfm.loc[rfm["CustomerID"] == "1002"].iloc[0]
    assert c1002["Frequency"] == 1
    assert bool(c1002["IsOneTimeBuyer"]) is True


def test_tie_breaking_and_sql_ntile_parity(tmp_path) -> None:
    res = clean_retail_transactions(_sample_raw_df())
    rfm, ref_dt = build_rfm_table(res.clean_sales, res.refunds)
    paths = build_star_schema_tables(res.clean_sales, rfm, tmp_path)
    fact_df = pd.read_csv(paths["fact_transactions"], dtype={"customer_id": "string", "invoice_no": "string"})

    parity = run_sql_parity_check(fact_df, rfm, ref_dt)
    assert parity["all_exact_match"] is True


def test_empty_segments_preserved_and_exhaustive_coverage() -> None:
    # Verify exhaustive mapping across all 125 (R, F, M) score triples
    for r in range(1, 6):
        for f in range(1, 6):
            for m in range(1, 6):
                seg = assign_rfm_segment(r, f, m)
                assert seg in SEGMENT_ORDER

    # With only 5 customers, at least one canonical segment has 0 customers; summary must retain all 6
    res = clean_retail_transactions(_sample_raw_df())
    rfm, _ = build_rfm_table(res.clean_sales, res.refunds)
    summary = summarize_segments(rfm)
    assert list(summary["Segment"]) == SEGMENT_ORDER
    assert (summary["CustomerCount"] == 0).any()
    assert summary["CustomerCount"].sum() == len(rfm)
