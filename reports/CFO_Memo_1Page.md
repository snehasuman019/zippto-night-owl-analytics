# One-Page CFO Memo: Zippto Night Owl

**To:** Chief Financial Officer, Zippto  
**From:** Analytics & Data Science  
**Date:** 27 December 2026  
**Subject:** Night Owl Profitability & Free-Delivery Experiment — **Decision Recommendation**

---

## Decision: **RECONFIGURE — Do NOT Expand; Sunset Free Delivery & Rationalize Low-Volume Night Stores**

Zippto Night Owl is **losing money overall (−₹21.52/order on 56 launch nights; −₹22.78/order incl. the Nov 23 spillover date)**, totaling **−₹6.31 lakh to −₹6.68 lakh** over 8 weeks. However, shutting down the entire program would destroy a near-breakeven, high-repeat channel in Bengaluru and Mumbai. **Do not shut down Night Owl outright, and do not make free delivery permanent.** Instead:

1. **End permanent free delivery immediately** (saves ~₹24.73/order in margin erosion with zero sustained Week 16 volume lift).
2. **Pause or consolidate night operations in Hyderabad and Gurugram** (cut/consolidate from 4 night stores per city to 1–2 high-density hubs, or shift to weekend-only / higher minimum order value).
3. **Keep & optimize Bengaluru and Mumbai** (45.0 and 40.1 orders/store-night vs **~47.2 break-even orders/store-night**).

---

## Three Pieces of Evidence

1. **Fixed store overhead — not variable delivery cost — drives night losses:**  
   Night orders generate **+₹48.71/order** before fixed store costs (`₹113.71` net revenue − `₹58.00` rider − `₹7.00` packaging). The **₹2,300/store-night fixed cost** pushes unit economics negative at low utilization (`₹70.23/order` across 896 store-nights; `₹71.49/order` incl. 16 zero-order store-nights on Nov 23).
   - **Hyderabad:** **−₹52.14/order** (56d) / **−₹53.96** (57d) — ~22.6 orders/store-night
   - **Gurugram:** **−₹50.65/order** (56d) / **−₹52.41** (57d) — ~23.4 orders/store-night
   - **Mumbai:** **−₹9.41/order** (56d) / **−₹10.43** (57d) — ~40.1 orders/store-night
   - **Bengaluru:** **−₹1.77/order** (56d) / **−₹2.68** (57d) — ~45.0 orders/store-night

2. **The +14.85% free-delivery experiment lift is a decaying novelty effect that destroys margin:**  
   Randomization passed (`SRM p = 0.3389`, `city balance p = 0.4925`). While headline 8-week night orders/user rose **+14.85%** (`0.7467` vs `0.6501`, 95% CI `[+10.30%, +19.41%]`, `p = 1.66e-10`), the weekly lift **collapsed from +36.57% in Week 9 to −0.03% in Week 16 (`p = 0.994`)**. Meanwhile, free delivery slashed contribution margin before store cost by **−₹24.73/order** (`₹37.26` vs `₹61.99`) and **−₹12.48/assigned user**.

3. **Retention signal is real — but SLA and refund risk require tighter controls:**  
   **85.72%** of night customers (`7,687 / 8,968`) placed 2+ night orders in 8 weeks, showing genuine repeat demand. However, night refund rate (**2.72% of GMV / 4.62% of orders**) is **1.5× day rate** (`1.81% / 2.99%`), and night's higher on-time % (**80.31% vs 66.58%**) reflects a **looser 15-min SLA** (actual avg `12.51 min` vs `9.12 min` day).

---

## Key Risks & Mitigations

- **Customer churn from removing free delivery:** Replace blanket free delivery with a **minimum order threshold (e.g., ₹599+)** or **subscription perk** so AOV covers rider cost.
- **Losing high-repeat users in Hyderabad/Gurugram:** Consolidate from 4 stores → 2 central dark stores per city (halving fixed cost from ₹9,200 → ₹4,600/night/city) before exiting.
- **Spillover/boundary sensitivity:** Including the 16 zero-order store-nights on `2026-11-23` worsens Night CM from **−₹21.52** to **−₹22.78/order** (₹36,800 extra fixed cost). Recommendation holds under both boundaries.
