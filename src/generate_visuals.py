"""Generate ER/Star Schema diagram, analytical charts, and interactive HTML preview."""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pandas as pd
import seaborn as sns


sns.set_theme(style="whitegrid", palette="muted")
SEGMENT_COLORS = {
    "Champions": "#1B4332",
    "Loyal Customers": "#2D6A4F",
    "Potential Loyalists": "#40916C",
    "At Risk": "#E76F51",
    "Hibernating": "#F4A261",
    "Lost": "#6C757D",
}


def generate_er_star_schema_diagram(output_path: Path) -> Path:
    """Render a clean Star Schema ER diagram showing PKs, FKs, and relationships."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(14, 8.5), dpi=200)
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8.5)
    ax.axis("off")

    fig.patch.set_facecolor("#F8FAFC")
    ax.text(
        7.0,
        8.1,
        "Star Schema Architecture — Online Retail RFM Segmentation",
        ha="center",
        va="center",
        fontsize=15,
        fontweight="bold",
        color="#0F172A",
    )
    ax.text(
        7.0,
        7.75,
        "Oracle SQL Data Warehouse Model (FACT_TRANSACTIONS + 4 Dimensions + FACT_REFUNDS)",
        ha="center",
        va="center",
        fontsize=10,
        color="#475569",
    )

    def draw_table(x: float, y: float, w: float, h: float, title: str, fields: list[str], header_color: str) -> None:
        box = FancyBboxPatch(
            (x, y),
            w,
            h,
            boxstyle="round,pad=0.05,rounding_size=0.12",
            linewidth=1.5,
            edgecolor="#334155",
            facecolor="#FFFFFF",
        )
        ax.add_patch(box)
        header = FancyBboxPatch(
            (x, y + h - 0.45),
            w,
            0.45,
            boxstyle="round,pad=0.05,rounding_size=0.12",
            linewidth=1.2,
            edgecolor="#334155",
            facecolor=header_color,
        )
        ax.add_patch(header)
        ax.text(x + w / 2, y + h - 0.22, title, ha="center", va="center", fontsize=10, fontweight="bold", color="#FFFFFF")
        for idx, line in enumerate(fields):
            ax.text(x + 0.14, y + h - 0.72 - idx * 0.28, line, ha="left", va="center", fontsize=8.5, family="monospace", color="#1E293B")

    # Central Fact Table
    draw_table(
        4.8,
        2.7,
        4.4,
        3.9,
        "FACT_TRANSACTIONS (Fact)",
        [
            "PK  transaction_id   NUMBER(12)",
            "    invoice_no       VARCHAR2(20)",
            "FK  customer_id      VARCHAR2(20)",
            "FK  stock_code       VARCHAR2(30)",
            "FK  date_key         NUMBER(8)",
            "    invoice_day      DATE",
            "    invoice_ts       TIMESTAMP",
            "    quantity         NUMBER(10) > 0",
            "    unit_price       NUMBER(12,4) > 0",
            "    line_total       NUMBER(14,2)",
            "    country          VARCHAR2(80)",
        ],
        header_color="#1D4ED8",
    )

    # Top-Left: DIM_CUSTOMER
    draw_table(
        0.4,
        4.1,
        3.6,
        3.2,
        "DIM_CUSTOMER (Dimension)",
        [
            "PK  customer_id         VARCHAR2(20)",
            "FK  segment_id          NUMBER(2)",
            "    primary_country     VARCHAR2(80)",
            "    recency_days        NUMBER(6)",
            "    frequency_orders    NUMBER(8)",
            "    monetary_total      NUMBER(14,2)",
            "    net_monetary        NUMBER(14,2)",
            "    r_score / f / m     NUMBER(1)",
            "    segment_name        VARCHAR2(40)",
        ],
        header_color="#0F766E",
    )

    # Bottom-Left: DIM_RFM_SEGMENT
    draw_table(
        0.4,
        0.6,
        3.6,
        2.3,
        "DIM_RFM_SEGMENT (Lookup)",
        [
            "PK  segment_id          NUMBER(2)",
            "    segment_name        VARCHAR2(40)",
            "    priority_order      NUMBER(2)",
            "    rule_description    VARCHAR2(150)",
            "    recommended_action  VARCHAR2(300)",
        ],
        header_color="#047857",
    )

    # Top-Right: DIM_PRODUCT
    draw_table(
        10.0,
        4.8,
        3.6,
        2.1,
        "DIM_PRODUCT (Dimension)",
        [
            "PK  stock_code           VARCHAR2(30)",
            "    product_description  VARCHAR2(255)",
        ],
        header_color="#0F766E",
    )

    # Middle-Right: DIM_DATE
    draw_table(
        10.0,
        1.7,
        3.6,
        2.6,
        "DIM_DATE (Dimension)",
        [
            "PK  date_key      NUMBER(8)",
            "    full_date     DATE",
            "    year_num      NUMBER(4)",
            "    quarter_num   NUMBER(1)",
            "    month_num     NUMBER(2)",
            "    year_month    VARCHAR2(7)",
            "    is_weekend    NUMBER(1)",
        ],
        header_color="#0F766E",
    )

    # Bottom-Center: FACT_REFUNDS
    draw_table(
        4.8,
        0.4,
        4.4,
        1.8,
        "FACT_REFUNDS (Audit Fact)",
        [
            "PK  refund_id      NUMBER(12)",
            "    invoice_no     VARCHAR2(20) [C%]",
            "    customer_id    VARCHAR2(20)",
            "    refund_total   NUMBER(14,2)",
        ],
        header_color="#B45309",
    )

    # Relationship connectors with cardinality labels
    arrow_kw = dict(arrowstyle="-|>", color="#475569", lw=1.6, mutation_scale=13)
    ax.annotate("", xy=(4.05, 5.4), xytext=(4.75, 5.1), arrowprops=arrow_kw)
    ax.text(4.4, 5.45, "N : 1", fontsize=8.5, fontweight="bold", color="#334155", ha="center")

    ax.annotate("", xy=(2.2, 3.0), xytext=(2.2, 4.05), arrowprops=arrow_kw)
    ax.text(2.55, 3.5, "N : 1", fontsize=8.5, fontweight="bold", color="#334155")

    ax.annotate("", xy=(9.95, 5.6), xytext=(9.25, 5.1), arrowprops=arrow_kw)
    ax.text(9.6, 5.55, "N : 1", fontsize=8.5, fontweight="bold", color="#334155", ha="center")

    ax.annotate("", xy=(9.95, 3.2), xytext=(9.25, 4.0), arrowprops=arrow_kw)
    ax.text(9.6, 3.8, "N : 1", fontsize=8.5, fontweight="bold", color="#334155", ha="center")

    ax.annotate("", xy=(4.75, 1.3), xytext=(4.05, 4.4), arrowprops=dict(arrowstyle="-|>", color="#B45309", lw=1.3, ls="--", mutation_scale=12))
    ax.text(4.15, 2.55, "Audit", fontsize=8, color="#B45309", fontweight="bold")

    fig.tight_layout()
    fig.savefig(output_path, bbox_inches="tight", dpi=200)
    plt.close(fig)
    return output_path


def generate_analytical_charts(
    clean_sales: pd.DataFrame,
    rfm: pd.DataFrame,
    summary: pd.DataFrame,
    images_dir: Path,
) -> dict[str, Path]:
    """Generate 4 high-resolution analytical charts for reports and README."""
    images_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    # 1. Segment Customer Count vs Revenue Share (Side-by-Side)
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), dpi=180)
    ordered = summary.copy()
    colors = [SEGMENT_COLORS.get(s, "#475569") for s in ordered["Segment"]]

    axes[0].barh(ordered["Segment"], ordered["CustomerCount"], color=colors)
    axes[0].invert_yaxis()
    axes[0].set_title("Customer Count by RFM Segment", fontsize=12, fontweight="bold")
    axes[0].set_xlabel("Active Customers")
    for idx, (cnt, pct) in enumerate(zip(ordered["CustomerCount"], ordered["CustomerSharePct"])):
        axes[0].text(cnt + 15, idx, f"{cnt:,} ({pct:.1f}%)", va="center", fontsize=8.5)
    axes[0].set_xlim(0, max(ordered["CustomerCount"].max() * 1.25, 10))

    axes[1].barh(ordered["Segment"], ordered["TotalRevenue"] / 1e6, color=colors)
    axes[1].invert_yaxis()
    axes[1].set_title("Total Gross Revenue (£ Millions) by Segment", fontsize=12, fontweight="bold")
    axes[1].set_xlabel("Revenue (£ Millions)")
    for idx, (rev, pct) in enumerate(zip(ordered["TotalRevenue"], ordered["RevenueSharePct"])):
        axes[1].text((rev / 1e6) + 0.08, idx, f"£{rev / 1e6:.2f}M ({pct:.1f}%)", va="center", fontsize=8.5)
    axes[1].set_xlim(0, max((ordered["TotalRevenue"].max() / 1e6) * 1.32, 1))

    fig.suptitle("RFM Segment Size vs. Revenue Contribution", fontsize=14, fontweight="bold", y=1.02)
    fig.tight_layout()
    p1 = images_dir / "rfm_segment_distribution.png"
    fig.savefig(p1, bbox_inches="tight", dpi=180)
    plt.close(fig)
    paths["segment_distribution"] = p1

    # 2. R-Score x F-Score Heatmap (Average Monetary & Customer Count)
    pivot_cnt = rfm.pivot_table(index="R_Score", columns="F_Score", values="CustomerID", aggfunc="count", fill_value=0)
    pivot_rev = rfm.pivot_table(index="R_Score", columns="F_Score", values="Monetary", aggfunc="mean", fill_value=0)
    pivot_cnt = pivot_cnt.sort_index(ascending=False)
    pivot_rev = pivot_rev.sort_index(ascending=False)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5), dpi=180)
    sns.heatmap(pivot_cnt, annot=True, fmt="d", cmap="YlGnBu", ax=axes[0], cbar_kws={"label": "Customers"})
    axes[0].set_title("Customer Density Matrix (R_Score vs F_Score)", fontsize=12, fontweight="bold")
    axes[0].set_xlabel("Frequency Score (1 = Low, 5 = High)")
    axes[0].set_ylabel("Recency Score (5 = Recent, 1 = Old)")

    sns.heatmap(pivot_rev, annot=True, fmt=".0f", cmap="YlOrRd", ax=axes[1], cbar_kws={"label": "Avg Spend (£)"})
    axes[1].set_title("Average Customer Spend (£) by R & F Score", fontsize=12, fontweight="bold")
    axes[1].set_xlabel("Frequency Score (1 = Low, 5 = High)")
    axes[1].set_ylabel("Recency Score (5 = Recent, 1 = Old)")

    fig.tight_layout()
    p2 = images_dir / "rfm_recency_frequency_matrix.png"
    fig.savefig(p2, bbox_inches="tight", dpi=180)
    plt.close(fig)
    paths["rf_matrix"] = p2

    # 3. Monthly Gross Revenue & Active Customers Trend
    sales = clean_sales.copy()
    sales["YearMonth"] = pd.to_datetime(sales["InvoiceDay"]).dt.to_period("M").astype(str)
    monthly = (
        sales.groupby("YearMonth", as_index=False)
        .agg(Revenue=("LineTotal", "sum"), ActiveCustomers=("CustomerID", "nunique"))
        .sort_values("YearMonth")
    )

    fig, ax1 = plt.subplots(figsize=(12, 4.8), dpi=180)
    ax1.bar(monthly["YearMonth"], monthly["Revenue"] / 1e3, color="#2D6A4F", alpha=0.85, label="Monthly Revenue (£K)")
    ax1.set_ylabel("Revenue (£ Thousands)", color="#1B4332", fontweight="bold")
    ax1.tick_params(axis="x", rotation=35)
    ax1.set_title("Monthly Sales Revenue & Active Customer Trend", fontsize=13, fontweight="bold")

    ax2 = ax1.twinx()
    ax2.plot(monthly["YearMonth"], monthly["ActiveCustomers"], color="#E76F51", marker="o", linewidth=2.2, label="Active Customers")
    ax2.set_ylabel("Active Customers", color="#E76F51", fontweight="bold")
    ax2.grid(False)

    fig.tight_layout()
    p3 = images_dir / "monthly_revenue_trend.png"
    fig.savefig(p3, bbox_inches="tight", dpi=180)
    plt.close(fig)
    paths["monthly_trend"] = p3

    # 4. Top 10 Countries by Revenue (excluding or highlighting UK)
    country_agg = (
        rfm.groupby("PrimaryCountry", as_index=False)
        .agg(TotalRevenue=("Monetary", "sum"), Customers=("CustomerID", "count"))
        .sort_values("TotalRevenue", ascending=False)
        .head(10)
    )
    fig, ax = plt.subplots(figsize=(11, 4.8), dpi=180)
    bars = ax.barh(country_agg["PrimaryCountry"], country_agg["TotalRevenue"] / 1e3, color="#1D4ED8", alpha=0.85)
    ax.invert_yaxis()
    ax.set_title("Top 10 Countries by Total Gross Revenue (£ Thousands)", fontsize=12, fontweight="bold")
    ax.set_xlabel("Gross Revenue (£ Thousands)")
    for bar, (_, row) in zip(bars, country_agg.iterrows()):
        ax.text(
            bar.get_width() + 80,
            bar.get_y() + bar.get_height() / 2,
            f"£{row['TotalRevenue']/1e3:,.1f}K ({row['Customers']:,} cust.)",
            va="center",
            fontsize=8.5,
        )
    ax.set_xlim(0, max((country_agg["TotalRevenue"].max() / 1e3) * 1.28, 10))
    fig.tight_layout()
    p4 = images_dir / "top_countries_revenue.png"
    fig.savefig(p4, bbox_inches="tight", dpi=180)
    plt.close(fig)
    paths["top_countries"] = p4

    return paths
