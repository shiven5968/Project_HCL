"""Export compact JS data bundle for the interactive RFM Dashboard web app."""

from __future__ import annotations

import json
import pandas as pd

from src.config import DASHBOARD_DIR, PROCESSED_DATA_DIR


def main() -> None:
    DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)

    rfm = pd.read_csv(PROCESSED_DATA_DIR / "rfm_customer_segments.csv", dtype={"CustomerID": "string"})
    summary = pd.read_csv(PROCESSED_DATA_DIR / "rfm_segment_summary.csv")
    quality = pd.read_csv(PROCESSED_DATA_DIR / "data_quality_issues.csv")
    edge_cases = pd.read_csv(PROCESSED_DATA_DIR / "rfm_edge_cases_audit.csv")
    fact = pd.read_csv(
        PROCESSED_DATA_DIR / "fact_transactions.csv",
        usecols=["invoice_day", "invoice_no", "customer_id", "line_total"],
        dtype={"customer_id": "string", "invoice_no": "string"},
    )
    metrics = json.loads((PROCESSED_DATA_DIR / "pipeline_metrics.json").read_text(encoding="utf-8"))

    fact["year_month"] = pd.to_datetime(fact["invoice_day"]).dt.to_period("M").astype(str)
    monthly = (
        fact.groupby("year_month", as_index=False)
        .agg(
            revenue=("line_total", "sum"),
            orders=("invoice_no", "nunique"),
            customers=("customer_id", "nunique"),
        )
        .sort_values("year_month")
    )
    monthly["revenue"] = monthly["revenue"].round(2)

    customers_compact = [
        {
            "id": str(r.CustomerID),
            "country": str(r.PrimaryCountry),
            "r_days": int(r.Recency),
            "freq": int(r.Frequency),
            "mon": float(round(r.Monetary, 2)),
            "ref_amt": float(round(r.RefundAmount, 2)),
            "net": float(round(r.NetMonetary, 2)),
            "r": int(r.R_Score),
            "f": int(r.F_Score),
            "m": int(r.M_Score),
            "seg": str(r.Segment),
            "one_time": bool(r.IsOneTimeBuyer),
        }
        for r in rfm.itertuples(index=False)
    ]

    payload = {
        "metrics": metrics,
        "summary": summary.to_dict(orient="records"),
        "quality": quality.to_dict(orient="records"),
        "edge_cases": edge_cases.to_dict(orient="records"),
        "monthly": monthly.to_dict(orient="records"),
        "customers": customers_compact,
    }

    out_js = DASHBOARD_DIR / "dashboard_data.js"
    out_js.write_text("window.RFM_DATA = " + json.dumps(payload, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"Exported {out_js} ({out_js.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
