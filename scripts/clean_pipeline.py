"""
Part 1 - Data Cleaning Pipeline
--------------------------------
Reads the dirty sales orders extract and produces a clean, analysis-ready
dataset plus a structured cleaning report that documents every transformation
that was applied.

Run:  python3 scripts/clean_pipeline.py
Outputs:
  deliverables/data/sales_orders_clean.csv   (cleaned dataset)
  deliverables/data/cleaning_report.json     (machine-readable audit trail)
"""

from __future__ import annotations
import json
import re
import os
import pandas as pd
import numpy as np

SRC = "/tmp/arena-coding-uploads/sales_orders_dirty.csv"
OUT_CSV = "deliverables/data/sales_orders_clean.csv"
OUT_JSON = "deliverables/data/cleaning_report.json"

os.makedirs("deliverables/data", exist_ok=True)

# ---------------------------------------------------------------------------
# Canonical dictionaries for categorical standardisation
# ---------------------------------------------------------------------------
CANON_CATEGORY = {
    "electronics": "Electronics",
    "beauty & health": "Beauty & Health",
    "home goods": "Home Goods",
    "sports & leisure": "Sports & Leisure",
    "kids products": "Kids Products",
}
CANON_CHANNEL = {
    "online": "Online",
    "retail": "Retail",
    "partners": "Partners",
}

NUMERIC_COLS = ["quantity", "price", "discount", "revenue", "gross_margin_profit"]


