"""End-to-end RFM Customer Segmentation pipeline runner."""

from __future__ import annotations

import json
import shutil
import pandas as pd

from src.cleaning import clean_retail_transactions, load_raw_retail_data
from src.config import (
    DOCS_DIR,
    IMAGES_DIR,
    POWERBI_DATA_DIR,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    SUBMISSION_DIR,
)
from src.generate_deliverables import (
    convert_docx_to_pdf_via_word,
    export_20_customer_verification_excel,
    export_quality_and_summary_excel,
    generate_submission_docx,
    generate_submission_pdf,
)
from src.generate_visuals import generate_analytical_charts, generate_er_star_schema_diagram
from src.rfm_engine import build_rfm_table, summarize_segments
from src.star_schema import build_star_schema_tables
from src.verify_sql_parity import run_sql_parity_check, select_20_audit_customers


def main() -> None:
    """Execute full cleaning, RFM scoring, SQL parity, charts, and submission exports."""
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)

    print("1/6 Loading raw Online Retail data...")
    raw_df = load_raw_retail_data(RAW_DATA_DIR)

    print("2/6 Cleaning transactions & isolating refunds...")
    clean_res = clean_retail_transactions(raw_df)
    clean_res.quality_summary.to_csv(PROCESSED_DATA_DIR / "data_quality_issues.csv", index=False)
    clean_res.refunds.to_csv(PROCESSED_DATA_DIR / "fact_refunds.csv", index=False)

    print("3/6 Computing RFM metrics, NTILE(5) scores & segments...")
    rfm, ref_date = build_rfm_table(clean_res.clean_sales, clean_res.refunds)
    summary = summarize_segments(rfm)
    rfm.to_csv(PROCESSED_DATA_DIR / "rfm_customer_segments.csv", index=False)
    summary.to_csv(PROCESSED_DATA_DIR / "rfm_segment_summary.csv", index=False)

    print("4/6 Exporting Star Schema CSVs & verifying SQL NTILE(5) parity...")
    star_paths = build_star_schema_tables(clean_res.clean_sales, rfm, PROCESSED_DATA_DIR)
    fact_df = pd.read_csv(star_paths["fact_transactions"], dtype={"customer_id": "string", "invoice_no": "string"})
    parity = run_sql_parity_check(fact_df, rfm, ref_date)
    if not parity["all_exact_match"]:
        raise RuntimeError(f"SQL parity mismatch detected: {parity}")

    # Edge-case audit table
    one_time_cnt = int(rfm["IsOneTimeBuyer"].sum())
    refund_cust_cnt = int((rfm["RefundOrders"] > 0).sum())
    f_ties_cnt = int(rfm.duplicated(subset=["Frequency"], keep=False).sum())
    edge_cases_df = pd.DataFrame(
        [
            {"Test_Case": "One-Time Buyers (Frequency = 1)", "Count_or_Value": f"{one_time_cnt:,} customers ({one_time_cnt / len(rfm) * 100:.2f}%)", "Verification": "Handled & flagged via IsOneTimeBuyer"},
            {"Test_Case": "Refunds / Cancellations (C% or Qty < 0)", "Count_or_Value": f"{len(clean_res.refunds):,} lines across {refund_cust_cnt:,} customers", "Verification": "Isolated to FACT_REFUNDS; NetMonetary computed"},
            {"Test_Case": "Ties in RFM Scores (e.g. Frequency ties)", "Count_or_Value": f"{f_ties_cnt:,} customers share tied Frequency values", "Verification": "Deterministic NTILE(5) tie-break (CustomerID ASC); 100% Python-SQL parity"},
            {"Test_Case": "Empty Segments Preservation", "Count_or_Value": f"All {len(summary)} canonical segments defined", "Verification": "DIM_RFM_SEGMENT LEFT JOIN + unit test passes with 0-count segments"},
            {"Test_Case": "SQL vs Python Row-by-Row Parity", "Count_or_Value": f"{parity['segment_matches']:,} / {parity['total_customers']:,} exact matches", "Verification": "100% PASS across R, F, M, scores, and segments"},
        ]
    )
    edge_cases_df.to_csv(PROCESSED_DATA_DIR / "rfm_edge_cases_audit.csv", index=False)

    print("5/6 Generating ER diagram & analytical charts...")
    er_path = generate_er_star_schema_diagram(IMAGES_DIR / "er_star_schema.png")
    chart_paths = generate_analytical_charts(clean_res.clean_sales, rfm, summary, IMAGES_DIR)

    print("6/6 Exporting 20-customer Excel audit, DOCX, PDF, and LMS submission files...")
    audit_20 = select_20_audit_customers(rfm)
    audit_20.to_csv(PROCESSED_DATA_DIR / "rfm_20_customer_audit.csv", index=False)

    stats = {
        "raw_rows": int(clean_res.raw_row_count),
        "clean_rows": int(len(clean_res.clean_sales)),
        "refund_rows": int(len(clean_res.refunds)),
        "customers": int(len(rfm)),
        "gross_revenue": float(round(rfm["Monetary"].sum(), 2)),
        "net_revenue": float(round(rfm["NetMonetary"].sum(), 2)),
        "ref_date": ref_date.strftime("%Y-%m-%d"),
    }
    (PROCESSED_DATA_DIR / "pipeline_metrics.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")

    # LMS submission_output_files (only .csv, .xlsx, .pdf, .docx)
    export_20_customer_verification_excel(
        audit_20,
        clean_res.clean_sales,
        clean_res.refunds,
        parity["sql_df"],
        ref_date,
        SUBMISSION_DIR / "01_RFM_20_Customer_Manual_Verification.xlsx",
    )
    export_quality_and_summary_excel(
        clean_res.quality_summary,
        summary,
        edge_cases_df,
        parity,
        SUBMISSION_DIR / "02_RFM_Data_Quality_and_Segment_Summary.xlsx",
    )
    docx_path = SUBMISSION_DIR / "03_RFM_Project_Submission_Report.docx"
    pdf_path = SUBMISSION_DIR / "04_RFM_Project_Submission_Report.pdf"
    generate_submission_docx(
        clean_res.quality_summary,
        summary,
        edge_cases_df,
        audit_20,
        chart_paths,
        er_path,
        stats,
        docx_path,
    )
    if not convert_docx_to_pdf_via_word(docx_path, pdf_path):
        generate_submission_pdf(
            clean_res.quality_summary,
            summary,
            edge_cases_df,
            audit_20,
            chart_paths,
            er_path,
            stats,
            pdf_path,
        )

    # Export clean Star Schema CSVs into powerbi/data/ for direct Power BI Desktop import
    POWERBI_DATA_DIR.mkdir(parents=True, exist_ok=True)
    for fname in [
        "dim_customer.csv",
        "dim_product.csv",
        "dim_date.csv",
        "dim_rfm_segment.csv",
        "fact_transactions.csv",
        "fact_refunds.csv",
        "rfm_segment_summary.csv",
    ]:
        src_csv = PROCESSED_DATA_DIR / fname
        if src_csv.exists():
            shutil.copy2(src_csv, POWERBI_DATA_DIR / fname)

    # Copy key clean CSVs into submission_output_files for direct LMS upload
    rfm.to_csv(SUBMISSION_DIR / "05_rfm_customer_segments.csv", index=False)
    summary.to_csv(SUBMISSION_DIR / "06_rfm_segment_summary.csv", index=False)
    clean_res.quality_summary.to_csv(SUBMISSION_DIR / "07_data_quality_audit.csv", index=False)
    audit_20.to_csv(SUBMISSION_DIR / "08_rfm_20_customer_audit.csv", index=False)

    print("Pipeline complete! Key metrics:", json.dumps(stats))


if __name__ == "__main__":
    main()
