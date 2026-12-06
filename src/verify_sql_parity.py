"""Automated verification: DuckDB SQL NTILE(5) parity check and 20-customer manual audit selection."""

from __future__ import annotations

import duckdb
import pandas as pd


SQL_PARITY_QUERY = """
WITH base_agg AS (
    SELECT
        customer_id,
        MIN(CAST(invoice_day AS DATE)) AS first_purchase_date,
        MAX(CAST(invoice_day AS DATE)) AS last_purchase_date,
        DATE_DIFF('day', MAX(CAST(invoice_day AS DATE)), CAST(? AS DATE)) AS recency_days,
        COUNT(DISTINCT invoice_no) AS frequency_orders,
        ROUND(SUM(line_total), 2) AS monetary_total
    FROM fact_transactions
    GROUP BY customer_id
),
scored AS (
    SELECT
        customer_id,
        first_purchase_date,
        last_purchase_date,
        recency_days,
        frequency_orders,
        monetary_total,
        NTILE(5) OVER (ORDER BY recency_days DESC, customer_id ASC) AS r_score,
        NTILE(5) OVER (ORDER BY frequency_orders ASC, customer_id ASC) AS f_score,
        NTILE(5) OVER (ORDER BY monetary_total ASC, customer_id ASC) AS m_score
    FROM base_agg
)
SELECT
    customer_id,
    recency_days,
    frequency_orders,
    monetary_total,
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
FROM scored
ORDER BY customer_id
"""


def run_sql_parity_check(
    fact_transactions: pd.DataFrame,
    rfm_python: pd.DataFrame,
    reference_date: pd.Timestamp,
) -> dict[str, object]:
    """Execute the SQL NTILE(5) scoring query via DuckDB and verify 100% row-level parity with Python."""
    con = duckdb.connect(":memory:")
    con.register("fact_transactions", fact_transactions)
    ref_str = pd.Timestamp(reference_date).strftime("%Y-%m-%d")
    sql_df = con.execute(SQL_PARITY_QUERY, [ref_str]).df()
    con.close()

    py_cmp = (
        rfm_python[
            ["CustomerID", "Recency", "Frequency", "Monetary", "R_Score", "F_Score", "M_Score", "RFM_Composite", "Segment"]
        ]
        .rename(
            columns={
                "CustomerID": "customer_id",
                "Recency": "recency_days",
                "Frequency": "frequency_orders",
                "Monetary": "monetary_total",
                "R_Score": "r_score",
                "F_Score": "f_score",
                "M_Score": "m_score",
                "RFM_Composite": "rfm_composite",
                "Segment": "segment_name",
            }
        )
        .sort_values("customer_id")
        .reset_index(drop=True)
    )

    sql_cmp = sql_df[
        ["customer_id", "recency_days", "frequency_orders", "monetary_total", "r_score", "f_score", "m_score", "rfm_composite", "segment_name"]
    ].sort_values("customer_id").reset_index(drop=True)

    merged = py_cmp.merge(sql_cmp, on="customer_id", suffixes=("_py", "_sql"))
    recency_match = int((merged["recency_days_py"] == merged["recency_days_sql"]).sum())
    freq_match = int((merged["frequency_orders_py"] == merged["frequency_orders_sql"]).sum())
    monetary_match = int(((merged["monetary_total_py"] - merged["monetary_total_sql"]).abs() < 0.01).sum())
    r_match = int((merged["r_score_py"] == merged["r_score_sql"]).sum())
    f_match = int((merged["f_score_py"] == merged["f_score_sql"]).sum())
    m_match = int((merged["m_score_py"] == merged["m_score_sql"]).sum())
    seg_match = int((merged["segment_name_py"] == merged["segment_name_sql"]).sum())

    total = len(merged)
    return {
        "total_customers": total,
        "recency_matches": recency_match,
        "frequency_matches": freq_match,
        "monetary_matches": monetary_match,
        "r_score_matches": r_match,
        "f_score_matches": f_match,
        "m_score_matches": m_match,
        "segment_matches": seg_match,
        "all_exact_match": (
            total == len(py_cmp) == len(sql_cmp)
            and recency_match == total
            and freq_match == total
            and monetary_match == total
            and r_match == total
            and f_match == total
            and m_match == total
            and seg_match == total
        ),
        "sql_df": sql_cmp,
    }


def select_20_audit_customers(rfm: pd.DataFrame) -> pd.DataFrame:
    """Select 20 diverse, representative sample customers covering all segments and edge cases."""
    selected_ids: list[str] = []

    def add_first(mask: pd.Series, limit: int = 1) -> None:
        candidates = rfm.loc[mask & (~rfm["CustomerID"].isin(selected_ids)), "CustomerID"].tolist()
        selected_ids.extend(candidates[:limit])

    # Cover all 6 segments (2-3 each) + single-order + refund + high-tie boundary cases
    for seg in ["Champions", "Loyal Customers", "Potential Loyalists", "At Risk", "Hibernating", "Lost"]:
        add_first(rfm["Segment"] == seg, limit=2)

    # Edge cases: single-order customer, customer with refunds, customer with 10+ orders
    add_first(rfm["IsOneTimeBuyer"] & (rfm["RefundOrders"] == 0), limit=2)
    add_first(rfm["RefundOrders"] > 0, limit=3)
    add_first(rfm["Frequency"] >= 10, limit=1)

    # Fill any remaining slots up to 20 deterministically across segments
    for seg in ["Champions", "Potential Loyalists", "At Risk", "Lost"]:
        if len(selected_ids) < 20:
            add_first(rfm["Segment"] == seg, limit=1)

    if len(selected_ids) < 20:
        add_first(pd.Series(True, index=rfm.index), limit=20 - len(selected_ids))

    return rfm[rfm["CustomerID"].isin(selected_ids[:20])].sort_values("CustomerID").reset_index(drop=True)
