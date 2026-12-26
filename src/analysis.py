"""
Zippto Night Owl - Business Analysis, Unit Economics & Experiment Stats (Phases 3, 4, 5)

Reads data/processed/zippto.db and outputs/cleaning_audit.json.
Produces single-source-of-truth results in outputs/analysis_results.json
and summary CSV tables in outputs/.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Dict, Any

import numpy as np
import pandas as pd
from scipy import stats


def two_prop_ztest(count1: int, n1: int, count2: int, n2: int) -> tuple[float, float]:
    """Two-sided pooled two-proportion z-test."""
    p1 = count1 / n1
    p2 = count2 / n2
    p_pool = (count1 + count2) / (n1 + n2)
    se = float(np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2)))
    z = (p1 - p2) / se if se > 0 else 0.0
    p_val = float(2.0 * (1.0 - stats.norm.cdf(abs(z))))
    return float(z), p_val


def wilson_ci(count: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    z = float(stats.norm.ppf(1.0 - alpha / 2.0))
    p = count / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * np.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return float(max(0.0, center - half)), float(min(1.0, center + half))

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "processed" / "zippto.db"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"


def welch_diff_ci(a: np.ndarray, b: np.ndarray, alpha: float = 0.05) -> Dict[str, float]:
    """Two-sample Welch's t-test and (1-alpha) CI for mean(a) - mean(b)."""
    n1, n2 = len(a), len(b)
    m1, m2 = float(np.mean(a)), float(np.mean(b))
    v1, v2 = float(np.var(a, ddof=1)), float(np.var(b, ddof=1))
    diff = m1 - m2
    se = float(np.sqrt(v1 / n1 + v2 / n2))
    df_num = (v1 / n1 + v2 / n2) ** 2
    df_den = ((v1 / n1) ** 2) / (n1 - 1) + ((v2 / n2) ** 2) / (n2 - 1)
    df_w = df_num / df_den if df_den > 0 else n1 + n2 - 2
    t_stat = diff / se if se > 0 else 0.0
    p_val = float(2 * (1 - stats.t.cdf(abs(t_stat), df_w)))
    t_crit = float(stats.t.ppf(1 - alpha / 2, df_w))
    ci_low = diff - t_crit * se
    ci_high = diff + t_crit * se
    pct_lift = (diff / m2 * 100.0) if m2 != 0 else np.nan
    return {
        "mean_treatment": m1,
        "mean_control": m2,
        "diff": diff,
        "se": se,
        "t_stat": float(t_stat),
        "df": float(df_w),
        "p_value": p_val,
        "ci95_low": float(ci_low),
        "ci95_high": float(ci_high),
        "pct_lift": float(pct_lift),
        "pct_lift_ci95_low": float(ci_low / m2 * 100.0) if m2 != 0 else np.nan,
        "pct_lift_ci95_high": float(ci_high / m2 * 100.0) if m2 != 0 else np.nan,
    }


