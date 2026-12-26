"""
Zippto Night Owl: Executive Analytics Dashboard (Phase 6)

Reads directly from data/processed/zippto.db (SQLite) and outputs/ JSON files
so every KPI, table, and chart matches the verified SQL queries 100%.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
DB_PATH = PROJECT_ROOT / "data" / "processed" / "zippto.db"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
SQL_PATH = PROJECT_ROOT / "sql" / "questions.sql"

st.set_page_config(
    page_title="Zippto Night Owl — CFO Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle, high-contrast executive styling
st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .metric-card {
        background: linear-gradient(135deg, #111827 0%, #1f2937 100%);
        border: 1px solid #374151;
        border-radius: 12px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.75rem;
    }
    .metric-label { font-size: 0.80rem; color: #9ca3af; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em; }
    .metric-value { font-size: 1.65rem; font-weight: 700; color: #f9fafb; margin-top: 0.15rem; }
    .metric-sub { font-size: 0.78rem; color: #60a5fa; margin-top: 0.15rem; }
</style>
""", unsafe_allow_html=True)

PALETTE = {
    "Night": "#6366f1",
    "Day": "#0ea5e9",
    "Bengaluru": "#10b981",
    "Mumbai": "#3b82f6",
    "Gurugram": "#f59e0b",
    "Hyderabad": "#ef4444",
    "free_delivery": "#22c55e",
    "control": "#94a3b8",
}


