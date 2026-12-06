"""Core RFM metric computation, deterministic NTILE(5) scoring, and segment assignment."""

from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import CANONICAL_SEGMENTS, SEGMENT_ORDER


def compute_sql_ntile(
    df: pd.DataFrame,
    sort_col: str,
    ascending: bool,
    buckets: int = 5,
    tie_col: str = "CustomerID",
) -> pd.Series:
    """Assign 1..buckets using exact SQL NTILE semantics with deterministic tie-breaking.

    Matches Oracle/DuckDB `NTILE(buckets) OVER (ORDER BY sort_col ASC|DESC, tie_col ASC)`.
    """
    n = len(df)
    if n == 0:
        return pd.Series(dtype="int64", index=df.index)

    ordered = df.sort_values(by=[sort_col, tie_col], ascending=[ascending, True], kind="mergesort")
    q, r = divmod(n, buckets)
    cutoff = r * (q + 1)

    positions = np.arange(n, dtype=np.int64)
    scores = np.where(
        positions < cutoff,
        (positions // (q + 1)) + 1,
        r + ((positions - cutoff) // max(q, 1)) + 1,
    )
    return pd.Series(scores, index=ordered.index, dtype="int64").reindex(df.index)


def assign_rfm_segment(r_score: int, f_score: int, m_score: int) -> str:
    """Map an (R, F, M) score tuple onto a mutually exclusive behavioural segment."""
    if r_score >= 4 and f_score >= 4 and m_score >= 4:
        return "Champions"
    if r_score >= 3 and f_score >= 3:
        return "Loyal Customers"
    if r_score >= 3 and f_score <= 2:
        return "Potential Loyalists"
    if r_score <= 2 and f_score >= 3:
        return "At Risk"
    if r_score == 2 and f_score <= 2:
        return "Hibernating"
    return "Lost"


def build_rfm_table(
    clean_sales: pd.DataFrame,
    refunds: pd.DataFrame | None = None,
    reference_date: pd.Timestamp | None = None,
) -> tuple[pd.DataFrame, pd.Timestamp]:
    """Compute customer-level RFM metrics, refund stats, NTILE(5) scores, and segments."""
    if clean_sales.empty:
        raise ValueError("clean_sales cannot be empty when computing RFM metrics.")

    sales = clean_sales.copy()
    if "InvoiceDay" not in sales.columns:
        sales["InvoiceDay"] = pd.to_datetime(sales["InvoiceDate"]).dt.floor("D")
    if "LineTotal" not in sales.columns:
        sales["LineTotal"] = (sales["Quantity"] * sales["UnitPrice"]).round(2)

    if reference_date is None:
        reference_date = sales["InvoiceDay"].max() + pd.Timedelta(days=1)
    else:
        reference_date = pd.Timestamp(reference_date).floor("D")

    # Determine primary country per customer deterministically (highest revenue, then alphabetical).
    cust_country = (
        sales.groupby(["CustomerID", "Country"], as_index=False)["LineTotal"]
        .sum()
        .sort_values(by=["CustomerID", "LineTotal", "Country"], ascending=[True, False, True])
        .drop_duplicates(subset=["CustomerID"], keep="first")
        .rename(columns={"Country": "PrimaryCountry"})[["CustomerID", "PrimaryCountry"]]
    )

    rfm = (
        sales.groupby("CustomerID", as_index=False)
        .agg(
            FirstPurchaseDate=("InvoiceDay", "min"),
            LastPurchaseDate=("InvoiceDay", "max"),
            Frequency=("InvoiceNo", "nunique"),
            TotalUnits=("Quantity", "sum"),
            Monetary=("LineTotal", "sum"),
        )
    )
    rfm["Monetary"] = rfm["Monetary"].round(2)
    rfm["Recency"] = (reference_date - rfm["LastPurchaseDate"]).dt.days.astype("int64")
    rfm["AvgOrderValue"] = (rfm["Monetary"] / rfm["Frequency"]).round(2)
    rfm["IsOneTimeBuyer"] = rfm["Frequency"] == 1
    rfm = rfm.merge(cust_country, on="CustomerID", how="left")

    # Attach customer-level refund metrics without polluting positive purchase metrics.
    if refunds is not None and not refunds.empty:
        refund_copy = refunds.copy()
        if "LineTotal" not in refund_copy.columns:
            refund_copy["LineTotal"] = (refund_copy["Quantity"] * refund_copy["UnitPrice"]).round(2)
        refund_agg = (
            refund_copy.groupby("CustomerID", as_index=False)
            .agg(
                RefundOrders=("InvoiceNo", "nunique"),
                RefundAmount=("LineTotal", lambda s: round(abs(float(s.sum())), 2)),
            )
        )
        rfm = rfm.merge(refund_agg, on="CustomerID", how="left")
    else:
        rfm["RefundOrders"] = 0
        rfm["RefundAmount"] = 0.0

    rfm["RefundOrders"] = rfm["RefundOrders"].fillna(0).astype("int64")
    rfm["RefundAmount"] = rfm["RefundAmount"].fillna(0.0).round(2)
    rfm["NetMonetary"] = (rfm["Monetary"] - rfm["RefundAmount"]).round(2)

    # Deterministic SQL-parity NTILE(5) scoring.
    rfm["R_Score"] = compute_sql_ntile(rfm, sort_col="Recency", ascending=False, buckets=5)
    rfm["F_Score"] = compute_sql_ntile(rfm, sort_col="Frequency", ascending=True, buckets=5)
    rfm["M_Score"] = compute_sql_ntile(rfm, sort_col="Monetary", ascending=True, buckets=5)
    rfm["RFM_Composite"] = (rfm["R_Score"] * 100 + rfm["F_Score"] * 10 + rfm["M_Score"]).astype("int64")
    rfm["RFM_Code"] = (
        rfm["R_Score"].astype(str) + rfm["F_Score"].astype(str) + rfm["M_Score"].astype(str)
    )
    rfm["Segment"] = [
        assign_rfm_segment(int(r), int(f), int(m))
        for r, f, m in zip(rfm["R_Score"], rfm["F_Score"], rfm["M_Score"])
    ]

    rfm = rfm.sort_values(by=["RFM_Composite", "Monetary", "CustomerID"], ascending=[False, False, True]).reset_index(
        drop=True
    )
    return rfm, reference_date


def summarize_segments(rfm: pd.DataFrame) -> pd.DataFrame:
    """Summarize all 6 canonical segments, preserving zero-count (empty) segments."""
    canonical_df = pd.DataFrame(CANONICAL_SEGMENTS)[
        ["segment_id", "segment_name", "priority", "rule_description", "recommended_action"]
    ].rename(columns={"segment_name": "Segment"})

    if rfm.empty:
        agg = pd.DataFrame(
            columns=[
                "Segment",
                "CustomerCount",
                "TotalRevenue",
                "TotalNetRevenue",
                "AvgRecency",
                "AvgFrequency",
                "AvgMonetary",
                "TotalOrders",
            ]
        )
    else:
        agg = rfm.groupby("Segment", as_index=False).agg(
            CustomerCount=("CustomerID", "count"),
            TotalRevenue=("Monetary", "sum"),
            TotalNetRevenue=("NetMonetary", "sum"),
            AvgRecency=("Recency", "mean"),
            AvgFrequency=("Frequency", "mean"),
            AvgMonetary=("Monetary", "mean"),
            TotalOrders=("Frequency", "sum"),
        )

    summary = canonical_df.merge(agg, on="Segment", how="left")
    summary["CustomerCount"] = summary["CustomerCount"].fillna(0).astype("int64")
    summary["TotalOrders"] = summary["TotalOrders"].fillna(0).astype("int64")
    for col in ["TotalRevenue", "TotalNetRevenue", "AvgRecency", "AvgFrequency", "AvgMonetary"]:
        summary[col] = summary[col].fillna(0.0).round(2)

    total_customers = max(int(summary["CustomerCount"].sum()), 1)
    total_revenue = float(summary["TotalRevenue"].sum())
    summary["CustomerSharePct"] = (summary["CustomerCount"] / total_customers * 100).round(2)
    summary["RevenueSharePct"] = (
        (summary["TotalRevenue"] / total_revenue * 100).round(2) if total_revenue > 0 else 0.0
    )

    summary["Segment"] = pd.Categorical(summary["Segment"], categories=SEGMENT_ORDER, ordered=True)
    return summary.sort_values("Segment").reset_index(drop=True)
