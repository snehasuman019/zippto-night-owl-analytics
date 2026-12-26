"""
Generate publication-quality PDF deliverables for Zippto Night Owl:
  1. reports/CFO_Memo_1Page.pdf  (strictly 1 crisp executive page)
  2. reports/CFO_Report.pdf      (multi-page executive & technical report with charts + SQL)
"""

from __future__ import annotations

import json
import sqlite3
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "processed" / "zippto.db"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
REPORTS_DIR = PROJECT_ROOT / "reports"
SQL_PATH = PROJECT_ROOT / "sql" / "questions.sql"

NAVY = "#0f172a"
INDIGO = "#4f46e5"
SKY = "#0284c7"
GREEN = "#059669"
RED = "#dc2626"
AMBER = "#d97706"
SLATE = "#475569"
LIGHT_BG = "#f8fafc"
BORDER = "#cbd5e1"


def load_data():
    with open(OUTPUTS_DIR / "analysis_results.json", "r", encoding="utf-8") as f:
        res = json.load(f)
    with open(OUTPUTS_DIR / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    with open(OUTPUTS_DIR / "final_validation.json", "r", encoding="utf-8") as f:
        val = json.load(f)
    conn = sqlite3.connect(DB_PATH)
    try:
        hr_df = pd.read_sql_query("""
            SELECT hour_ist, day_or_night, COUNT(*) AS orders
            FROM orders_delivered
            WHERE is_since_launch = 1
            GROUP BY hour_ist, day_or_night
            ORDER BY hour_ist
        """, conn)
    finally:
        conn.close()
    return res, audit, val, hr_df


def add_header(fig, title: str, subtitle: str = ""):
    fig.text(0.05, 0.945, title, fontsize=17, fontweight="bold", color=NAVY)
    if subtitle:
        fig.text(0.05, 0.918, subtitle, fontsize=9.5, color=SLATE)
    line = plt.Line2D([0.05, 0.95], [0.905, 0.905], color=INDIGO, linewidth=2.0, transform=fig.transFigure)
    fig.add_artist(line)


def add_footer(fig, page_label: str):
    fig.text(0.05, 0.02, "Zippto Night Owl • India AI Open Round 2 Analytics • All figures verified against SQLite DB", fontsize=7.5, color=SLATE)
    fig.text(0.95, 0.02, page_label, fontsize=7.5, color=SLATE, ha="right")


def generate_memo_pdf(res, val):
    out_path = REPORTS_DIR / "CFO_Memo_1Page.pdf"
    with PdfPages(out_path) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")  # A4
        add_header(fig, "CFO DECISION MEMO: ZIPPTO NIGHT OWL", "To: Chief Financial Officer  |  From: Analytics & Data Science  |  Date: 27 December 2026")

        # Decision Banner
        rect = plt.Rectangle((0.05, 0.805), 0.90, 0.082, facecolor="#eef2ff", edgecolor=INDIGO, linewidth=1.2, transform=fig.transFigure)
        fig.add_artist(rect)
        fig.text(0.068, 0.863, "DECISION: RECONFIGURE — Do NOT Expand; Sunset Free Delivery & Rationalize Low-Volume Stores", fontsize=10.5, fontweight="bold", color=INDIGO)
        banner_body = (
            "Night Owl loses INR 21.52/order (56 launch nights; -INR 6.31L) and INR 22.78/order incl. Nov 23 spillover (-INR 6.68L).\n"
            "Do NOT shut down Night Owl outright and do NOT make free delivery permanent. Keep Bengaluru & Mumbai, consolidate\n"
            "Hyderabad & Gurugram (4 -> 2 dark stores/city), and replace blanket free delivery with a minimum order threshold (INR 599+)."
        )
        fig.text(0.068, 0.816, banner_body, fontsize=8.3, color=NAVY, linespacing=1.45)

        # KPI Row
        kpis = [
            ("Night CM / Order (56d)", "-INR 21.52", "vs Day +INR 97.17", RED),
            ("Night Repeat Rate", "85.72%", "7,687 / 8,968 users", GREEN),
            ("Experiment Lift (W9-16)", "+14.85%", "p = 1.66e-10 (SRM OK)", INDIGO),
            ("Week 16 Lift", "-0.03%", "p = 0.994 (Decayed!)", AMBER),
        ]
        for i, (lbl, v, sub, col) in enumerate(kpis):
            x0 = 0.05 + i * 0.229
            box = plt.Rectangle((x0, 0.715), 0.212, 0.072, facecolor=LIGHT_BG, edgecolor=BORDER, linewidth=0.9, transform=fig.transFigure)
            fig.add_artist(box)
            fig.text(x0 + 0.012, 0.768, lbl.upper(), fontsize=6.7, fontweight="bold", color=SLATE)
            fig.text(x0 + 0.012, 0.739, v, fontsize=13.5, fontweight="bold", color=col)
            fig.text(x0 + 0.012, 0.722, sub, fontsize=7.0, color=SLATE)

        # Three Evidence Pillars
        y = 0.685
        fig.text(0.05, y, "THREE PIECES OF EVIDENCE", fontsize=10, fontweight="bold", color=NAVY)
        evidence_blocks = [
            (
                "1. Fixed store overhead — not variable delivery cost — drives losses",
                "Night orders earn +INR 48.71/order BEFORE fixed store costs (INR 113.71 net rev - INR 58 rider - INR 7 packaging). "
                "The INR 2,300/store-night fixed cost turns low-utilization cities negative: Hyderabad (-INR 52.14/ord, 22.6 ord/store-night) "
                "and Gurugram (-INR 50.65, 23.4/sn). Bengaluru (-INR 1.77, 45.0/sn) & Mumbai (-INR 9.41, 40.1/sn) are near the 47.2 break-even.",
            ),
            (
                "2. The +14.85% free-delivery lift is a decaying novelty effect that destroys margin",
                "Randomization passed (SRM p = 0.3389, city balance p = 0.4925). Weekly lift collapsed from +36.57% (W9) to +7.47% (W15, ns) "
                "and -0.03% (W16, p = 0.994). Meanwhile, free delivery eroded CM before store cost by -INR 24.73/order (INR 37.26 vs INR 61.99) "
                "and -INR 12.48 per assigned user. No day-order cannibalization (+0.95%, p = 0.275) and no AOV lift (+0.21%, p = 0.707).",
            ),
            (
                "3. Repeat demand is strong, but SLA optics and refund rates require discipline",
                "85.72% of night customers placed 2+ night orders since launch — real demand worth keeping where store density supports it. "
                "However, night refund rate (2.72% of GMV / 4.62% of orders) is 1.5x day (1.81% / 2.99%), and night's higher on-time % "
                "(80.31% vs 66.58%) reflects a looser 15-min SLA (avg 12.51 min) vs Day's 10-min SLA (avg 9.12 min).",
            ),
        ]
        y -= 0.025
        for heading, body in evidence_blocks:
            fig.text(0.05, y, heading, fontsize=8.8, fontweight="bold", color=INDIGO)
            y -= 0.017
            wrapped = textwrap.fill(body, width=106)
            fig.text(0.05, y, wrapped, fontsize=7.9, color=NAVY, va="top", linespacing=1.35)
            y -= 0.072

        # Embedded Side-by-Side Executive Charts
        ax1 = fig.add_axes([0.07, 0.22, 0.39, 0.19])
        q7 = pd.DataFrame(res["questions"]["Q7_night_cm_by_city"]).sort_values("cm_per_night_order_56d")
        colors = [RED if v < -20 else AMBER for v in q7["cm_per_night_order_56d"]]
        ax1.barh(q7["city"], q7["cm_per_night_order_56d"], color=colors, height=0.55)
        ax1.axvline(0, color=NAVY, linewidth=0.9)
        ax1.set_title("Night CM / Order by City (56d, INR)", fontsize=9, fontweight="bold", color=NAVY)
        ax1.set_xlim(-66, 8)
        for i, (_, row) in enumerate(q7.iterrows()):
            ax1.text(row["cm_per_night_order_56d"] - 1.5, i, f"INR {row['cm_per_night_order_56d']:.2f}", va="center", ha="right", fontsize=7.5, color="white", fontweight="bold")
        ax1.tick_params(labelsize=8)
        ax1.spines[["top", "right"]].set_visible(False)

        ax2 = fig.add_axes([0.55, 0.22, 0.40, 0.19])
        wk = pd.DataFrame(res["experiment_deep_dive"]["weekly_novelty"])
        ax2.plot(wk["week_num"], wk["pct_lift"], marker="o", color=GREEN, linewidth=2.2)
        ax2.axhline(0, color=RED, linestyle="--", linewidth=1.0)
        ax2.fill_between(wk["week_num"], wk["pct_lift"], 0, where=(wk["pct_lift"] >= 0), color=GREEN, alpha=0.12)
        ax2.set_title("Experiment Lift Decay: W9 -> W16 (%)", fontsize=9, fontweight="bold", color=NAVY)
        ax2.set_xlabel("Week", fontsize=7.5)
        ax2.set_ylabel("% Lift vs Control", fontsize=7.5)
        ax2.set_xticks(wk["week_num"])
        ax2.tick_params(labelsize=7.5)
        ax2.spines[["top", "right"]].set_visible(False)

        # Risks & Mitigations
        fig.text(0.05, 0.16, "KEY RISKS & MITIGATIONS", fontsize=9.5, fontweight="bold", color=NAVY)
        risks = (
            "• Churn from ending free delivery: Replace blanket free delivery with an INR 599+ threshold so AOV covers the INR 58 rider cost.\n"
            "• Losing repeat base in Hyderabad/Gurugram: Consolidate 4 -> 2 central dark stores/city (halving fixed cost) before any exit.\n"
            "• Boundary sensitivity: Including the 16 zero-order store-nights on 2026-11-23 shifts Night CM from -INR 21.52 to -INR 22.78/order;\n"
            "  the strategic decision is unchanged under both boundaries."
        )
        fig.text(0.05, 0.142, risks, fontsize=7.9, color=NAVY, va="top", linespacing=1.45)

        add_footer(fig, "1-Page CFO Memo")
        pdf.savefig(fig)
        plt.close(fig)
    print(f"Saved: {out_path}")


def generate_report_pdf(res, audit, val, hr_df):
    out_path = REPORTS_DIR / "CFO_Report.pdf"
    with PdfPages(out_path) as pdf:
        # ---------------- PAGE 1: TITLE & EXECUTIVE SUMMARY ----------------
        fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
        # Dark top hero block
        hero = plt.Rectangle((0.0, 0.72), 1.0, 0.28, facecolor=NAVY, transform=fig.transFigure)
        fig.add_artist(hero)
        fig.text(0.06, 0.895, "ZIPPTO NIGHT OWL", fontsize=26, fontweight="bold", color="white")
        fig.text(0.06, 0.848, "Are Late-Night Orders Making or Losing Money?", fontsize=15, color="#93c5fd", fontweight="bold")
        fig.text(0.06, 0.795, "Executive Analytics Report, Unit Economics, Experiment Readout & Independent Audit", fontsize=10, color="#cbd5e1")
        fig.text(0.06, 0.755, "India AI Open — Round 2, Data Analyst (Gen AI)  |  27 December 2026", fontsize=8.5, color="#94a3b8")

        fig.text(0.06, 0.66, "1. EXECUTIVE SUMMARY", fontsize=13, fontweight="bold", color=NAVY)
        summary = (
            "Zippto introduced midnight-to-4:00 AM IST grocery delivery in Week 9 (28 September 2026) across 16 night-enabled\n"
            "dark stores in four cities (Bengaluru, Mumbai, Gurugram, Hyderabad), while randomly assigning all 42,000 customers\n"
            "to free delivery vs. control.\n\n"
            "• Profitability Verdict: Night operations are UNPROFITABLE overall at -INR 21.52 CM/order across 56 launch nights\n"
            "  (-INR 6.31 lakh total) and -INR 22.78/order if the 16 zero-order store-nights on 2026-11-23 are included (-INR 6.68 lakh).\n"
            "  Day orders earn +INR 97.17/order (+INR 140.30 lakh total).\n\n"
            "• Root Cause: Variable unit economics at night are POSITIVE (+INR 48.71/order before fixed store cost). Losses stem\n"
            "  from INR 2,300/store-night fixed overhead spread over low utilization in Hyderabad (-INR 52.14/ord) and Gurugram\n"
            "  (-INR 50.65/ord). Bengaluru (-INR 1.77/ord) and Mumbai (-INR 9.41/ord) are close to the 47.2 orders/store-night break-even.\n\n"
            "• Experiment Verdict: Randomization passed (SRM p = 0.3389, city balance p = 0.4925). The pooled +14.85% lift in night\n"
            "  orders/assigned user (p = 1.66e-10) is a DECAYING NOVELTY EFFECT — collapsing from +36.57% in Week 9 to -0.03% in\n"
            "  Week 16 (p = 0.994) while destroying -INR 24.73/order in contribution margin before fixed store costs.\n\n"
            "• Recommended Action: Sunset permanent free delivery (test INR 599+ threshold), consolidate Hyderabad & Gurugram\n"
            "  from 4 to 2 dark stores per city, and retain/optimize Bengaluru & Mumbai."
        )
        fig.text(0.06, 0.635, summary, fontsize=9.0, color=NAVY, va="top", linespacing=1.42)

        # Contents box
        cbox = plt.Rectangle((0.06, 0.14), 0.88, 0.16, facecolor=LIGHT_BG, edgecolor=BORDER, linewidth=1.0, transform=fig.transFigure)
        fig.add_artist(cbox)
        fig.text(0.08, 0.272, "REPORT CONTENTS", fontsize=9.5, fontweight="bold", color=INDIGO)
        fig.text(0.08, 0.252,
                 "Page 2  —  Dataset Overview, Cleaning Pipeline & Data Quality Audit\n"
                 "Page 3  —  Official 12 Business Questions & Verified Answers\n"
                 "Page 4  —  Unit Economics, Hourly Distribution & City Profitability Charts\n"
                 "Page 5  —  Experiment Analysis, Statistical Uncertainty & Novelty Decay\n"
                 "Page 6  —  Recommendations, Risks, Limitations & AI Verification Log\n"
                 "Pages 7–8 — Appendix: Complete SQL Queries (sql/questions.sql)",
                 fontsize=8.3, color=NAVY, va="top", linespacing=1.55)
        add_footer(fig, "Page 1")
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------- PAGE 2: DATA QUALITY & CLEANING AUDIT ----------------
        fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
        add_header(fig, "2. DATASET OVERVIEW & DATA-QUALITY AUDIT", "Reproducible ETL implemented in src/cleaning.py -> data/processed/zippto.db")

        fig.text(0.05, 0.87, "Raw vs. Clean Pipeline Steps (Zero Silent Drops)", fontsize=10.5, fontweight="bold", color=NAVY)
        step_rows = [
            ["1. City Spelling", "13 raw values -> 4 canonical (trim, alias map)", "340,249", "102,359", "340,249"],
            ["2. UTC -> IST", "legacy_pos (ISO-8601 'Z') -> Asia/Kolkata", "340,249", "102,224", "340,249"],
            ["3. Deduplicate", "order_id dupes (1,133 exact; 2,569 non-exact)", "340,249", "3,702", "336,547"],
            ["4. Test Orders", "Remove is_test=True (C_TEST_QA, 917 raw)", "336,547", "900", "335,647"],
            ["5. Link Refunds", "Strip '-R', link 10,005 refunds; sep. 8,661 canc.", "335,647", "18,666", "316,981"],
        ]
        ax_t = fig.add_axes([0.05, 0.65, 0.90, 0.20])
        ax_t.axis("off")
        tbl = ax_t.table(
            cellText=step_rows,
            colLabels=["Step", "Issue & Cleaning Method", "Before", "Affected", "After"],
            colWidths=[0.16, 0.48, 0.12, 0.12, 0.12],
            loc="center", cellLoc="left",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(7.7)
        tbl.scale(1, 1.8)
        for (r, c), cell in tbl.get_celld().items():
            cell.set_edgecolor(BORDER)
            if r == 0:
                cell.set_facecolor(NAVY)
                cell.set_text_props(color="white", fontweight="bold")

        fig.text(0.05, 0.61, "Independent Audit Highlights (src/independent_audit.py)", fontsize=10.5, fontweight="bold", color=NAVY)
        audit_text = (
            "• Duplicate Order ID Decomposition (3,702 pairs — 100% classified):\n"
            "    - 1,133 exact identical rows\n"
            "    - 1,022 differing city spelling only\n"
            "    -   775 differing source_system / created_at timezone only (same instant in IST vs UTC)\n"
            "    -   772 differing both city spelling and source_system/timestamp\n"
            "    -     0 pairs with differing financial fields (GMV, discount, delivery_fee, status)\n\n"
            "• Refund Preservation Check:\n"
            "    - All 10,005 unique REFUNDED rows (suffix '-R') matched 100% to DELIVERED parent orders.\n"
            "    - Zero legitimate refund records deleted; refund GMV reconciliation gap = INR 0.000000.\n\n"
            "• Pre-Launch & Boundary Findings:\n"
            "    - All 1,461 unique pre-launch night-hour (00:00–03:59 IST) rows are REFUNDED rows (0 delivered orders pre-launch).\n"
            "    - 2026-11-23 contains 16 zero-order store-nights (INR 36,800 fixed cost). Reported transparently alongside 56d primary.\n\n"
            "• Key Formula (verbatim from cost_sheet.json):\n"
            "    Net Revenue = 22% × (GMV − discount) + delivery_fee   |   Packaging = INR 7/order   |   Night Store = INR 2,300/store-night"
        )
        fig.text(0.05, 0.585, audit_text, fontsize=8.3, color=NAVY, va="top", linespacing=1.45)

        add_footer(fig, "Page 2")
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------- PAGE 3: OFFICIAL 12 ANSWERS ----------------
        fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
        add_header(fig, "3. OFFICIAL 12 BUSINESS QUESTIONS & ANSWERS", "Definitions: Night = 00:00–03:59 IST | Launch = 28 Sep 2026 (W9) | Delivered & Cleaned")

        q = res["questions"]
        qa_rows = [
            ["Q1", "Delivered orders after cleaning (all 16 weeks)", f"{q['Q1_delivered_orders_all_16w']:,}"],
            ["Q2", "Net GMV by city since launch (ranked)", "1. Bengaluru INR 32.12M | 2. Mumbai INR 29.16M\n3. Gurugram INR 17.02M | 4. Hyderabad INR 16.82M"],
            ["Q3", "Share of orders since launch that are night (%)", f"{q['Q3_night_share_since_launch']['night_order_share_pct']:.2f}% (29,343 / 173,726)"],
            ["Q4", "Average order value (GMV): Night vs Day", "Night: INR 475.08 | Day: INR 575.30"],
            ["Q5", "On-time % (SLA: 15m Night vs 10m Day)", "Night: 80.31% (12.51m avg) | Day: 66.58% (9.12m avg)"],
            ["Q6", "CM/order (incl. zero-order store-nights)", "Night: -INR 21.52 (56d) / -INR 22.78 (57d) | Day: +INR 97.17"],
            ["Q7", "City with most negative CM per night order", "Hyderabad: -INR 52.14 (56d) / -INR 53.96 (57d)"],
            ["Q8", "Night repeat rate (>=2 night orders)", f"{q['Q8_night_repeat_rate']['night_repeat_rate_pct']:.2f}% (7,687 / 8,968)"],
            ["Q9", "Refund rate (% of GMV): Night vs Day", "Night: 2.72% (4.62% orders) | Day: 1.81% (2.99% orders)"],
            ["Q10", "Duplicate order rows removed", "3,702 order_id dupes (1,133 exact row dupes)"],
            ["Q11", "Raw rows stamped in UTC", f"{q['Q11_raw_rows_utc']:,} (all legacy_pos)"],
            ["Q12", "Experiment: night orders/user & % lift", "0.7467 vs 0.6501 (+14.85%, 95% CI [+10.3%, +19.4%])"],
        ]
        ax_q = fig.add_axes([0.05, 0.14, 0.90, 0.72])
        ax_q.axis("off")
        qtbl = ax_q.table(
            cellText=qa_rows,
            colLabels=["#", "Business Question", "Verified Answer"],
            colWidths=[0.07, 0.45, 0.48],
            loc="center", cellLoc="left",
        )
        qtbl.auto_set_font_size(False)
        qtbl.set_fontsize(8.1)
        qtbl.scale(1, 2.35)
        for (r, c), cell in qtbl.get_celld().items():
            cell.set_edgecolor(BORDER)
            if r == 0:
                cell.set_facecolor(NAVY)
                cell.set_text_props(color="white", fontweight="bold")
            elif r % 2 == 0:
                cell.set_facecolor(LIGHT_BG)
            if c == 0 and r > 0:
                cell.set_text_props(fontweight="bold", color=INDIGO)

        add_footer(fig, "Page 3")
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------- PAGE 4: UNIT ECONOMICS CHARTS ----------------
        fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
        add_header(fig, "4. UNIT ECONOMICS & HOURLY DEMAND", "Fixed night store overhead (INR 2,300/store-night) drives negative contribution margin")

        # Waterfall
        ax_wf = fig.add_axes([0.08, 0.62, 0.40, 0.23])
        labels = ["Net Rev", "Rider", "Pkg", "Store\n(56d)", "CM/Ord"]
        vals = [113.71, -58.0, -7.0, -70.23, -21.52]
        bottoms = [0, 55.71, 48.71, -21.52, 0]
        heights = [113.71, 58.0, 7.0, 70.23, -21.52]
        cols = [GREEN, RED, RED, RED, INDIGO]
        for i in range(5):
            ax_wf.bar(i, heights[i], bottom=bottoms[i] if i < 4 else 0, color=cols[i], width=0.58)
            y_txt = (bottoms[i] + heights[i] + 3) if vals[i] > 0 else (bottoms[i] - 8 if i < 4 else -29)
            ax_wf.text(i, y_txt, f"{vals[i]:+.1f}", ha="center", fontsize=7.5, fontweight="bold", color=NAVY)
        ax_wf.axhline(0, color=NAVY, linewidth=0.9)
        ax_wf.set_xticks(range(5))
        ax_wf.set_xticklabels(labels, fontsize=7.5)
        ax_wf.set_ylim(-38, 130)
        ax_wf.set_title("Night Unit Economics Waterfall (INR/Ord)", fontsize=9, fontweight="bold", color=NAVY)
        ax_wf.spines[["top", "right"]].set_visible(False)

        # City CM
        ax_c = fig.add_axes([0.55, 0.62, 0.40, 0.23])
        q7 = pd.DataFrame(res["questions"]["Q7_night_cm_by_city"]).sort_values("cm_per_night_order_56d")
        ax_c.bar(q7["city"], q7["cm_per_night_order_56d"], color=[RED, RED, AMBER, AMBER], width=0.55)
        ax_c.axhline(0, color=NAVY, linewidth=0.9)
        ax_c.set_ylim(-64, 8)
        for i, (_, row) in enumerate(q7.iterrows()):
            ax_c.text(i, row["cm_per_night_order_56d"] - 4.5, f"{row['cm_per_night_order_56d']:.2f}", ha="center", fontsize=7.5, fontweight="bold", color=NAVY)
        ax_c.set_title("Night CM / Order by City (56d, INR)", fontsize=9, fontweight="bold", color=NAVY)
        ax_c.tick_params(axis="x", labelsize=7.5)
        ax_c.spines[["top", "right"]].set_visible(False)

        # Hourly Distribution
        ax_h = fig.add_axes([0.08, 0.30, 0.87, 0.23])
        hr_colors = [INDIGO if h < 4 else SKY for h in hr_df["hour_ist"]]
        ax_h.bar(hr_df["hour_ist"], hr_df["orders"], color=hr_colors, width=0.72)
        ax_h.set_xticks(range(24))
        ax_h.set_xlabel("Hour of Day (IST)  —  Indigo = Night (00:00–03:59)  |  Blue = Day", fontsize=8)
        ax_h.set_ylabel("Delivered Orders", fontsize=8)
        ax_h.set_title("Hourly Order Distribution Since Launch (IST, n = 173,726)", fontsize=9.5, fontweight="bold", color=NAVY)
        ax_h.spines[["top", "right"]].set_visible(False)

        # City Table
        ax_ct = fig.add_axes([0.05, 0.08, 0.90, 0.16])
        ax_ct.axis("off")
        ct_rows = [
            [r["city"], f"{r['n_orders']:,}", f"{r['orders_per_store_night_56d']:.2f}", f"INR {r['cm_before_store']:.2f}", f"INR {r['store_per_ord_56d']:.2f}", f"INR {r['cm_56d']:.2f}", f"INR {r['cm_57d']:.2f}"]
            for r in val["checks"]["Q7_city_cm_consistency"]["city_table"]
        ]
        ctbl = ax_ct.table(
            cellText=ct_rows,
            colLabels=["City", "Night Orders", "Ord / Store-Night", "CM pre-Store", "Store Cost (56d)", "CM/Ord (56d)", "CM/Ord (57d)"],
            loc="center", cellLoc="center",
        )
        ctbl.auto_set_font_size(False)
        ctbl.set_fontsize(7.8)
        ctbl.scale(1, 1.8)
        for (r, c), cell in ctbl.get_celld().items():
            cell.set_edgecolor(BORDER)
            if r == 0:
                cell.set_facecolor(NAVY)
                cell.set_text_props(color="white", fontweight="bold")

        add_footer(fig, "Page 4")
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------- PAGE 5: EXPERIMENT & NOVELTY DECAY ----------------
        fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
        add_header(fig, "5. FREE-DELIVERY EXPERIMENT & NOVELTY DECAY", "Intention-to-Treat Analysis • All 42,000 Assigned Users • Verified via Welch & Bootstrap CI")

        exp_dd = res["experiment_deep_dive"]
        q12 = res["questions"]["Q12_experiment_night_orders_per_user"]
        wk = pd.DataFrame(exp_dd["weekly_novelty"])
        wk["ci_lo_pct"] = 100.0 * wk["ci95_low"] / wk["control_per_user"]
        wk["ci_hi_pct"] = 100.0 * wk["ci95_high"] / wk["control_per_user"]

        ax_n = fig.add_axes([0.08, 0.56, 0.86, 0.28])
        ax_n.errorbar(
            wk["week_num"], wk["pct_lift"],
            yerr=[wk["pct_lift"] - wk["ci_lo_pct"], wk["ci_hi_pct"] - wk["pct_lift"]],
            fmt="-o", color=GREEN, ecolor=SLATE, elinewidth=1.4, capsize=4, linewidth=2.4, markersize=7,
            label="Weekly % Lift ± 95% CI",
        )
        ax_n.axhline(0, color=RED, linestyle="--", linewidth=1.2, label="Zero Lift")
        for _, r in wk.iterrows():
            ax_n.text(r["week_num"], r["ci_hi_pct"] + 2.0, f"{r['pct_lift']:+.1f}%", ha="center", fontsize=7.5, fontweight="bold", color=NAVY)
        ax_n.set_xticks(wk["week_num"])
        ax_n.set_xlabel("Week (Launch = Week 9)", fontsize=8.5)
        ax_n.set_ylabel("% Lift in Night Orders / Assigned User", fontsize=8.5)
        ax_n.set_title("Weekly Novelty Decay: Free Delivery vs. Control (W9 -> W16)", fontsize=10, fontweight="bold", color=NAVY)
        ax_n.legend(fontsize=8, loc="upper right")
        ax_n.spines[["top", "right"]].set_visible(False)

        ax_et = fig.add_axes([0.05, 0.22, 0.90, 0.26])
        ax_et.axis("off")
        et_rows = [
            ["Randomization SRM (50/50)", "21,098 (50.23%)", "20,902 (49.77%)", "chi2 = 0.915", "0.3389 (PASS)"],
            ["City Balance Test", "4 cities balanced", "4 cities balanced", "dof = 3", "0.4925 (PASS)"],
            ["Night Orders / User (ITT)", f"{q12['mean_treatment']:.4f}", f"{q12['mean_control']:.4f}", f"+{q12['pct_lift']:.2f}%", f"{q12['p_value']:.2e}"],
            ["Day Orders / User (Cannibalization)", f"{exp_dd['day_orders_per_user_cannibalization']['mean_treatment']:.4f}", f"{exp_dd['day_orders_per_user_cannibalization']['mean_control']:.4f}", f"{exp_dd['day_orders_per_user_cannibalization']['pct_lift']:+.2f}%", f"{exp_dd['day_orders_per_user_cannibalization']['p_value']:.4f} (ns)"],
            ["Night AOV (GMV)", f"INR {exp_dd['night_order_aov']['mean_treatment']:.2f}", f"INR {exp_dd['night_order_aov']['mean_control']:.2f}", f"{exp_dd['night_order_aov']['pct_lift']:+.2f}%", f"{exp_dd['night_order_aov']['p_value']:.4f} (ns)"],
            ["Night CM / Order (pre-store)", f"INR {exp_dd['night_order_cm_before_store']['mean_treatment']:.2f}", f"INR {exp_dd['night_order_cm_before_store']['mean_control']:.2f}", f"INR {exp_dd['night_order_cm_before_store']['diff']:+.2f}", "< 1e-12"],
            ["Night CM / User (pre-store)", f"INR {exp_dd['night_cm_before_store_per_user']['mean_treatment']:.2f}", f"INR {exp_dd['night_cm_before_store_per_user']['mean_control']:.2f}", f"INR {exp_dd['night_cm_before_store_per_user']['diff']:+.2f}", "< 1e-12"],
        ]
        etbl = ax_et.table(
            cellText=et_rows,
            colLabels=["Metric", "free_delivery", "control", "Diff / Lift", "p-value"],
            colWidths=[0.32, 0.17, 0.17, 0.16, 0.18],
            loc="center", cellLoc="center",
        )
        etbl.auto_set_font_size(False)
        etbl.set_fontsize(7.6)
        etbl.scale(1, 1.9)
        for (r, c), cell in etbl.get_celld().items():
            cell.set_edgecolor(BORDER)
            if r == 0:
                cell.set_facecolor(NAVY)
                cell.set_text_props(color="white", fontweight="bold")
            elif r % 2 == 0:
                cell.set_facecolor(LIGHT_BG)

        fig.text(0.05, 0.15, "Independent Bootstrap Verification (2,000 resamples, seed=42):", fontsize=9, fontweight="bold", color=INDIGO)
        fig.text(0.05, 0.125, "Pooled % Lift = +14.85%  |  Welch 95% CI = [+10.30%, +19.41%]  |  Bootstrap 95% CI = [+10.10%, +19.93%].", fontsize=8.3, color=NAVY)
        add_footer(fig, "Page 5")
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------- PAGE 6: RECOMMENDATIONS, RISKS & AI LOG ----------------
        fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
        add_header(fig, "6. RECOMMENDATIONS, LIMITATIONS & AI JUDGMENT", "Evidence-based action plan + honest AI verification log")

        sections = [
            ("BUSINESS RECOMMENDATIONS", [
                "1. Discontinue permanent blanket free delivery immediately. Replace with an INR 599+ minimum order threshold so incremental AOV offsets the INR 58 night rider cost.",
                "2. Consolidate Hyderabad and Gurugram night hubs (4 -> 2 dark stores per city). Halving fixed overhead moves both cities toward the 47.2 orders/store-night break-even without abandoning repeat users.",
                "3. Retain and optimize Bengaluru (44.96 ord/sn) and Mumbai (40.06 ord/sn). Small conversion gains turn both cities contribution-margin positive.",
                "4. Investigate night refund drivers (2.72% of GMV vs 1.81% day) and report On-Time % alongside SLA targets (15m Night vs 10m Day).",
            ]),
            ("RISKS & LIMITATIONS", [
                "• Observation window: Only 8 post-launch weeks; long-term LTV effects beyond Week 16 are unobserved.",
                "• Margin assumption: cost_sheet.json applies a flat 22% gross margin; SKU mix differences between night snacks and day groceries may shift true margin.",
                "• Shared labor: Fixed night store cost (INR 2,300/night) ignores any early-morning replenishment performed by night staff.",
                "• Spillover date: 2026-11-23 has 16 zero-order store-nights (INR 36,800), reported transparently in both 56d and 57d calculations.",
            ]),
            ("AI USAGE, VERIFICATION & REAL MISTAKES CAUGHT", [
                "• Where AI assisted: Inspection scaffolding, SQLite schema/indexing, SQL drafting, statistical helpers, Streamlit dashboard, and report layout.",
                "• How verified: Hard assertions in src/cleaning.py, independent raw-to-DB re-derivation in src/independent_audit.py (gap = INR 0.00), and 6 passing pytest tests.",
                "• Actual AI Mistake #1 (Caught & Fixed): Naive refund matching (`ref.order_id.isin(non_ref.order_id)`) falsely reported 0 / 10,128 matches because it missed the '-R' suffix (e.g., O0306630-R). Inspecting sample rows immediately caught it, restoring 100% linkage (10,005 / 10,005 unique refunds).",
                "• Actual AI Mistake #2 (Caught & Fixed): Importing statsmodels.api in Python 3.13 failed due to SciPy's removed _lazywhere helper. Replaced with exact closed-form scipy.stats two-proportion z-test and Wilson 95% CIs.",
                "• Proactive Trap Avoided: Calling df.drop_duplicates() would have removed only 1,133 rows, missing 2,569 true duplicate order_ids caused by differing city spellings and UTC/IST source-system copies.",
            ]),
        ]
        y = 0.86
        for heading, bullets in sections:
            fig.text(0.05, y, heading, fontsize=10.5, fontweight="bold", color=INDIGO)
            y -= 0.025
            for b in bullets:
                wrapped = textwrap.fill(b, width=102)
                fig.text(0.05, y, wrapped, fontsize=8.3, color=NAVY, va="top", linespacing=1.38)
                y -= 0.020 * (wrapped.count("\n") + 1) + 0.012
            y -= 0.025

        add_footer(fig, "Page 6")
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------- PAGES 7+: SQL APPENDIX ----------------
        sql_lines = SQL_PATH.read_text(encoding="utf-8").splitlines()
        chunk_size = 62
        page_num = 7
        for start in range(0, len(sql_lines), chunk_size):
            chunk = "\n".join(sql_lines[start:start + chunk_size])
            fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
            add_header(fig, f"APPENDIX: SQL QUERIES (sql/questions.sql)", f"Lines {start + 1}–{min(start + chunk_size, len(sql_lines))} of {len(sql_lines)}")
            fig.text(0.05, 0.88, chunk, fontsize=6.4, fontfamily="monospace", color=NAVY, va="top", linespacing=1.28)
            add_footer(fig, f"Page {page_num}")
            pdf.savefig(fig)
            plt.close(fig)
            page_num += 1

    print(f"Saved: {out_path} ({page_num - 1} pages)")


if __name__ == "__main__":
    res, audit, val, hr_df = load_data()
    generate_memo_pdf(res, val)
    generate_report_pdf(res, audit, val, hr_df)