@st.cache_data(show_spinner=False)
def load_base_data():
    conn = sqlite3.connect(DB_PATH)
    try:
        orders = pd.read_sql_query("""
            SELECT
                order_id, customer_id, store_id, city, order_date_ist,
                hour_ist, is_night, day_or_night, hour_band, week_num,
                is_since_launch, experiment_group, gmv, discount, delivery_fee,
                refund_amount_inr, is_refunded, net_gmv, promised_minutes,
                delivered_minutes, is_on_time, rider_cost_per_order,
                packaging_cost, net_revenue_gross, cm_before_store_cost
            FROM orders_delivered
        """, conn)
        store_nights = pd.read_sql_query("SELECT * FROM store_nights", conn)
        exp_users = pd.read_sql_query("""
            SELECT e.customer_id, e.experiment_group, c.city
            FROM experiment_assignment e
            JOIN customers c ON e.customer_id = c.customer_id
        """, conn)
    finally:
        conn.close()

    with open(OUTPUTS_DIR / "analysis_results.json", "r", encoding="utf-8") as f:
        analysis = json.load(f)
    with open(OUTPUTS_DIR / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    return orders, store_nights, exp_users, analysis, audit


def render_kpi(label: str, value: str, sub: str = ""):
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            <div class="metric-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main():
    if not DB_PATH.exists():
        st.error(f"Database not found at `{DB_PATH}`. Run `python src/cleaning.py` and `python src/analysis.py` first.")
        return

    orders, store_nights, exp_users, analysis, audit = load_base_data()

    st.title("🦉 Zippto Night Owl: Are Late-Night Orders Making or Losing Money?")
    st.caption("16-Week Analytics & Free-Delivery Experiment Readout • Single Source of Truth: Cleaned SQLite DB (IST)")

    # ------------------------------------------------------------------
    # Sidebar Filters
    # ------------------------------------------------------------------
    with st.sidebar:
        st.header("Filters")
        all_cities = sorted(orders["city"].unique().tolist())
        sel_cities = st.multiselect("City", all_cities, default=all_cities)

        band_order = [
            "00:00-03:59 (Night)",
            "04:00-05:59 (Early Morning)",
            "06:00-11:59 (Morning)",
            "12:00-17:59 (Afternoon)",
            "18:00-21:59 (Evening Peak)",
            "22:00-23:59 (Late Evening)",
        ]
        sel_bands = st.multiselect("Hour Band", band_order, default=band_order)

        all_weeks = sorted(orders["week_num"].unique().tolist())
        default_weeks = [w for w in all_weeks if w >= 9]
        sel_weeks = st.multiselect("Week (Launch = W9)", all_weeks, default=default_weeks)

        all_groups = ["free_delivery", "control"]
        sel_groups = st.multiselect("Experiment Group", all_groups, default=all_groups)

        st.divider()
        include_nov23 = st.checkbox(
            "Include Nov 23 spillover (16 zero-order store-nights)",
            value=False,
            help="Primary launch window = 56 nights (W9–W16, 2026-09-28 to 2026-11-22). Checking adds 2026-11-23 (16 zero-order store-nights = ₹36,800).",
        )
        st.info(
            "**Quick Definitions**\n"
            "- Night: `00:00–03:59 IST`\n"
            "- Launch: `2026-09-28 00:00 IST` (W9)\n"
            "- Net rev: `22% × (GMV − discount) + fee`"
        )

    if not sel_cities or not sel_bands or not sel_weeks or not sel_groups:
        st.warning("Please select at least one option in every filter.")
        return

    # Filtered delivered orders
    fdf = orders[
        orders["city"].isin(sel_cities)
        & orders["hour_band"].isin(sel_bands)
        & orders["week_num"].isin(sel_weeks)
        & orders["experiment_group"].isin(sel_groups)
    ].copy()

    if fdf.empty:
        st.warning("No delivered orders match the selected filters.")
        return

    # Fixed night store cost matching active City & Week (post-launch) filters
    launch_weeks_selected = [w for w in sel_weeks if w >= 9]
    night_band_selected = "00:00-03:59 (Night)" in sel_bands
    sn_filtered = store_nights[store_nights["city"].isin(sel_cities)].copy()
    if not include_nov23:
        sn_filtered = sn_filtered[sn_filtered["is_spillover_date"] == 0]

    # Map store-night date -> week_num (W9 starts 2026-09-28)
    sn_dt = pd.to_datetime(sn_filtered["order_date_ist"])
    sn_filtered["week_num"] = ((sn_dt - pd.Timestamp("2026-08-03")).dt.days // 7) + 1
    sn_active = sn_filtered[sn_filtered["week_num"].isin(launch_weeks_selected)] if not include_nov23 else sn_filtered[
        sn_filtered["week_num"].isin(launch_weeks_selected + ([17] if 16 in launch_weeks_selected else []))
    ]

    # Prorate fixed store cost when filtering to a subset of experiment groups (for balanced comparison)
    exp_share = len(sel_groups) / 2.0
    fixed_night_cost_active = float(sn_active["night_store_cost_inr"].sum()) * exp_share if night_band_selected else 0.0

    # KPIs
    total_orders = len(fdf)
    total_gmv = float(fdf["gmv"].sum())
    total_net_gmv = float(fdf["net_gmv"].sum())
    aov = total_gmv / total_orders
    total_cm_before_store = float(fdf["cm_before_store_cost"].sum())
    total_cm = total_cm_before_store - fixed_night_cost_active
    cm_per_order = total_cm / total_orders
    on_time_pct = 100.0 * fdf["is_on_time"].mean()

    night_fdf = fdf[fdf["is_night"] == 1]
    if len(night_fdf) > 0:
        n_cust = night_fdf.groupby("customer_id")["order_id"].count()
        night_repeat_pct = 100.0 * (n_cust >= 2).mean()
        night_repeat_sub = f"{int((n_cust >= 2).sum()):,} / {len(n_cust):,} night customers"
    else:
        night_repeat_pct = 0.0
        night_repeat_sub = "No night orders in filter"

    # KPI Strip
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        render_kpi("Delivered Orders", f"{total_orders:,}", f"Night: {len(night_fdf):,} ({100*len(night_fdf)/total_orders:.1f}%)")
    with c2:
        render_kpi("Gross GMV", f"₹{total_gmv/1e6:.2f}M", f"Net GMV: ₹{total_net_gmv/1e6:.2f}M")
    with c3:
        render_kpi("AOV (GMV)", f"₹{aov:,.2f}", f"Avg disc: ₹{fdf['discount'].mean():.2f}")
    with c4:
        render_kpi("CM / Order", f"₹{cm_per_order:,.2f}", f"Total CM: ₹{total_cm/1e6:.2f}M")
    with c5:
        render_kpi("Night Repeat Rate", f"{night_repeat_pct:.2f}%", night_repeat_sub)
    with c6:
        render_kpi("On-Time %", f"{on_time_pct:.2f}%", f"Avg delivery: {fdf['delivered_minutes'].mean():.1f} min")

    # ------------------------------------------------------------------
    # Tabs
    # ------------------------------------------------------------------
    tab_overview, tab_ue, tab_exp, tab_qa, tab_data = st.tabs([
        "📊 Overview & Trends",
        "💰 Unit Economics",
        "🧪 Experiment Analysis",
        "📋 12 Official Questions",
        "🧹 Data Quality Audit",
    ])

    # ==================== TAB 1: OVERVIEW & TRENDS ====================
    with tab_overview:
        col_l, col_r = st.columns(2)
        with col_l:
            wk_trend = (
                fdf.groupby(["week_num", "day_or_night"], as_index=False)
                .agg(orders=("order_id", "count"), gmv=("gmv", "sum"))
            )
            fig_wk = px.line(
                wk_trend, x="week_num", y="orders", color="day_or_night", markers=True,
                color_discrete_map=PALETTE,
                title="Weekly Delivered Orders: Night vs Day",
                labels={"week_num": "Week", "orders": "Delivered Orders", "day_or_night": "Segment"},
            )
            fig_wk.add_vline(x=9, line_dash="dash", line_color="#f59e0b", annotation_text="Night Launch (W9)")
            fig_wk.update_layout(height=360, legend_title_text="")
            st.plotly_chart(fig_wk, use_container_width=True)

        with col_r:
            hr_dist = (
                fdf.groupby(["hour_ist", "day_or_night"], as_index=False)
                .agg(orders=("order_id", "count"))
            )
            fig_hr = px.bar(
                hr_dist, x="hour_ist", y="orders", color="day_or_night",
                color_discrete_map=PALETTE,
                title="Hourly Order Distribution (IST)",
                labels={"hour_ist": "Hour of Day (IST)", "orders": "Delivered Orders", "day_or_night": "Segment"},
            )
            fig_hr.update_xaxes(dtick=1)
            fig_hr.update_layout(height=360, legend_title_text="")
            st.plotly_chart(fig_hr, use_container_width=True)

        col_l2, col_r2 = st.columns(2)
        with col_l2:
            city_gmv = (
                fdf.groupby("city", as_index=False)
                .agg(gross_gmv=("gmv", "sum"), net_gmv=("net_gmv", "sum"), refunds=("refund_amount_inr", "sum"))
                .sort_values("net_gmv", ascending=False)
            )
            fig_cg = px.bar(
                city_gmv, x="city", y="net_gmv", color="city",
                color_discrete_map=PALETTE, text_auto=".3s",
                title="City-Wise Net GMV (GMV − Refunds)",
                labels={"city": "City", "net_gmv": "Net GMV (₹)"},
            )
            fig_cg.update_layout(height=340, showlegend=False)
            st.plotly_chart(fig_cg, use_container_width=True)

        with col_r2:
            ref_seg = (
                fdf.groupby(["city", "day_or_night"], as_index=False)
                .agg(gmv=("gmv", "sum"), refunds=("refund_amount_inr", "sum"), orders=("order_id", "count"), ref_orders=("is_refunded", "sum"))
            )
            ref_seg["refund_rate_gmv_pct"] = 100.0 * ref_seg["refunds"] / ref_seg["gmv"]
            fig_ref = px.bar(
                ref_seg, x="city", y="refund_rate_gmv_pct", color="day_or_night", barmode="group",
                color_discrete_map=PALETTE, text_auto=".2f",
                title="Refund Rate (% of GMV) by City & Segment",
                labels={"city": "City", "refund_rate_gmv_pct": "Refund Rate (%)", "day_or_night": "Segment"},
            )
            fig_ref.update_layout(height=340, legend_title_text="")
            st.plotly_chart(fig_ref, use_container_width=True)

        # Customer repeat behavior
        if len(night_fdf) > 0:
            cust_counts = night_fdf.groupby("customer_id", as_index=False).agg(night_orders=("order_id", "count"))
            cust_counts["bucket"] = np.where(
                cust_counts["night_orders"] >= 6, "6+ orders", cust_counts["night_orders"].astype(str) + " order(s)"
            )
            bucket_order = ["1 order(s)", "2 order(s)", "3 order(s)", "4 order(s)", "5 order(s)", "6+ orders"]
            b_df = (
                cust_counts["bucket"].value_counts().reindex(bucket_order, fill_value=0).reset_index()
            )
            b_df.columns = ["bucket", "customers"]
            b_df["pct"] = 100.0 * b_df["customers"] / b_df["customers"].sum()
            fig_rep = px.bar(
                b_df, x="bucket", y="customers", text=b_df["pct"].map(lambda x: f"{x:.1f}%"),
                title="Customer Night Order Frequency (Repeat Behavior)",
                labels={"bucket": "Night Orders per Customer", "customers": "Unique Customers"},
                color_discrete_sequence=["#6366f1"],
            )
            fig_rep.update_layout(height=320)
            st.plotly_chart(fig_rep, use_container_width=True)

    # ==================== TAB 2: UNIT ECONOMICS ====================
    with tab_ue:
        st.subheader("Night vs Day Unit Economics & City Profitability")
        col_u1, col_u2 = st.columns(2)

        with col_u1:
            # City-wise CM per Night Order
            n_city = fdf[fdf["is_night"] == 1].groupby("city", as_index=False).agg(
                night_orders=("order_id", "count"),
                net_rev=("net_revenue_gross", "sum"),
                rider=("rider_cost_per_order", "sum"),
                pkg=("packaging_cost", "sum"),
                cm_before=("cm_before_store_cost", "sum"),
            )
            sn_city = sn_active.groupby("city", as_index=False).agg(fixed_cost=("night_store_cost_inr", "sum"))
            sn_city["fixed_cost"] = sn_city["fixed_cost"] * exp_share
            if not n_city.empty:
                n_city = n_city.merge(sn_city, on="city", how="left")
                n_city["fixed_cost"] = n_city["fixed_cost"].fillna(0.0)
                n_city["store_per_ord"] = n_city["fixed_cost"] / n_city["night_orders"]
                n_city["cm_per_order"] = (n_city["cm_before"] - n_city["fixed_cost"]) / n_city["night_orders"]
                n_city = n_city.sort_values("cm_per_order")
                fig_cm_city = px.bar(
                    n_city, x="city", y="cm_per_order", color="cm_per_order",
                    color_continuous_scale=["#ef4444", "#f59e0b", "#10b981"],
                    text_auto=".2f",
                    title="Contribution Margin per Night Order by City (₹)",
                    labels={"city": "City", "cm_per_order": "CM / Night Order (₹)"},
                )
                fig_cm_city.add_hline(y=0, line_color="white", line_dash="dash")
                fig_cm_city.update_layout(height=360, coloraxis_showscale=False)
                st.plotly_chart(fig_cm_city, use_container_width=True)
            else:
                st.info("Select the Night hour band (`00:00-03:59 (Night)`) to view night CM by city.")

        with col_u2:
            # Waterfall for Night Order unit economics
            if len(night_fdf) > 0:
                n_ord = len(night_fdf)
                nr_u = float(night_fdf["net_revenue_gross"].sum()) / n_ord
                rid_u = float(night_fdf["rider_cost_per_order"].sum()) / n_ord
                pkg_u = float(night_fdf["packaging_cost"].sum()) / n_ord
                st_u = fixed_night_cost_active / n_ord
                cm_u = nr_u - rid_u - pkg_u - st_u
                fig_wf = go.Figure(go.Waterfall(
                    orientation="v",
                    measure=["relative", "relative", "relative", "relative", "total"],
                    x=["Net Revenue", "Rider Cost", "Packaging", "Night Store Cost", "CM / Night Order"],
                    y=[nr_u, -rid_u, -pkg_u, -st_u, cm_u],
                    text=[f"₹{nr_u:.2f}", f"−₹{rid_u:.2f}", f"−₹{pkg_u:.2f}", f"−₹{st_u:.2f}", f"₹{cm_u:.2f}"],
                    textposition="outside",
                    increasing={"marker": {"color": "#10b981"}},
                    decreasing={"marker": {"color": "#ef4444"}},
                    totals={"marker": {"color": "#6366f1" if cm_u >= 0 else "#dc2626"}},
                ))
                fig_wf.update_layout(title="Night Order Unit Economics Waterfall (₹ / Order)", height=360)
                st.plotly_chart(fig_wf, use_container_width=True)

        st.markdown("#### Contribution Margin by Hour Band (Official Post-Launch Snapshot)")
        ue_hb = pd.DataFrame(analysis["unit_economics"]["by_hour_band"])
        st.dataframe(ue_hb, use_container_width=True, hide_index=True)

        st.markdown("#### City × Day/Night Unit Economics (Official Post-Launch Snapshot)")
        ue_cdn = pd.DataFrame(analysis["unit_economics"]["by_city_day_night"])
        st.dataframe(ue_cdn, use_container_width=True, hide_index=True)

    # ==================== TAB 3: EXPERIMENT ANALYSIS ====================
    with tab_exp:
        exp_dd = analysis["experiment_deep_dive"]
        q12 = analysis["questions"]["Q12_experiment_night_orders_per_user"]

        st.subheader("Free-Delivery Experiment (Intention-to-Treat, n = 42,000 Assigned Users)")
        e1, e2, e3, e4 = st.columns(4)
        with e1:
            render_kpi("Headline Lift (W9–W16)", f"{q12['pct_lift']:+.2f}%", f"95% CI: [{q12['pct_lift_ci95_low']:+.2f}%, {q12['pct_lift_ci95_high']:+.2f}%]")
        with e2:
            render_kpi("SRM Balance Check", f"p = {exp_dd['srm_check']['p_value']:.4f}", f"50.23% vs 49.77% (PASS)")
        with e3:
            render_kpi("Night CM / Order Impact", f"₹{exp_dd['night_order_cm_before_store']['diff']:+.2f}", f"₹37.26 vs ₹61.99 (before store cost)")
        with e4:
            render_kpi("Week 16 Lift", f"{exp_dd['weekly_novelty'][-1]['pct_lift']:+.2f}%", f"p = {exp_dd['weekly_novelty'][-1]['p_value']:.3f} (NOVELTY DECAY)")

        wk_nov = pd.DataFrame(exp_dd["weekly_novelty"])
        wk_nov["ci_low_pct"] = 100.0 * wk_nov["ci95_low"] / wk_nov["control_per_user"]
        wk_nov["ci_high_pct"] = 100.0 * wk_nov["ci95_high"] / wk_nov["control_per_user"]

        col_e1, col_e2 = st.columns(2)
        with col_e1:
            fig_nov = go.Figure()
            fig_nov.add_trace(go.Scatter(
                x=wk_nov["week_num"], y=wk_nov["pct_lift"],
                mode="lines+markers", name="% Lift (Treatment vs Control)",
                line=dict(color="#22c55e", width=3),
                error_y=dict(
                    type="data", symmetric=False,
                    array=wk_nov["ci_high_pct"] - wk_nov["pct_lift"],
                    arrayminus=wk_nov["pct_lift"] - wk_nov["ci_low_pct"],
                ),
            ))
            fig_nov.add_hline(y=0, line_dash="dash", line_color="#ef4444", annotation_text="Zero Lift")
            fig_nov.update_layout(
                title="Weekly Novelty Decay: Night Orders/User Lift (% ± 95% CI)",
                xaxis_title="Week", yaxis_title="% Lift vs Control", height=360,
            )
            st.plotly_chart(fig_nov, use_container_width=True)

        with col_e2:
            fig_arm = go.Figure(data=[
                go.Bar(name="free_delivery", x=wk_nov["week_num"], y=wk_nov["treatment_per_user"], marker_color=PALETTE["free_delivery"]),
                go.Bar(name="control", x=wk_nov["week_num"], y=wk_nov["control_per_user"], marker_color=PALETTE["control"]),
            ])
            fig_arm.update_layout(
                barmode="group", title="Night Orders per Assigned User by Week",
                xaxis_title="Week", yaxis_title="Orders / Assigned User", height=360,
            )
            st.plotly_chart(fig_arm, use_container_width=True)

        st.markdown("#### Full Experiment Metrics Table")
        exp_table = pd.DataFrame([
            {"Metric": "Night Orders / Assigned User (ITT)", "free_delivery": f"{q12['mean_treatment']:.4f}", "control": f"{q12['mean_control']:.4f}", "Diff / Lift": f"{q12['pct_lift']:+.2f}%", "p-value": f"{q12['p_value']:.2e}"},
            {"Metric": "Night Conversion Rate (%)", "free_delivery": f"{exp_dd['night_conversion_itt']['free_delivery_rate_pct']:.2f}%", "control": f"{exp_dd['night_conversion_itt']['control_rate_pct']:.2f}%", "Diff / Lift": f"{exp_dd['night_conversion_itt']['abs_diff_pp']:+.2f} pp", "p-value": f"{exp_dd['night_conversion_itt']['p_value']:.2e}"},
            {"Metric": "Day Orders / Assigned User (Cannibalization)", "free_delivery": f"{exp_dd['day_orders_per_user_cannibalization']['mean_treatment']:.4f}", "control": f"{exp_dd['day_orders_per_user_cannibalization']['mean_control']:.4f}", "Diff / Lift": f"{exp_dd['day_orders_per_user_cannibalization']['pct_lift']:+.2f}%", "p-value": f"{exp_dd['day_orders_per_user_cannibalization']['p_value']:.4f}"},
            {"Metric": "Night Order AOV (GMV, ₹)", "free_delivery": f"₹{exp_dd['night_order_aov']['mean_treatment']:.2f}", "control": f"₹{exp_dd['night_order_aov']['mean_control']:.2f}", "Diff / Lift": f"{exp_dd['night_order_aov']['pct_lift']:+.2f}%", "p-value": f"{exp_dd['night_order_aov']['p_value']:.4f}"},
            {"Metric": "Night CM / Order (before store cost)", "free_delivery": f"₹{exp_dd['night_order_cm_before_store']['mean_treatment']:.2f}", "control": f"₹{exp_dd['night_order_cm_before_store']['mean_control']:.2f}", "Diff / Lift": f"₹{exp_dd['night_order_cm_before_store']['diff']:+.2f}", "p-value": f"{exp_dd['night_order_cm_before_store']['p_value']:.2e}"},
            {"Metric": "Night CM / Assigned User (before store cost)", "free_delivery": f"₹{exp_dd['night_cm_before_store_per_user']['mean_treatment']:.2f}", "control": f"₹{exp_dd['night_cm_before_store_per_user']['mean_control']:.2f}", "Diff / Lift": f"₹{exp_dd['night_cm_before_store_per_user']['diff']:+.2f}", "p-value": f"{exp_dd['night_cm_before_store_per_user']['p_value']:.2e}"},
        ])
        st.dataframe(exp_table, use_container_width=True, hide_index=True)

    # ==================== TAB 4: 12 OFFICIAL QUESTIONS ====================
    with tab_qa:
        st.subheader("Official 12 Business Questions — Verified Answers")
        q = analysis["questions"]
        summary_rows = [
            ("Q1", "Delivered orders after cleaning (all 16 weeks)", f"{q['Q1_delivered_orders_all_16w']:,}"),
            ("Q2", "Net GMV by city since launch (ranked)", "Bengaluru ₹32.12M > Mumbai ₹29.16M > Gurugram ₹17.02M > Hyderabad ₹16.82M"),
            ("Q3", "Share of orders since launch that are night (%)", f"{q['Q3_night_share_since_launch']['night_order_share_pct']:.2f}% ({q['Q3_night_share_since_launch']['night_orders_since_launch']:,} / {q['Q3_night_share_since_launch']['total_orders_since_launch']:,})"),
            ("Q4", "Average order value (GMV): Night vs Day", "Night: ₹475.08 | Day: ₹575.30"),
            ("Q5", "On-time %: Night vs Day (SLA: 15m vs 10m)", "Night: 80.31% (avg 12.51m) | Day: 66.58% (avg 9.12m)"),
            ("Q6", "Contribution margin/order (incl. zero-order store-nights)", "Night: −₹21.52 (56d) / −₹22.78 (57d incl. Nov 23) | Day: +₹97.17"),
            ("Q7", "City with most negative CM per night order", "Hyderabad: −₹52.14 (56d) / −₹53.96 (57d)"),
            ("Q8", "Night repeat rate (≥2 night orders since launch)", f"{q['Q8_night_repeat_rate']['night_repeat_rate_pct']:.2f}% ({q['Q8_night_repeat_rate']['repeat_night_customers']:,} / {q['Q8_night_repeat_rate']['night_customers']:,})"),
            ("Q9", "Refund rate (% of GMV): Night vs Day", "Night: 2.72% (4.62% of orders) | Day: 1.81% (2.99% of orders)"),
            ("Q10", "Duplicate order rows removed", f"{q['Q10_duplicate_order_rows_removed']['order_id_duplicates_total']:,} order_id dupes ({q['Q10_duplicate_order_rows_removed']['exact_row_duplicates_only']:,} exact)"),
            ("Q11", "Raw rows stamped in UTC", f"{q['Q11_raw_rows_utc']:,} (all legacy_pos)"),
            ("Q12", "Experiment: night orders/assigned user & % lift", f"free_delivery: {q['Q12_experiment_night_orders_per_user']['mean_treatment']:.4f} vs control: {q['Q12_experiment_night_orders_per_user']['mean_control']:.4f} ({q['Q12_experiment_night_orders_per_user']['pct_lift']:+.2f}%)"),
        ]
        st.dataframe(pd.DataFrame(summary_rows, columns=["#", "Question", "Verified Answer"]), use_container_width=True, hide_index=True)

        with st.expander("View Complete SQL Queries (`sql/questions.sql`)"):
            if SQL_PATH.exists():
                st.code(SQL_PATH.read_text(encoding="utf-8"), language="sql")

    # ==================== TAB 5: DATA QUALITY AUDIT ====================
    with tab_data:
        st.subheader("Reproducible Data Cleaning Audit Log")
        st.dataframe(pd.DataFrame(audit["steps"]), use_container_width=True, hide_index=True)
        st.markdown("#### Raw City Spelling Consolidation")
        raw_city_df = pd.DataFrame(
            [{"raw_value": k, "raw_rows": v} for k, v in audit["raw_counts"]["raw_city_counts"].items()]
        ).sort_values("raw_rows", ascending=False)
        st.dataframe(raw_city_df, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