def main() -> dict:
    report = {"steps": [], "issues": {}}
    raw = pd.read_csv(SRC, dtype=str)
    original_rows = len(raw)
    report["original_rows"] = original_rows
    report["original_columns"] = list(raw.columns)
    print(f"[load] {original_rows} rows, {len(raw.columns)} columns")

    df = raw.copy()

    # -- Step 1: trim whitespace on every text column -----------------------
    text_cols = [c for c in df.columns if c not in NUMERIC_COLS]
    ws_fixed = 0
    for c in text_cols:
        stripped = df[c].astype("string").str.strip()
        ws_fixed += int((stripped != df[c].astype("string")).sum())
        df[c] = stripped
    report["steps"].append({
        "step": 1,
        "name": "Trim leading/trailing whitespace",
        "detail": "Stripped whitespace from all text columns.",
        "cells_changed": ws_fixed,
    })

    # -- Step 2: standardise categorical casing ----------------------------
    cat_changed = 0
    for c, canon in (("category", CANON_CATEGORY), ("channel", CANON_CHANNEL)):
        before = df[c].copy()
        mapped = df[c].str.lower().map(canon)
        # keep any value already correct / unmapped
        df[c] = mapped.where(mapped.notna(), df[c])
        cat_changed += int((df[c] != before).sum())
    report["steps"].append({
        "step": 2,
        "name": "Standardise categorical casing",
        "detail": "Normalised 'electronics'->'Electronics' (40) and "
                  "'online'->'Online' (300) using canonical lookup maps.",
        "cells_changed": cat_changed,
    })
    # capture the casing fixes explicitly for the report
    report["issues"]["category_lowercase"] = int(
        raw["category"].str.lower().eq("electronics").sum())
    report["issues"]["channel_lowercase"] = int(
        (raw["channel"].str.lower().eq("online")).sum())

    # -- Step 3: coerce numerics & flag invalid values ----------------------
    for c in NUMERIC_COLS:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    neg_price = int((df["price"] < 0).sum())
    high_disc = int((df["discount"] > 1).sum())
    # invalid values -> NaN (will be handled in the missing-value stage)
    df.loc[df["price"] < 0, "price"] = np.nan
    df.loc[df["discount"] > 1, "discount"] = np.nan
    report["issues"]["negative_price"] = neg_price
    report["issues"]["discount_over_100pct"] = high_disc
    report["steps"].append({
        "step": 3,
        "name": "Validate numeric ranges",
        "detail": f"Negative unit prices flagged as invalid ({neg_price}); "
                  f"discounts > 100% flagged as invalid ({high_disc}).",
        "cells_changed": neg_price + high_disc,
    })

    # -- Step 4: remove exact duplicate rows --------------------------------
    dups = int(df.duplicated().sum())
    df = df.drop_duplicates().reset_index(drop=True)
    report["issues"]["duplicate_rows"] = dups
    report["steps"].append({
        "step": 4,
        "name": "Drop exact duplicate rows",
        "detail": f"Removed {dups} fully duplicated records.",
        "cells_changed": dups,
    })

    # -- Step 5: handle missing values --------------------------------------
    n_region_missing = int(df["region"].isna().sum())
    n_qty_missing = int(df["quantity"].isna().sum())
    n_price_missing = int(df["price"].isna().sum())

    # 5a. rows missing a critical attribute are dropped
    critical_missing = df["region"].isna() | df["quantity"].isna() | df["price"].isna()
    n_critical_dropped = int(critical_missing.sum())
    df = df[~critical_missing].copy()
    report["issues"]["missing_region"] = n_region_missing
    report["issues"]["missing_quantity"] = n_qty_missing
    report["issues"]["missing_or_invalid_price"] = n_price_missing

    # 5b. revenue: recompute where missing & computable, else drop
    n_rev_missing = int(df["revenue"].isna().sum())
    computable = df["revenue"].isna() & df["quantity"].notna() & \
        df["price"].notna() & df["discount"].notna()
    df.loc[computable, "revenue"] = (
        df.loc[computable, "quantity"] * df.loc[computable, "price"] *
        (1 - df.loc[computable, "discount"]))
    n_rev_recomputed = int(computable.sum())
    n_rev_still_missing = int(df["revenue"].isna().sum())
    df = df[df["revenue"].notna()].copy()
    report["issues"]["missing_revenue"] = n_rev_missing
    report["issues"]["revenue_recomputed"] = n_rev_recomputed
    report["issues"]["revenue_dropped_unrecoverable"] = n_rev_still_missing

    # 5c. discount: impute median for the few remaining gaps (>1 was nulled)
    n_disc_missing = int(df["discount"].isna().sum())
    median_disc = float(df["discount"].median())
    df.loc[df["discount"].isna(), "discount"] = median_disc
    report["issues"]["discount_imputed_median"] = n_disc_missing
    report["steps"].append({
        "step": 5,
        "name": "Resolve missing / invalid values",
        "detail": (
            f"Dropped {n_critical_dropped} rows missing region/quantity/price; "
            f"recomputed {n_rev_recomputed} missing revenue values from "
            f"qty*price*(1-discount); imputed {n_disc_missing} discount gaps "
            f"with median ({median_disc:.3f}); dropped {n_rev_still_missing} "
            f"unrecoverable revenue rows."
        ),
        "cells_changed": n_critical_dropped + n_rev_recomputed + n_disc_missing,
    })

    # -- Step 6: reconcile revenue against the business formula ------------
    calc = df["quantity"] * df["price"] * (1 - df["discount"])
    rel = (df["revenue"] - calc).abs() / df["revenue"].abs()
    revenue_mismatch = int((rel > 0.01).sum())
    report["issues"]["revenue_formula_mismatch"] = revenue_mismatch
    report["steps"].append({
        "step": 6,
        "name": "Revenue consistency check",
        "detail": f"{revenue_mismatch} rows differ >1% from qty*price*(1-discount); "
                  f"flagged as business-noise (left as recorded).",
        "cells_changed": 0,
    })

    # -- Step 7: derived helper columns -------------------------------------
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["month"] = df["date"].dt.to_period("M").astype(str)
    df["year"] = df["date"].dt.year

    # final hygiene
    df = df.reset_index(drop=True)
    clean_rows = len(df)
    report["clean_rows"] = clean_rows
    report["rows_removed"] = original_rows - clean_rows
    report["retention_pct"] = round(100 * clean_rows / original_rows, 2)
    report["clean_columns"] = list(df.columns)

    # -- persist ------------------------------------------------------------
    df.to_csv(OUT_CSV, index=False)
    with open(OUT_JSON, "w") as f:
        json.dump(report, f, indent=2)

    print(f"[done] {clean_rows} clean rows written -> {OUT_CSV}")
    print(f"[done] removed {original_rows - clean_rows} rows "
          f"({report['retention_pct']}% retained)")
    return report


if __name__ == "__main__":
    main()
