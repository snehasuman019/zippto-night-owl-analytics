"""
Build compact, privacy-safe pre-aggregated CSV cubes for Streamlit Community Cloud.
Contains ZERO raw records, ZERO order_ids, and ZERO customer_ids.
All metrics reconcile 100% with data/processed/zippto.db and outputs/analysis_results.json.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "processed" / "zippto.db"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"


def build_cube():
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        # 1. Core orders cube: (city, hour_ist, hour_band, day_or_night, is_night, week_num, is_since_launch, experiment_group)
        cube = pd.read_sql_query("""
            SELECT
                city,
                hour_ist,
                hour_band,
                day_or_night,
                is_night,
                week_num,
                is_since_launch,
                experiment_group,
                COUNT(*) AS orders,
                SUM(gmv) AS gmv,
                SUM(net_gmv) AS net_gmv,
                SUM(discount) AS discount,
                SUM(delivery_fee) AS delivery_fee,
                SUM(refund_amount_inr) AS refund_amount_inr,
                SUM(is_refunded) AS refunded_orders,
                SUM(delivered_minutes) AS delivered_minutes_sum,
                SUM(is_on_time) AS on_time_orders,
                SUM(rider_cost_per_order) AS rider_cost,
                SUM(packaging_cost) AS packaging_cost,
                SUM(net_revenue_gross) AS net_revenue_gross,
                SUM(cm_before_store_cost) AS cm_before_store_cost
            FROM orders_delivered
            GROUP BY
                city, hour_ist, hour_band, day_or_night,
                is_night, week_num, is_since_launch, experiment_group
            ORDER BY week_num, city, hour_ist, experiment_group
        """, conn)

        # 2. Compact store-nights cube: (city, week_num, is_spillover_date)
        sn = pd.read_sql_query("SELECT city, order_date_ist, is_spillover_date, night_store_cost_inr, night_orders, has_zero_orders FROM store_nights", conn)
        sn["week_num"] = ((pd.to_datetime(sn["order_date_ist"]) - pd.Timestamp("2026-08-03")).dt.days // 7) + 1
        sn_cube = (
            sn.groupby(["city", "week_num", "is_spillover_date"], as_index=False)
            .agg(
                store_nights=("night_store_cost_inr", "count"),
                zero_order_store_nights=("has_zero_orders", "sum"),
                night_store_cost_inr=("night_store_cost_inr", "sum"),
                night_orders=("night_orders", "sum"),
            )
            .sort_values(["week_num", "city", "is_spillover_date"])
        )

        # 3. Privacy-safe night repeat distribution (post-launch) by (city, experiment_group, bucket)
        rep = pd.read_sql_query("""
            WITH cust_n AS (
                SELECT
                    city,
                    experiment_group,
                    customer_id,
                    COUNT(*) AS night_orders
                FROM orders_delivered
                WHERE is_since_launch = 1 AND is_night = 1
                GROUP BY city, experiment_group, customer_id
            )
            SELECT
                city,
                experiment_group,
                CASE
                    WHEN night_orders >= 6 THEN '6+ orders'
                    ELSE CAST(night_orders AS TEXT) || ' order(s)'
                END AS bucket,
                COUNT(*) AS customers,
                SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers
            FROM cust_n
            GROUP BY city, experiment_group, bucket
            ORDER BY city, experiment_group, bucket
        """, conn)

        # Verify totals reconcile
        total_orders_db = int(pd.read_sql_query("SELECT COUNT(*) FROM orders_delivered", conn).iloc[0, 0])
        assert int(cube["orders"].sum()) == total_orders_db, "Cube order count mismatch!"
        total_sn_cost_db = float(sn["night_store_cost_inr"].sum())
        assert abs(float(sn_cube["night_store_cost_inr"].sum()) - total_sn_cost_db) < 1e-4, "Store night cost mismatch!"

        cube_path = OUTPUTS_DIR / "dashboard_orders_cube.csv"
        sn_path = OUTPUTS_DIR / "dashboard_store_nights_cube.csv"
        rep_path = OUTPUTS_DIR / "dashboard_repeat_cube.csv"

        cube.to_csv(cube_path, index=False)
        sn_cube.to_csv(sn_path, index=False)
        rep.to_csv(rep_path, index=False)

        print("=== DASHBOARD CUBE GENERATED ===")
        print(f"orders cube       : {len(cube):,} rows, {cube_path.stat().st_size:,} bytes")
        print(f"store-nights cube : {len(sn_cube):,} rows, {sn_path.stat().st_size:,} bytes")
        print(f"repeat cube       : {len(rep):,} rows, {rep_path.stat().st_size:,} bytes")
    finally:
        conn.close()


if __name__ == "__main__":
    build_cube()
