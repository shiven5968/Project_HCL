"""Configuration constants, paths, and segment definitions for RFM segmentation."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
DOCS_DIR = PROJECT_ROOT / "docs"
IMAGES_DIR = DOCS_DIR / "images"
SQL_DIR = PROJECT_ROOT / "sql"
DASHBOARD_DIR = PROJECT_ROOT / "dashboard"
POWERBI_DIR = PROJECT_ROOT / "powerbi"
POWERBI_DATA_DIR = POWERBI_DIR / "data"
SUBMISSION_DIR = PROJECT_ROOT / "submission_output_files"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"

RAW_XLSX_NAME = "Online Retail.xlsx"
RAW_CSV_NAME = "online_retail.csv"

CANONICAL_SEGMENTS = [
    {
        "segment_id": 1,
        "segment_name": "Champions",
        "priority": 1,
        "rule_description": "R >= 4 AND F >= 4 AND M >= 4",
        "recommended_action": "Reward with VIP tiers, early product access, and referral incentives.",
    },
    {
        "segment_id": 2,
        "segment_name": "Loyal Customers",
        "priority": 2,
        "rule_description": "R >= 3 AND F >= 3 (excluding Champions)",
        "recommended_action": "Upsell higher-margin bundles and enroll in loyalty points programs.",
    },
    {
        "segment_id": 3,
        "segment_name": "Potential Loyalists",
        "priority": 3,
        "rule_description": "R >= 3 AND F <= 2",
        "recommended_action": "Send onboarding sequences, second-purchase coupons, and product recommendations.",
    },
    {
        "segment_id": 4,
        "segment_name": "At Risk",
        "priority": 4,
        "rule_description": "R <= 2 AND F >= 3",
        "recommended_action": "Trigger win-back campaigns with personalized discounts and feedback surveys.",
    },
    {
        "segment_id": 5,
        "segment_name": "Hibernating",
        "priority": 5,
        "rule_description": "R = 2 AND F <= 2",
        "recommended_action": "Re-engage with seasonal offers and curated bestsellers.",
    },
    {
        "segment_id": 6,
        "segment_name": "Lost",
        "priority": 6,
        "rule_description": "R = 1 AND F <= 2",
        "recommended_action": "Run low-cost automated reactivation or suppress from high-cost mailers.",
    },
]

SEGMENT_ORDER = [seg["segment_name"] for seg in CANONICAL_SEGMENTS]
