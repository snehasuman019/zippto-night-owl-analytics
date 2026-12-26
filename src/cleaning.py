"""
Zippto Night Owl - Reproducible Data Cleaning Pipeline (Phase 2)

Reads raw CSV/JSON files from data/raw/, applies documented cleaning steps,
validates all invariants with assertions, writes a clean SQLite database
(data/processed/zippto.db), and exports an audit log (outputs/cleaning_audit.json).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict, Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

DATASET_START = pd.Timestamp("2026-08-03 00:00:00")
LAUNCH_DATE = pd.Timestamp("2026-09-28 00:00:00")


def normalize_city(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.strip().str.lower()
    mapped = cleaned.map(CITY_MAP)
    unmapped = cleaned[mapped.isna()].unique().tolist()
    assert len(unmapped) == 0, f"Unmapped city spellings found: {unmapped}"
    return mapped


def assign_hour_band(hour: pd.Series) -> pd.Series:
    conditions = [
        (hour >= 0) & (hour < 4),
        (hour >= 4) & (hour < 6),
        (hour >= 6) & (hour < 12),
        (hour >= 12) & (hour < 18),
        (hour >= 18) & (hour < 22),
        (hour >= 22) & (hour <= 23),
    ]
    labels = [
        "00:00-03:59 (Night)",
        "04:00-05:59 (Early Morning)",
        "06:00-11:59 (Morning)",
        "12:00-17:59 (Afternoon)",
        "18:00-21:59 (Evening Peak)",
        "22:00-23:59 (Late Evening)",
    ]
    return pd.Series(np.select(conditions, labels, default="Unknown"), index=hour.index)


def run_cleaning() -> Dict[str, Any]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    # Load raw data
    orders_raw = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)
    customers = pd.read_csv(RAW_DIR / "customers.csv", low_memory=False)
    stores = pd.read_csv(RAW_DIR / "stores.csv", low_memory=False)
    riders = pd.read_csv(RAW_DIR / "riders.csv", low_memory=False)
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv", low_memory=False)
    cost_rider = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv", low_memory=False)
    with open(RAW_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    raw_rows = len(orders_raw)
    raw_utc_rows = int((orders_raw["source_system"] == "legacy_pos").sum())
    raw_ends_with_z = int(orders_raw["created_at"].astype(str).str.endswith("Z").sum())
    assert raw_utc_rows == raw_ends_with_z, (
        f"Mismatch between legacy_pos ({raw_utc_rows}) and Z-suffix timestamps ({raw_ends_with_z})"
    )

    raw_exact_dupes = int(orders_raw.duplicated(keep="first").sum())
    raw_order_id_dupes = int(orders_raw.duplicated(subset=["order_id"], keep="first").sum())
    raw_nonref_dupes = int(orders_raw[orders_raw["status"] != "REFUNDED"].duplicated(subset=["order_id"], keep="first").sum())
    raw_ref_dupes = int(orders_raw[orders_raw["status"] == "REFUNDED"].duplicated(subset=["order_id"], keep="first").sum())
    raw_test_rows = int(orders_raw["is_test"].sum())
    raw_test_dupes = int(orders_raw[orders_raw["is_test"]].duplicated(subset=["order_id"], keep="first").sum())
    raw_refund_rows = int((orders_raw["status"] == "REFUNDED").sum())
    raw_cancelled_rows = int((orders_raw["status"] == "CANCELLED").sum())
    raw_delivered_rows = int((orders_raw["status"] == "DELIVERED").sum())
    raw_city_counts = {str(k): int(v) for k, v in orders_raw["city"].value_counts().items()}

    audit_steps = []

    df = orders_raw.copy()

    # Step 1: Standardize city spellings
    rows_before = len(df)
    raw_non_canonical = int((df["city"] != normalize_city(df["city"])).sum())
    df["city_raw"] = df["city"]
    df["city"] = normalize_city(df["city"])
    audit_steps.append({
        "step": "1_city_standardization",
        "issue": "Inconsistent city spellings, aliases, casing, and trailing spaces (13 raw values -> 4 canonical).",
        "method": "Trim whitespace, lowercase, map aliases via CITY_MAP (BLR/Bangalore->Bengaluru, Bombay->Mumbai, Gurgaon->Gurugram, Hyd->Hyderabad).",
        "rows_before": rows_before,
        "rows_affected": raw_non_canonical,
        "rows_after": len(df),
    })

    # Step 2: Convert mixed UTC / IST timestamps to IST
    rows_before = len(df)
    ist_ts = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    utc_mask = df["source_system"] == "legacy_pos"
    ist_ts.loc[utc_mask] = (
        pd.to_datetime(df.loc[utc_mask, "created_at"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    ist_ts.loc[~utc_mask] = pd.to_datetime(df.loc[~utc_mask, "created_at"])
    assert ist_ts.isna().sum() == 0, "Null timestamps after IST conversion"
    df["created_at_ist"] = ist_ts
    df["is_utc_raw"] = utc_mask.astype(int)
    df["order_date_ist"] = df["created_at_ist"].dt.strftime("%Y-%m-%d")
    df["hour_ist"] = df["created_at_ist"].dt.hour.astype(int)
    df["is_night"] = (df["hour_ist"] < 4).astype(int)
    df["day_or_night"] = np.where(df["is_night"] == 1, "Night", "Day")
    df["hour_band"] = assign_hour_band(df["hour_ist"])
    days_since_start = (df["created_at_ist"] - DATASET_START).dt.days
    df["week_num"] = (days_since_start // 7) + 1
    df["is_since_launch"] = (df["created_at_ist"] >= LAUNCH_DATE).astype(int)
    audit_steps.append({
        "step": "2_timestamp_ist_conversion",
        "issue": "Mixed timezones: legacy_pos records are UTC (ISO-8601 'Z'), app records are naive IST.",
        "method": "Parse legacy_pos as UTC, convert to Asia/Kolkata (+05:30), strip tzinfo; parse app as naive IST.",
        "rows_before": rows_before,
        "rows_affected": int(utc_mask.sum()),
        "rows_after": len(df),
    })

    # Step 3: Deduplicate on order_id (keep app over legacy_pos deterministically)
    rows_before = len(df)
    df["_source_prio"] = np.where(df["source_system"] == "app", 0, 1)
    df = df.sort_values(["order_id", "_source_prio", "created_at_ist"]).reset_index(drop=True)
    # Verify duplicate rows share identical financial fields before deduplicating
    dup_groups = df[df.duplicated(subset=["order_id"], keep=False)]
    gmv_diff_pairs = (dup_groups.groupby("order_id")["gmv"].nunique() > 1).sum()
    assert gmv_diff_pairs == 0, f"Found {gmv_diff_pairs} duplicate order_id pairs with differing GMV!"
    df = df.drop_duplicates(subset=["order_id"], keep="first").drop(columns=["_source_prio"]).reset_index(drop=True)
    dupes_removed_step3 = rows_before - len(df)
    assert df["order_id"].is_unique, "Duplicate order_ids remain after deduplication!"
    audit_steps.append({
        "step": "3_deduplicate_order_id",
        "issue": "Duplicate order rows (1,133 exact row duplicates; 3,702 duplicate order_ids due to differing city spellings and UTC/IST source_system copies).",
        "method": "Deduplicate on order_id after city & timestamp normalization, preferring source_system='app' deterministically. Verified 0 GMV conflicts.",
        "rows_before": rows_before,
        "rows_affected": dupes_removed_step3,
        "rows_after": len(df),
    })

    # Step 4: Remove test orders (is_test == True)
    rows_before = len(df)
    test_removed_after_dedup = int(df["is_test"].sum())
    df = df[~df["is_test"]].copy().reset_index(drop=True)
    assert (df["customer_id"] == "C_TEST_QA").sum() == 0, "C_TEST_QA rows remain!"
    assert df["customer_id"].isin(customers["customer_id"]).all(), "Orphan customer_ids remain!"
    audit_steps.append({
        "step": "4_remove_test_orders",
        "issue": "Internal QA test orders (is_test=True, customer_id='C_TEST_QA'): 917 raw rows (900 unique order_ids after dedup).",
        "method": "Filter out rows where is_test is True. Verified 100% FK match to customers.csv and experiment_assignment.csv afterward.",
        "rows_before": rows_before,
        "rows_affected": test_removed_after_dedup,
        "rows_after": len(df),
    })

    # Step 5: Separate and link REFUNDED rows (negative GMV) to parent orders
    rows_before = len(df)
    refunds_clean = df[df["status"] == "REFUNDED"].copy().reset_index(drop=True)
    cancelled_clean = df[df["status"] == "CANCELLED"].copy().reset_index(drop=True)
    delivered_clean = df[df["status"] == "DELIVERED"].copy().reset_index(drop=True)

    assert (refunds_clean["gmv"] < 0).all(), "Refund rows with non-negative GMV found!"
    assert (delivered_clean["gmv"] > 0).all(), "Delivered rows with non-positive GMV found!"
    assert refunds_clean["order_id"].str.endswith("-R").all(), "Refund order_id missing -R suffix!"

    refunds_clean["parent_order_id"] = refunds_clean["order_id"].str.replace(r"-R$", "", regex=True)
    delivered_ids = set(delivered_clean["order_id"])
    assert refunds_clean["parent_order_id"].isin(delivered_ids).all(), "Unmatched refund parent_order_id!"

    # Aggregate refunds by parent_order_id
    refund_agg = (
        refunds_clean.groupby("parent_order_id", as_index=False)
        .agg(
            refund_gmv=("gmv", "sum"),  # negative
            refund_count=("order_id", "count"),
        )
        .rename(columns={"parent_order_id": "order_id"})
    )
    refund_agg["refund_amount_inr"] = -refund_agg["refund_gmv"]  # positive magnitude

    delivered_clean = delivered_clean.merge(refund_agg, on="order_id", how="left")
    delivered_clean["refund_gmv"] = delivered_clean["refund_gmv"].fillna(0.0)
    delivered_clean["refund_amount_inr"] = delivered_clean["refund_amount_inr"].fillna(0.0)
    delivered_clean["refund_count"] = delivered_clean["refund_count"].fillna(0).astype(int)
    delivered_clean["is_refunded"] = (delivered_clean["refund_count"] > 0).astype(int)
    delivered_clean["net_gmv"] = delivered_clean["gmv"] + delivered_clean["refund_gmv"]  # gmv - abs(refund)
    delivered_clean["is_on_time"] = (delivered_clean["delivered_minutes"] <= delivered_clean["promised_minutes"]).astype(int)

    # Join rider cost & store night_enabled & experiment group
    delivered_clean = delivered_clean.merge(cost_rider, left_on="hour_ist", right_on="hour", how="left").drop(columns=["hour"])
    delivered_clean = delivered_clean.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    delivered_clean["night_enabled"] = delivered_clean["night_enabled"].astype(int)
    delivered_clean = delivered_clean.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")

    # Unit economics per order (before fixed night store cost allocation)
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    night_store_cost_per_night = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    delivered_clean["packaging_cost"] = pkg_cost
    # Per cost_sheet.json: Net revenue = 22% of (GMV - discount) + delivery fee
    delivered_clean["net_revenue_gross"] = gm_rate * (delivered_clean["gmv"] - delivered_clean["discount"]) + delivered_clean["delivery_fee"]
    # Also compute refund-adjusted net revenue (net of refunded goods margin) for transparency
    delivered_clean["net_revenue_after_refund"] = gm_rate * (delivered_clean["net_gmv"] - delivered_clean["discount"]) + delivered_clean["delivery_fee"]

    # Build complete store_nights table for night-enabled stores since launch
    # Primary: 56 nights from 2026-09-28 to 2026-11-22 (exact 8 launch weeks W9-W16)
    # Also include 2026-11-23 spillover (marked is_spillover_date=1) for sensitivity checks
    night_stores = stores[stores["night_enabled"]]["store_id"].sort_values().tolist()
    all_night_dates = pd.date_range("2026-09-28", "2026-11-23", freq="D").strftime("%Y-%m-%d").tolist()
    store_nights = pd.MultiIndex.from_product([night_stores, all_night_dates], names=["store_id", "order_date_ist"]).to_frame(index=False)
    store_nights = store_nights.merge(stores[["store_id", "city"]], on="store_id", how="left")
    store_nights["is_spillover_date"] = (store_nights["order_date_ist"] == "2026-11-23").astype(int)
    store_nights["night_store_cost_inr"] = night_store_cost_per_night

    # Count delivered night orders per store-night
    sn_counts = (
        delivered_clean[(delivered_clean["is_since_launch"] == 1) & (delivered_clean["is_night"] == 1)]
        .groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(night_orders=("order_id", "count"))
    )
    store_nights = store_nights.merge(sn_counts, on=["store_id", "order_date_ist"], how="left")
    store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)
    store_nights["has_zero_orders"] = (store_nights["night_orders"] == 0).astype(int)
    store_nights["allocated_cost_per_order"] = np.where(
        store_nights["night_orders"] > 0,
        store_nights["night_store_cost_inr"] / store_nights["night_orders"],
        0.0,
    )

    # Attach allocated night store cost to delivered night orders
    delivered_clean = delivered_clean.merge(
        store_nights[["store_id", "order_date_ist", "allocated_cost_per_order"]],
        on=["store_id", "order_date_ist"],
        how="left",
    )
    delivered_clean["night_store_cost_allocated"] = np.where(
        (delivered_clean["is_since_launch"] == 1) & (delivered_clean["is_night"] == 1),
        delivered_clean["allocated_cost_per_order"].fillna(0.0),
        0.0,
    )
    delivered_clean = delivered_clean.drop(columns=["allocated_cost_per_order"])

    # Contribution margin per order (using cost_sheet.json Net revenue formula)
    delivered_clean["cm_before_store_cost"] = (
        delivered_clean["net_revenue_gross"]
        - delivered_clean["rider_cost_per_order"]
        - delivered_clean["packaging_cost"]
    )
    delivered_clean["contribution_margin"] = (
        delivered_clean["cm_before_store_cost"] - delivered_clean["night_store_cost_allocated"]
    )
    delivered_clean["contribution_margin_after_refund"] = (
        delivered_clean["net_revenue_after_refund"]
        - delivered_clean["rider_cost_per_order"]
        - delivered_clean["packaging_cost"]
        - delivered_clean["night_store_cost_allocated"]
    )

    # Note: Verify week_num for 2026-11-23 rows (they fall at start of calendar W17, 30 night orders)
    audit_steps.append({
        "step": "5_link_refunds_and_filter_delivered",
        "issue": "10,005 unique REFUNDED rows (negative GMV, '-R' suffix) and 8,762 unique CANCELLED rows must not be double-counted as orders.",
        "method": "Preserve all 10,005 unique refunds in refunds_clean linked via parent_order_id (100% matched to DELIVERED orders) and aggregate refund_amount_inr onto orders_delivered. Separate CANCELLED into orders_cancelled.",
        "rows_before": rows_before,
        "rows_affected": len(refunds_clean) + len(cancelled_clean),
        "rows_after": len(delivered_clean),
    })

    # Assert financial reconciliation
    assert abs(delivered_clean["refund_gmv"].sum() - refunds_clean["gmv"].sum()) < 1e-4, "Refund sum mismatch!"
    assert delivered_clean["rider_cost_per_order"].isna().sum() == 0, "Missing rider cost!"
    assert delivered_clean["experiment_group"].isna().sum() == 0, "Missing experiment group!"

    # Store-night cost sanity check
    total_sn_56 = len(store_nights[store_nights["is_spillover_date"] == 0])
    total_sn_57 = len(store_nights)
    zero_sn_56 = int(store_nights[store_nights["is_spillover_date"] == 0]["has_zero_orders"].sum())
    zero_sn_57 = int(store_nights["has_zero_orders"].sum())
    # Verify night orders from non-night-enabled stores since launch
    non_ne_night = int(
        delivered_clean[
            (delivered_clean["is_since_launch"] == 1)
            & (delivered_clean["is_night"] == 1)
            & (delivered_clean["night_enabled"] == 0)
        ].shape[0]
    )

    # Convert timestamp to ISO string for SQLite
    def to_sqlite_df(frame: pd.DataFrame) -> pd.DataFrame:
        out = frame.copy()
        for c in out.columns:
            if pd.api.types.is_datetime64_any_dtype(out[c]):
                out[c] = out[c].dt.strftime("%Y-%m-%d %H:%M:%S")
        return out

    db_path = PROCESSED_DIR / "zippto.db"
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    try:
        to_sqlite_df(delivered_clean).to_sql("orders_delivered", conn, index=False)
        to_sqlite_df(cancelled_clean).to_sql("orders_cancelled", conn, index=False)
        to_sqlite_df(refunds_clean).to_sql("refunds_clean", conn, index=False)
        to_sqlite_df(df).to_sql("orders_all_clean", conn, index=False)
        customers.to_sql("customers", conn, index=False)
        stores.to_sql("stores", conn, index=False)
        riders.to_sql("riders", conn, index=False)
        exp.to_sql("experiment_assignment", conn, index=False)
        cost_rider.to_sql("cost_rider_by_hour", conn, index=False)
        store_nights.to_sql("store_nights", conn, index=False)
        pd.DataFrame([cost_sheet]).to_sql("cost_params", conn, index=False)

        # Helpful indexes for fast dashboard/analysis queries
        conn.execute("CREATE INDEX idx_deliv_launch_night ON orders_delivered (is_since_launch, is_night)")
        conn.execute("CREATE INDEX idx_deliv_city ON orders_delivered (city)")
        conn.execute("CREATE INDEX idx_deliv_cust ON orders_delivered (customer_id)")
        conn.execute("CREATE INDEX idx_deliv_store_date ON orders_delivered (store_id, order_date_ist)")
        conn.execute("CREATE INDEX idx_ref_parent ON refunds_clean (parent_order_id)")
        conn.commit()
    finally:
        conn.close()

    # Export summary audit
    audit = {
        "raw_counts": {
            "total_raw_rows": raw_rows,
            "raw_delivered": raw_delivered_rows,
            "raw_refunded": raw_refund_rows,
            "raw_cancelled": raw_cancelled_rows,
            "raw_test_rows": raw_test_rows,
            "raw_test_dupes": raw_test_dupes,
            "raw_exact_row_dupes": raw_exact_dupes,
            "raw_order_id_dupes": raw_order_id_dupes,
            "raw_nonref_order_id_dupes": raw_nonref_dupes,
            "raw_ref_order_id_dupes": raw_ref_dupes,
            "raw_utc_rows": raw_utc_rows,
            "raw_city_counts": raw_city_counts,
        },
        "clean_counts": {
            "orders_all_clean": int(len(df)),
            "orders_delivered": int(len(delivered_clean)),
            "orders_cancelled": int(len(cancelled_clean)),
            "refunds_clean": int(len(refunds_clean)),
            "delivered_since_launch": int((delivered_clean["is_since_launch"] == 1).sum()),
            "delivered_night_since_launch": int(((delivered_clean["is_since_launch"] == 1) & (delivered_clean["is_night"] == 1)).sum()),
            "delivered_night_pre_launch": int(((delivered_clean["is_since_launch"] == 0) & (delivered_clean["is_night"] == 1)).sum()),
            "non_night_enabled_store_night_orders": non_ne_night,
        },
        "store_nights": {
            "night_enabled_stores": len(night_stores),
            "total_store_nights_56d": total_sn_56,
            "zero_order_store_nights_56d": zero_sn_56,
            "total_store_nights_57d_incl_nov23": total_sn_57,
            "zero_order_store_nights_57d_incl_nov23": zero_sn_57,
            "night_store_cost_per_night": night_store_cost_per_night,
            "total_fixed_night_cost_56d": total_sn_56 * night_store_cost_per_night,
            "total_fixed_night_cost_57d": total_sn_57 * night_store_cost_per_night,
        },
        "steps": audit_steps,
    }

    with open(OUTPUTS_DIR / "cleaning_audit.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)

    print("=== CLEANING PIPELINE COMPLETE ===")
    print(f"Raw orders.csv rows     : {raw_rows:,}")
    print(f"Raw UTC rows            : {raw_utc_rows:,}")
    print(f"Raw exact dupes         : {raw_exact_dupes:,}")
    print(f"Raw order_id dupes      : {raw_order_id_dupes:,} (non-ref: {raw_nonref_dupes:,}, ref: {raw_ref_dupes:,})")
    print(f"Test rows removed       : {test_removed_after_dedup:,} unique ({raw_test_rows:,} raw)")
    print(f"Clean unique all rows   : {len(df):,}")
    print(f"Clean DELIVERED orders  : {len(delivered_clean):,}")
    print(f"Clean CANCELLED orders  : {len(cancelled_clean):,}")
    print(f"Clean REFUNDED rows     : {len(refunds_clean):,} (100% matched to DELIVERED)")
    print(f"Night orders >= launch  : {audit['clean_counts']['delivered_night_since_launch']:,} (pre-launch: {audit['clean_counts']['delivered_night_pre_launch']:,})")
    print(f"Non-night-enabled night : {non_ne_night:,}")
    print(f"Store-nights (56d)      : {total_sn_56} (zero-order: {zero_sn_56})")
    print(f"Store-nights (57d)      : {total_sn_57} (zero-order: {zero_sn_57})")
    print(f"Saved SQLite DB         : {db_path}")
    return audit


if __name__ == "__main__":
    run_cleaning()