def run_analysis() -> Dict[str, Any]:
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUTPUTS_DIR / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)

    conn = sqlite3.connect(DB_PATH)
    try:
        # ------------------------------------------------------------------
        # Quick diagnostic: pre-launch night rows & Nov 23 store-nights
        # ------------------------------------------------------------------
        pre_launch_night_diag = pd.read_sql_query("""
            SELECT status, COUNT(*) AS cnt
            FROM orders_all_clean
            WHERE is_since_launch = 0 AND is_night = 1
            GROUP BY status
        """, conn)

        nov23_diag = pd.read_sql_query("""
            SELECT
                SUM(CASE WHEN night_orders = 0 THEN 1 ELSE 0 END) AS zero_order_stores,
                SUM(CASE WHEN night_orders > 0 THEN 1 ELSE 0 END) AS active_stores,
                SUM(night_orders) AS total_night_orders
            FROM store_nights
            WHERE order_date_ist = '2026-11-23'
        """, conn)

        # ------------------------------------------------------------------
        # PHASE 3: The 12 Official Business Questions
        # ------------------------------------------------------------------
        q1 = pd.read_sql_query("SELECT COUNT(*) AS delivered_orders FROM orders_delivered", conn)

        q2 = pd.read_sql_query("""
            SELECT
                city,
                COUNT(*) AS delivered_orders,
                ROUND(SUM(gmv), 2) AS gross_gmv,
                ROUND(SUM(refund_amount_inr), 2) AS total_refunds,
                ROUND(SUM(net_gmv), 2) AS net_gmv,
                RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
            FROM orders_delivered
            WHERE is_since_launch = 1
            GROUP BY city
            ORDER BY city_rank
        """, conn)

        q3 = pd.read_sql_query("""
            SELECT
                COUNT(*) AS total_orders_since_launch,
                SUM(is_night) AS night_orders_since_launch,
                ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_order_share_pct
            FROM orders_delivered
            WHERE is_since_launch = 1
        """, conn)

        q4 = pd.read_sql_query("""
            SELECT
                day_or_night,
                COUNT(*) AS delivered_orders,
                ROUND(AVG(gmv), 2) AS aov_gross_gmv,
                ROUND(AVG(net_gmv), 2) AS aov_net_gmv
            FROM orders_delivered
            WHERE is_since_launch = 1
            GROUP BY day_or_night
            ORDER BY day_or_night DESC
        """, conn)

        q5 = pd.read_sql_query("""
            SELECT
                day_or_night,
                COUNT(*) AS delivered_orders,
                SUM(is_on_time) AS on_time_orders,
                ROUND(100.0 * SUM(is_on_time) / COUNT(*), 2) AS on_time_pct,
                ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
                ROUND(AVG(promised_minutes), 2) AS avg_promised_min
            FROM orders_delivered
            WHERE is_since_launch = 1
            GROUP BY day_or_night
            ORDER BY day_or_night DESC
        """, conn)

        q6 = pd.read_sql_query("""
            WITH night_fixed AS (
                SELECT
                    SUM(night_store_cost_inr) AS fixed_57d,
                    SUM(CASE WHEN is_spillover_date = 0 THEN night_store_cost_inr ELSE 0 END) AS fixed_56d,
                    COUNT(*) AS sn_57d,
                    SUM(CASE WHEN is_spillover_date = 0 THEN 1 ELSE 0 END) AS sn_56d,
                    SUM(has_zero_orders) AS zero_57d,
                    SUM(CASE WHEN is_spillover_date = 0 THEN has_zero_orders ELSE 0 END) AS zero_56d
                FROM store_nights
            ),
            seg AS (
                SELECT
                    day_or_night,
                    COUNT(*) AS orders,
                    SUM(gmv) AS total_gmv,
                    SUM(discount) AS total_discount,
                    SUM(delivery_fee) AS total_delivery_fee,
                    SUM(net_revenue_gross) AS total_net_rev,
                    SUM(rider_cost_per_order) AS total_rider_cost,
                    SUM(packaging_cost) AS total_pkg_cost,
                    SUM(cm_before_store_cost) AS total_cm_before_store,
                    SUM(refund_amount_inr) AS total_refunds,
                    SUM(net_revenue_after_refund) AS total_net_rev_after_ref
                FROM orders_delivered
                WHERE is_since_launch = 1
                GROUP BY day_or_night
            )
            SELECT
                s.day_or_night,
                s.orders,
                ROUND(s.total_gmv / s.orders, 2) AS avg_gmv,
                ROUND(s.total_discount / s.orders, 2) AS avg_discount,
                ROUND(s.total_delivery_fee / s.orders, 2) AS avg_delivery_fee,
                ROUND(s.total_net_rev / s.orders, 2) AS net_rev_per_order,
                ROUND(s.total_rider_cost / s.orders, 2) AS rider_cost_per_order,
                ROUND(s.total_pkg_cost / s.orders, 2) AS pkg_cost_per_order,
                ROUND(CASE WHEN s.day_or_night='Night' THEN nf.fixed_57d / s.orders ELSE 0.0 END, 2) AS store_cost_per_order_57d,
                ROUND(CASE WHEN s.day_or_night='Night' THEN (s.total_cm_before_store - nf.fixed_57d) / s.orders ELSE s.total_cm_before_store / s.orders END, 2) AS cm_per_order_57d,
                ROUND(CASE WHEN s.day_or_night='Night' THEN nf.fixed_56d / s.orders ELSE 0.0 END, 2) AS store_cost_per_order_56d,
                ROUND(CASE WHEN s.day_or_night='Night' THEN (s.total_cm_before_store - nf.fixed_56d) / s.orders ELSE s.total_cm_before_store / s.orders END, 2) AS cm_per_order_56d,
                ROUND(CASE WHEN s.day_or_night='Night' THEN (s.total_net_rev_after_ref - s.total_rider_cost - s.total_pkg_cost - nf.fixed_57d) / s.orders ELSE (s.total_net_rev_after_ref - s.total_rider_cost - s.total_pkg_cost) / s.orders END, 2) AS cm_after_refund_57d,
                ROUND(CASE WHEN s.day_or_night='Night' THEN s.total_cm_before_store - nf.fixed_57d ELSE s.total_cm_before_store END, 2) AS total_cm_57d,
                ROUND(CASE WHEN s.day_or_night='Night' THEN s.total_cm_before_store - nf.fixed_56d ELSE s.total_cm_before_store END, 2) AS total_cm_56d
            FROM seg s
            CROSS JOIN night_fixed nf
            ORDER BY s.day_or_night DESC
        """, conn)

        q7 = pd.read_sql_query("""
            WITH city_nf AS (
                SELECT
                    city,
                    SUM(night_store_cost_inr) AS fixed_57d,
                    SUM(CASE WHEN is_spillover_date = 0 THEN night_store_cost_inr ELSE 0 END) AS fixed_56d,
                    SUM(has_zero_orders) AS zero_57d
                FROM store_nights
                GROUP BY city
            ),
            city_o AS (
                SELECT
                    city,
                    COUNT(*) AS night_orders,
                    SUM(gmv) AS total_gmv,
                    SUM(net_revenue_gross) AS total_net_rev,
                    SUM(rider_cost_per_order) AS total_rider_cost,
                    SUM(packaging_cost) AS total_pkg_cost,
                    SUM(cm_before_store_cost) AS total_cm_before_store
                FROM orders_delivered
                WHERE is_since_launch = 1 AND is_night = 1
                GROUP BY city
            )
            SELECT
                o.city,
                o.night_orders,
                ROUND(o.total_gmv / o.night_orders, 2) AS aov,
                ROUND(o.total_net_rev / o.night_orders, 2) AS net_rev_per_order,
                ROUND(o.total_rider_cost / o.night_orders, 2) AS rider_per_order,
                ROUND(o.total_pkg_cost / o.night_orders, 2) AS pkg_per_order,
                ROUND(f.fixed_57d / o.night_orders, 2) AS store_cost_per_order_57d,
                ROUND((o.total_cm_before_store - f.fixed_57d) / o.night_orders, 2) AS cm_per_night_order_57d,
                ROUND((o.total_cm_before_store - f.fixed_56d) / o.night_orders, 2) AS cm_per_night_order_56d,
                ROUND(o.total_cm_before_store - f.fixed_57d, 2) AS total_night_cm_57d,
                ROUND(o.total_cm_before_store - f.fixed_56d, 2) AS total_night_cm_56d,
                f.zero_57d AS zero_order_sn_57d
            FROM city_o o
            JOIN city_nf f ON o.city = f.city
            ORDER BY cm_per_night_order_57d ASC
        """, conn)

        q8 = pd.read_sql_query("""
            WITH c AS (
                SELECT customer_id, COUNT(*) AS night_orders
                FROM orders_delivered
                WHERE is_since_launch = 1 AND is_night = 1
                GROUP BY customer_id
            )
            SELECT
                COUNT(*) AS night_customers,
                SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
                ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
            FROM c
        """, conn)

        q9 = pd.read_sql_query("""
            SELECT
                day_or_night,
                COUNT(*) AS delivered_orders,
                SUM(is_refunded) AS refunded_orders,
                ROUND(SUM(gmv), 2) AS gross_gmv,
                ROUND(SUM(refund_amount_inr), 2) AS refunded_gmv,
                ROUND(100.0 * SUM(refund_amount_inr) / SUM(gmv), 2) AS refund_rate_gmv_pct,
                ROUND(100.0 * SUM(is_refunded) / COUNT(*), 2) AS refund_rate_order_pct
            FROM orders_delivered
            WHERE is_since_launch = 1
            GROUP BY day_or_night
            ORDER BY day_or_night DESC
        """, conn)

        # Unit economics by hour band (since launch)
        ue_hour_band = pd.read_sql_query("""
            WITH nf AS (
                SELECT SUM(night_store_cost_inr) AS fixed_57d FROM store_nights
            )
            SELECT
                o.hour_band,
                COUNT(*) AS orders,
                ROUND(AVG(o.gmv), 2) AS aov,
                ROUND(AVG(o.discount), 2) AS avg_discount,
                ROUND(AVG(o.delivery_fee), 2) AS avg_delivery_fee,
                ROUND(AVG(o.net_revenue_gross), 2) AS net_rev_per_order,
                ROUND(AVG(o.rider_cost_per_order), 2) AS rider_per_order,
                ROUND(AVG(o.packaging_cost), 2) AS pkg_per_order,
                ROUND(CASE WHEN o.hour_band = '00:00-03:59 (Night)' THEN nf.fixed_57d / COUNT(*) ELSE 0.0 END, 2) AS store_cost_per_order,
                ROUND(CASE WHEN o.hour_band = '00:00-03:59 (Night)'
                           THEN (SUM(o.cm_before_store_cost) - nf.fixed_57d) / COUNT(*)
                           ELSE AVG(o.cm_before_store_cost) END, 2) AS cm_per_order
            FROM orders_delivered o
            CROSS JOIN nf
            WHERE o.is_since_launch = 1
            GROUP BY o.hour_band
            ORDER BY o.hour_band
        """, conn)

        # City-level Day vs Night CM
        ue_city_day_night = pd.read_sql_query("""
            WITH city_nf AS (
                SELECT city, SUM(night_store_cost_inr) AS fixed_57d FROM store_nights GROUP BY city
            )
            SELECT
                o.city,
                o.day_or_night,
                COUNT(*) AS orders,
                ROUND(SUM(o.gmv), 2) AS gmv,
                ROUND(SUM(o.net_gmv), 2) AS net_gmv,
                ROUND(AVG(o.gmv), 2) AS aov,
                ROUND(AVG(o.net_revenue_gross), 2) AS net_rev_per_order,
                ROUND(AVG(o.rider_cost_per_order), 2) AS rider_per_order,
                ROUND(AVG(o.packaging_cost), 2) AS pkg_per_order,
                ROUND(CASE WHEN o.day_or_night = 'Night' THEN f.fixed_57d / COUNT(*) ELSE 0.0 END, 2) AS store_cost_per_order,
                ROUND(CASE WHEN o.day_or_night = 'Night'
                           THEN (SUM(o.cm_before_store_cost) - f.fixed_57d) / COUNT(*)
                           ELSE AVG(o.cm_before_store_cost) END, 2) AS cm_per_order,
                ROUND(100.0 * SUM(o.is_on_time) / COUNT(*), 2) AS on_time_pct,
                ROUND(100.0 * SUM(o.refund_amount_inr) / SUM(o.gmv), 2) AS refund_rate_gmv_pct
            FROM orders_delivered o
            JOIN city_nf f ON o.city = f.city
            WHERE o.is_since_launch = 1
            GROUP BY o.city, o.day_or_night
            ORDER BY o.city, o.day_or_night DESC
        """, conn)

        # ------------------------------------------------------------------
        # PHASE 5: Experiment Analysis (ITT, all 42,000 assigned users)
        # ------------------------------------------------------------------
        exp_users = pd.read_sql_query("""
            SELECT
                e.customer_id,
                e.experiment_group,
                c.city,
                c.signup_date
            FROM experiment_assignment e
            JOIN customers c ON e.customer_id = c.customer_id
        """, conn)

        user_night = pd.read_sql_query("""
            SELECT
                e.customer_id,
                e.experiment_group,
                COALESCE(COUNT(o.order_id), 0) AS night_orders,
                COALESCE(SUM(o.gmv), 0.0) AS night_gmv,
                COALESCE(SUM(o.delivery_fee), 0.0) AS night_delivery_fee,
                COALESCE(SUM(o.cm_before_store_cost), 0.0) AS night_cm_before_store
            FROM experiment_assignment e
            LEFT JOIN orders_delivered o
                ON e.customer_id = o.customer_id
               AND o.is_since_launch = 1
               AND o.is_night = 1
            GROUP BY e.customer_id, e.experiment_group
        """, conn)

        user_all = pd.read_sql_query("""
            SELECT
                e.customer_id,
                e.experiment_group,
                COALESCE(COUNT(o.order_id), 0) AS total_orders,
                COALESCE(SUM(CASE WHEN o.is_night = 0 THEN 1 ELSE 0 END), 0) AS day_orders,
                COALESCE(SUM(o.cm_before_store_cost), 0.0) AS total_cm_before_store
            FROM experiment_assignment e
            LEFT JOIN orders_delivered o
                ON e.customer_id = o.customer_id
               AND o.is_since_launch = 1
            GROUP BY e.customer_id, e.experiment_group
        """, conn)

        night_orders_df = pd.read_sql_query("""
            SELECT
                order_id,
                customer_id,
                experiment_group,
                week_num,
                gmv,
                delivery_fee,
                discount,
                cm_before_store_cost,
                night_store_cost_allocated,
                contribution_margin
            FROM orders_delivered
            WHERE is_since_launch = 1 AND is_night = 1
        """, conn)

        # Randomization balance (SRM check)
        n_treat = int((exp_users["experiment_group"] == "free_delivery").sum())
        n_ctrl = int((exp_users["experiment_group"] == "control").sum())
        srm_chi2, srm_p = stats.chisquare([n_treat, n_ctrl], f_exp=[len(exp_users) / 2, len(exp_users) / 2])

        # City balance chi-square
        city_ct = pd.crosstab(exp_users["city"], exp_users["experiment_group"])
        city_chi2, city_p, city_dof, _ = stats.chi2_contingency(city_ct)

        # Split user-level arrays
        t_night = user_night[user_night["experiment_group"] == "free_delivery"]
        c_night = user_night[user_night["experiment_group"] == "control"]

        # Q12 core: night orders per assigned user
        q12_stats = welch_diff_ci(t_night["night_orders"].to_numpy(), c_night["night_orders"].to_numpy())
        mwu_stat, mwu_p = stats.mannwhitneyu(
            t_night["night_orders"].to_numpy(), c_night["night_orders"].to_numpy(), alternative="two-sided"
        )
        q12_stats["mann_whitney_u"] = float(mwu_stat)
        q12_stats["mann_whitney_p"] = float(mwu_p)

        # Conversion rate (users with >= 1 night order / assigned users)
        t_conv = int((t_night["night_orders"] > 0).sum())
        c_conv = int((c_night["night_orders"] > 0).sum())
        z_conv, p_conv = two_prop_ztest(t_conv, n_treat, c_conv, n_ctrl)
        t_conv_ci = wilson_ci(t_conv, n_treat, alpha=0.05)
        c_conv_ci = wilson_ci(c_conv, n_ctrl, alpha=0.05)

        # Day orders per assigned user (cannibalization check)
        t_all = user_all[user_all["experiment_group"] == "free_delivery"]
        c_all = user_all[user_all["experiment_group"] == "control"]
        day_orders_stats = welch_diff_ci(t_all["day_orders"].to_numpy(), c_all["day_orders"].to_numpy())
        total_orders_stats = welch_diff_ci(t_all["total_orders"].to_numpy(), c_all["total_orders"].to_numpy())

        # Night CM before store cost per assigned user (ITT)
        cm_user_stats = welch_diff_ci(
            t_night["night_cm_before_store"].to_numpy(), c_night["night_cm_before_store"].to_numpy()
        )

        # Order-level AOV & CM (conditional on placing a night order)
        t_ord = night_orders_df[night_orders_df["experiment_group"] == "free_delivery"]
        c_ord = night_orders_df[night_orders_df["experiment_group"] == "control"]
        aov_stats = welch_diff_ci(t_ord["gmv"].to_numpy(), c_ord["gmv"].to_numpy())
        ord_cm_before_stats = welch_diff_ci(
            t_ord["cm_before_store_cost"].to_numpy(), c_ord["cm_before_store_cost"].to_numpy()
        )
        ord_deliv_fee_stats = welch_diff_ci(
            t_ord["delivery_fee"].to_numpy(), c_ord["delivery_fee"].to_numpy()
        )

        # Weekly novelty effects (W9-W16)
        weekly_exp = []
        for wk in sorted(night_orders_df["week_num"].unique()):
            wk_df = night_orders_df[night_orders_df["week_num"] == wk]
            wk_cnt = wk_df.groupby("customer_id").size().rename("wk_orders")
            tmp = exp_users[["customer_id", "experiment_group"]].merge(wk_cnt, on="customer_id", how="left")
            tmp["wk_orders"] = tmp["wk_orders"].fillna(0)
            ta = tmp[tmp["experiment_group"] == "free_delivery"]["wk_orders"].to_numpy()
            ca = tmp[tmp["experiment_group"] == "control"]["wk_orders"].to_numpy()
            st_wk = welch_diff_ci(ta, ca)
            weekly_exp.append({
                "week_num": int(wk),
                "treatment_orders": int(ta.sum()),
                "control_orders": int(ca.sum()),
                "treatment_per_user": st_wk["mean_treatment"],
                "control_per_user": st_wk["mean_control"],
                "diff": st_wk["diff"],
                "pct_lift": st_wk["pct_lift"],
                "ci95_low": st_wk["ci95_low"],
                "ci95_high": st_wk["ci95_high"],
                "p_value": st_wk["p_value"],
            })
        weekly_exp_df = pd.DataFrame(weekly_exp)

        # Save CSV outputs
        q2.to_csv(OUTPUTS_DIR / "q2_net_gmv_by_city.csv", index=False)
        q6.to_csv(OUTPUTS_DIR / "q6_unit_economics_night_vs_day.csv", index=False)
        q7.to_csv(OUTPUTS_DIR / "q7_night_cm_by_city.csv", index=False)
        ue_hour_band.to_csv(OUTPUTS_DIR / "ue_by_hour_band.csv", index=False)
        ue_city_day_night.to_csv(OUTPUTS_DIR / "ue_city_day_vs_night.csv", index=False)
        weekly_exp_df.to_csv(OUTPUTS_DIR / "experiment_weekly_novelty.csv", index=False)

        results = {
            "diagnostics": {
                "pre_launch_night_by_status": pre_launch_night_diag.to_dict(orient="records"),
                "nov23_store_nights": nov23_diag.to_dict(orient="records")[0],
            },
            "questions": {
                "Q1_delivered_orders_all_16w": int(q1.iloc[0, 0]),
                "Q2_net_gmv_by_city_since_launch": q2.to_dict(orient="records"),
                "Q3_night_share_since_launch": q3.to_dict(orient="records")[0],
                "Q4_aov_since_launch": q4.to_dict(orient="records"),
                "Q5_on_time_pct_since_launch": q5.to_dict(orient="records"),
                "Q6_cm_per_order_since_launch": q6.to_dict(orient="records"),
                "Q7_night_cm_by_city": q7.to_dict(orient="records"),
                "Q8_night_repeat_rate": q8.to_dict(orient="records")[0],
                "Q9_refund_rate_since_launch": q9.to_dict(orient="records"),
                "Q10_duplicate_order_rows_removed": {
                    "order_id_duplicates_total": audit["raw_counts"]["raw_order_id_dupes"],
                    "non_refund_duplicates": audit["raw_counts"]["raw_nonref_order_id_dupes"],
                    "refund_duplicates": audit["raw_counts"]["raw_ref_order_id_dupes"],
                    "exact_row_duplicates_only": audit["raw_counts"]["raw_exact_row_dupes"],
                },
                "Q11_raw_rows_utc": audit["raw_counts"]["raw_utc_rows"],
                "Q12_experiment_night_orders_per_user": {
                    "free_delivery_assigned": n_treat,
                    "control_assigned": n_ctrl,
                    "free_delivery_night_orders": int(t_night["night_orders"].sum()),
                    "control_night_orders": int(c_night["night_orders"].sum()),
                    **q12_stats,
                },
            },
            "experiment_deep_dive": {
                "srm_check": {
                    "n_free_delivery": n_treat,
                    "n_control": n_ctrl,
                    "share_free_delivery_pct": round(100.0 * n_treat / (n_treat + n_ctrl), 3),
                    "chi2": float(srm_chi2),
                    "p_value": float(srm_p),
                },
                "city_balance": {
                    "chi2": float(city_chi2),
                    "p_value": float(city_p),
                    "dof": int(city_dof),
                    "table": city_ct.to_dict(),
                },
                "night_conversion_itt": {
                    "free_delivery_converters": t_conv,
                    "control_converters": c_conv,
                    "free_delivery_rate_pct": round(100.0 * t_conv / n_treat, 3),
                    "free_delivery_ci95_pct": [round(100 * x, 3) for x in t_conv_ci],
                    "control_rate_pct": round(100.0 * c_conv / n_ctrl, 3),
                    "control_ci95_pct": [round(100 * x, 3) for x in c_conv_ci],
                    "z_stat": float(z_conv),
                    "p_value": float(p_conv),
                    "abs_diff_pp": round(100.0 * (t_conv / n_treat - c_conv / n_ctrl), 3),
                },
                "day_orders_per_user_cannibalization": day_orders_stats,
                "total_orders_per_user": total_orders_stats,
                "night_cm_before_store_per_user": cm_user_stats,
                "night_order_aov": aov_stats,
                "night_order_cm_before_store": ord_cm_before_stats,
                "night_order_delivery_fee": ord_deliv_fee_stats,
                "weekly_novelty": weekly_exp,
            },
            "unit_economics": {
                "by_hour_band": ue_hour_band.to_dict(orient="records"),
                "by_city_day_night": ue_city_day_night.to_dict(orient="records"),
            },
        }

        with open(OUTPUTS_DIR / "analysis_results.json", "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)

        # Print crisp summary
        print("=" * 72)
        print("ZIPPTO NIGHT OWL - OFFICIAL 12 ANSWERS SUMMARY")
        print("=" * 72)
        print(f"Pre-launch night status : {pre_launch_night_diag.to_dict(orient='records')}")
        print(f"Nov 23 store-nights     : {nov23_diag.to_dict(orient='records')[0]}")
        print(f"\nQ1  Delivered orders (16w): {results['questions']['Q1_delivered_orders_all_16w']:,}")
        print("\nQ2  Net GMV by city since launch:")
        print(q2.to_string(index=False))
        print(f"\nQ3  Night share since launch: {results['questions']['Q3_night_share_since_launch']}")
        print("\nQ4  AOV since launch:")
        print(q4.to_string(index=False))
        print("\nQ5  On-time % since launch:")
        print(q5.to_string(index=False))
        print("\nQ6  Contribution Margin per order since launch:")
        print(q6[["day_or_night","orders","net_rev_per_order","rider_cost_per_order","pkg_cost_per_order","store_cost_per_order_57d","cm_per_order_57d","store_cost_per_order_56d","cm_per_order_56d","cm_after_refund_57d"]].to_string(index=False))
        print("\nQ7  Night CM per order by city (sorted worst first):")
        print(q7[["city","night_orders","net_rev_per_order","rider_per_order","store_cost_per_order_57d","cm_per_night_order_57d","cm_per_night_order_56d","zero_order_sn_57d"]].to_string(index=False))
        print(f"\nQ8  Night repeat rate: {results['questions']['Q8_night_repeat_rate']}")
        print("\nQ9  Refund rate since launch:")
        print(q9.to_string(index=False))
        print(f"\nQ10 Duplicate rows removed: {results['questions']['Q10_duplicate_order_rows_removed']}")
        print(f"Q11 Raw UTC rows          : {results['questions']['Q11_raw_rows_utc']:,}")
        print(f"\nQ12 Experiment (night orders/assigned user):")
        print(f"    free_delivery: {q12_stats['mean_treatment']:.4f} ({int(t_night['night_orders'].sum()):,} / {n_treat:,})")
        print(f"    control      : {q12_stats['mean_control']:.4f} ({int(c_night['night_orders'].sum()):,} / {n_ctrl:,})")
        print(f"    lift         : {q12_stats['pct_lift']:+.2f}% (95% CI: [{q12_stats['pct_lift_ci95_low']:+.2f}%, {q12_stats['pct_lift_ci95_high']:+.2f}%]), p={q12_stats['p_value']:.4e}")
        print(f"    SRM check p  : {srm_p:.4f} | City balance p: {city_p:.4f}")
        print(f"    Day orders/u : {day_orders_stats['mean_treatment']:.4f} vs {day_orders_stats['mean_control']:.4f} ({day_orders_stats['pct_lift']:+.2f}%, p={day_orders_stats['p_value']:.4f})")
        print(f"    Night AOV    : {aov_stats['mean_treatment']:.2f} vs {aov_stats['mean_control']:.2f} ({aov_stats['pct_lift']:+.2f}%, p={aov_stats['p_value']:.4f})")
        print(f"    Night CM/u   : {cm_user_stats['mean_treatment']:.2f} vs {cm_user_stats['mean_control']:.2f} (diff {cm_user_stats['diff']:+.2f}, p={cm_user_stats['p_value']:.4e})")
        print(f"    Night CM/ord : {ord_cm_before_stats['mean_treatment']:.2f} vs {ord_cm_before_stats['mean_control']:.2f} (diff {ord_cm_before_stats['diff']:+.2f}, p={ord_cm_before_stats['p_value']:.4e})")
        print("\nWeekly novelty effect (night orders/user):")
        print(weekly_exp_df[["week_num","treatment_orders","control_orders","treatment_per_user","control_per_user","pct_lift","p_value"]].to_string(index=False))
        return results
    finally:
        conn.close()


if __name__ == "__main__":
    run_analysis()
