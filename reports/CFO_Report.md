# Zippto Night Owl: Are Late-Night Orders Making or Losing Money?

**Executive Analytics Report & Technical Documentation**  
*India AI Open — Round 2, Data Analyst (Gen AI)*

---

## 1. Executive Summary

Zippto launched midnight-to-4:00 AM IST grocery delivery in Week 9 (**28 September 2026**) across 16 night-enabled dark stores in 4 cities (4 per city) and simultaneously ran a 50/50 randomized free-delivery experiment across all **42,000** customers.

- **Bottom-line answer:** **Night operations are currently unprofitable**, generating **−₹21.52 contribution margin per order** across the 56-night launch window (W9–W16: **−₹6.31 lakh** total) and **−₹22.78/order** if the partial spillover date `2026-11-23` (16 zero-order store-nights = ₹36,800) is included (**−₹6.68 lakh** total). By contrast, Day orders earn **+₹97.17/order** (**+₹140.30 lakh** total).
- **Root cause:** Variable unit economics at night are **positive (+₹48.71/order before fixed store cost)**. Losses are driven by **₹2,300/store-night fixed overhead** spread over low utilization in **Hyderabad (−₹52.14/order 56d)** and **Gurugram (−₹50.65/order 56d)**. **Bengaluru (−₹1.77/order)** and **Mumbai (−₹9.41/order)** are close to break-even (~**47.2 orders/store-night**).
- **Free-delivery experiment:** Passed randomization checks (**SRM p = 0.3389**, **city balance p = 0.4925**). Headline lift of **+14.85%** night orders/assigned user (`p = 1.66e-10`) is **entirely eroded by novelty decay** (**+36.57%** in Week 9 → **−0.03%** in Week 16, `p = 0.994`), while costing **−₹24.73/order** in lost delivery fees and margin.

---

## 2. Dataset Overview

| File | Rows | Cols | Key Notes |
|---|---:|---:|---|
| `orders.csv` | 340,249 | 15 | Raw orders over 16 weeks starting `2026-08-03` (+36 spillover rows on `2026-11-23`) |
| `customers.csv` | 42,000 | 3 | Clean master (`Bengaluru`: 14,374, `Mumbai`: 12,641, `Gurugram`: 7,527, `Hyderabad`: 7,458) |
| `stores.csv` | 28 | 3 | 7 per city; **4 night-enabled per city (16 total)** |
| `riders.csv` | 240 | 2 | 60 per city |
| `experiment_assignment.csv` | 42,000 | 3 | 1:1 with `customers.csv`; `free_delivery`: 21,098, `control`: 20,902, all `2026-09-28` |
| `cost_rider_by_hour.csv` | 24 | 2 | `0–3`: ₹58, `4–5` & `22–23`: ₹42, `6–21`: ₹34 |
| `cost_sheet.json` | — | — | `gross_margin_on_goods`: **0.22**, `packaging`: **₹7.00**, `night_store_cost`: **₹2,300/store-night** |

**Important cost formula (verbatim from `cost_sheet.json`):**  
`Net revenue = 22% of (GMV - discount) + delivery fee`

---

## 3. Data-Quality Report & Cleaning Methodology

Implemented reproducibly in [`src/cleaning.py`](../src/cleaning.py) with automated assertions and exported to SQLite ([`data/processed/zippto.db`](../data/processed/zippto.db)) and [`outputs/cleaning_audit.json`](../outputs/cleaning_audit.json).

| Step | Issue Identified | Cleaning Method | Rows Before | Rows Affected | Rows After |
|---|---|---|---:|---:|---:|
| 1 | Inconsistent city spellings, aliases, casing & trailing spaces (13 raw values → 4 canonical) | Trim whitespace, lowercase, map aliases (`BLR`/`Bangalore` → `Bengaluru`, `Bombay` → `Mumbai`, `Gurgaon` → `Gurugram`, `Hyd` → `Hyderabad`) | 340,249 | 102,359 | 340,249 |
| 2 | Mixed UTC (`legacy_pos`, ISO-8601 `Z`) and naive IST (`app`) timestamps | Parse `legacy_pos` as UTC → convert to `Asia/Kolkata` (+05:30) → strip tzinfo; parse `app` as naive IST | 340,249 | 102,224 | 340,249 |
| 3 | Duplicate `order_id` rows (1,133 exact row duplicates; **3,702** duplicate `order_id`s caused by differing city spellings & UTC/IST representations) | Deduplicate on `order_id` preferring `source_system='app'` deterministically. Verified **0 GMV conflicts** across pairs | 340,249 | 3,702 | 336,547 |
| 4 | Internal QA test orders (`is_test=True`, `customer_id='C_TEST_QA'`) | Remove test orders (917 raw rows; 900 unique post-dedup). Verified 100% FK match to `customers` & `experiment_assignment` | 336,547 | 900 | 335,647 |
| 5 | Negative refund rows (`-R` suffix on `order_id`) & cancelled orders | Preserve all **10,005** unique refunds in `refunds_clean`, strip `-R` to link **100%** to `DELIVERED` parent orders, aggregate `refund_amount_inr` onto `orders_delivered`, separate **8,661** cancelled orders | 335,647 | 18,666 | **316,981** |

**Key integrity finding:** Pre-launch night-hour (`00:00–03:59 IST`) rows (`1,461` unique) are **100% `REFUNDED` rows**, with **0** delivered night orders before `2026-09-28`. All **29,343** delivered night orders come strictly from the 16 `night_enabled=True` stores.

---

## 4. Official 12 Business Questions & Verified Answers

All SQL queries are stored verbatim in [`sql/questions.sql`](../sql/questions.sql).

| # | Business Question | Verified Answer |
|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| **Q2** | Net GMV (GMV − refunds) by city since launch (ranked) | 1. **Bengaluru:** ₹32,123,771.74 (58,749 orders)<br>2. **Mumbai:** ₹29,164,027.49 (53,326 orders)<br>3. **Gurugram:** ₹17,017,372.66 (31,009 orders)<br>4. **Hyderabad:** ₹16,815,852.52 (30,642 orders) |
| **Q3** | Night order share since launch (%) | **16.89%** (**29,343** night / **173,726** total delivered orders) |
| **Q4** | Average order value (GMV) since launch | **Night:** ₹475.08 (net GMV: ₹462.16)<br>**Day:** ₹575.30 (net GMV: ₹564.89) |
| **Q5** | On-time % since launch (within promised minutes) | **Night:** **80.31%** (avg 12.51m vs **15m SLA**)<br>**Day:** **66.58%** (avg 9.12m vs **10m SLA**) |
| **Q6** | Contribution margin per order since launch (incl. zero-order store-nights) | **Night:** **−₹21.52** (56 nights, ₹2.061M fixed) / **−₹22.78** (57 nights incl. Nov 23, ₹2.098M fixed)<br>**Day:** **+₹97.17** |
| **Q7** | City with most negative CM per night order | **Hyderabad:** **−₹52.14** (56d) / **−₹53.96** (57d)<br>*(Gurugram: −₹50.65 / −₹52.41; Mumbai: −₹9.41 / −₹10.43; Bengaluru: −₹1.77 / −₹2.68)* |
| **Q8** | Night repeat rate (≥2 night orders since launch) | **85.72%** (**7,687** / **8,968** night customers) |
| **Q9** | Refund rate (% of GMV) since launch | **Night:** **2.72%** of GMV (4.62% of orders; ₹378,998.28)<br>**Day:** **1.81%** of GMV (2.99% of orders; ₹1,503,782.75) |
| **Q10** | Duplicate order rows removed | **3,702** `order_id` duplicates (3,579 non-refund, 123 refund; only 1,133 were exact row duplicates) |
| **Q11** | Raw rows stamped in UTC | **102,224** (100% of `source_system = 'legacy_pos'`) |
| **Q12** | Experiment: night orders per assigned user & % lift | **`free_delivery`:** **0.7467** (15,754 / 21,098)<br>**`control`:** **0.6501** (13,589 / 20,902)<br>**Lift:** **+14.85%** (95% CI: `[+10.30%, +19.41%]`, Welch's `p = 1.66e-10`) |

---

## 5. Unit Economics Analysis

| Component (₹ / order, since launch) | Night (56d primary) | Night (57d incl. Nov 23) | Day |
|---|---:|---:|---:|
| Gross GMV (AOV) | ₹475.08 | ₹475.08 | ₹575.30 |
| Net Revenue (`22% × (GMV − disc) + fee`) | ₹113.71 | ₹113.71 | ₹138.99 |
| Rider Cost | −₹58.00 | −₹58.00 | −₹34.81 |
| Packaging Cost | −₹7.00 | −₹7.00 | −₹7.00 |
| **CM before Fixed Store Cost** | **+₹48.71** | **+₹48.71** | **+₹97.17** |
| Allocated Night Store Cost | −₹70.23 | −₹71.49 | ₹0.00 |
| **Contribution Margin / Order** | **−₹21.52** | **−₹22.78** | **+₹97.17** |
| *(Sensitivity: CM after refunded goods margin)* | *−₹24.36* | *−₹25.62* | *+₹94.88* |

**Break-even volume per store-night:** `₹2,300 / ₹48.71 ≈ 47.2 delivered orders/store-night`.
- Bengaluru: `45.0` orders/store-night (almost break-even!)
- Mumbai: `40.1` orders/store-night
- Gurugram: `23.4` orders/store-night
- Hyderabad: `22.6` orders/store-night

---

## 6. Experiment Analysis & Statistical Uncertainty (ITT)

- **Randomization Balance:**
  - Sample Ratio Mismatch (SRM) chi-square test (50/50 expected): `free_delivery = 21,098 (50.23%)`, `control = 20,902 (49.77%)`, `χ² = 0.915`, **`p = 0.3389`** → **PASS**.
  - City balance chi-square test: **`p = 0.4925`** → **PASS**.
- **Core ITT Effects (all 42,000 assigned users):**
  - Night orders / assigned user: `0.7467` vs `0.6501` (**+14.85%**, 95% CI `[+10.30%, +19.41%]`, Welch's `p = 1.66e-10`; Mann-Whitney confirmed).
  - Day orders / assigned user (cannibalization check): `3.4539` vs `3.4213` (**+0.95%**, `p = 0.2752` → **no statistically significant cannibalization**).
  - Night AOV: `₹475.54` vs `₹474.54` (**+0.21%**, `p = 0.7072` → **no basket-size effect**).
  - Night CM before store cost / order: **`₹37.26` vs `₹61.99`** (**−₹24.73/order**, `p ≈ 0`).
  - Night CM before store cost / assigned user: **`₹27.82` vs `₹40.30`** (**−₹12.48/user**, `p ≈ 0`).
- **Weekly Novelty Decay (W9 → W16):**

| Week | Treatment Orders/User | Control Orders/User | % Lift | Welch p-value |
|---:|---:|---:|---:|---:|
| 9 | 0.1084 | 0.0794 | **+36.57%** | `< 1e-12` |
| 10 | 0.1003 | 0.0789 | **+27.19%** | `1.31e-10` |
| 11 | 0.0954 | 0.0851 | **+12.05%** | `0.0023` |
| 12 | 0.0904 | 0.0790 | **+14.42%** | `0.0004` |
| 13 | 0.0883 | 0.0801 | **+10.19%** | `0.0112` |
| 14 | 0.0917 | 0.0815 | **+12.51%** | `0.0017` |
| 15 | 0.0880 | 0.0819 | **+7.47%** | `0.0620` *(ns)* |
| 16 | 0.0842 | 0.0843 | **−0.03%** | `0.9940` *(ns)* |

**Conclusion:** The Week 9–10 surge inflated the pooled 8-week average. By Week 16, free delivery produces **zero statistically detectable incremental demand** while destroying margin on every order.

---

## 7. Business Recommendations

1. **Discontinue permanent blanket free delivery** immediately; replace with a **₹599+ free-delivery threshold** to lift AOV and cover the ₹58 rider cost.
2. **Consolidate Hyderabad and Gurugram night hubs** (4 → 2 dark stores per city), cutting fixed night cost in half and pushing orders/store-night above the **47.2 break-even threshold**.
3. **Investigate night refund drivers** (2.72% GMV vs 1.81% day) — late-night picking accuracy and cold-chain substitutions are likely low-hanging margin recovery levers.
4. **Do not report raw On-Time % without SLA context** — Night's 80.31% vs Day's 66.58% is driven by a looser 15-min SLA vs 10-min Day SLA.

---

## 8. Risks & Limitations

- Dataset covers **8 post-launch weeks**; longer-term customer lifetime value (LTV) beyond W16 is unobserved.
- `cost_sheet.json` uses a flat 22% gross margin; SKU-level mix differences between night snacks/beverages and day groceries could shift actual night margin.
- Fixed cost allocation ignores potential cross-utilization of night store staff for early-morning replenishment.

---

## 9. AI Usage & Verification Log (Phase 8)

- **Where AI assisted:** Generating exploratory inspection scripts, SQLite schema/indexing, exact SQL query scaffolding, statistical helper functions, Streamlit layout, and report drafting.
- **How outputs were verified:** Every cleaning step contains hard `assert` checks (0 unmapped cities, 0 null timestamps, 0 duplicate `order_id`s, 100% refund linkage, exact financial reconciliation). All key findings were cross-checked directly via SQLite queries and automated pytest assertions (`tests/test_pipeline.py`).
- **Actual AI mistakes discovered & corrected during this project:**
  1. **Naive refund matching missed `-R` suffix:** Initial Phase 1 inspection checked `ref['order_id'].isin(non_ref['order_id'])`, falsely returning `0 / 10,128` matches. Inspecting raw sample rows immediately revealed the `-R` suffix (`O0306630-R`), fixing linkage to **100% (10,005 / 10,005 unique refunds)**.
  2. **Library compatibility error in Python 3.13:** Initial `src/analysis.py` imported `statsmodels.api`, which crashed due to a `scipy._lib._util._lazywhere` removal in newer SciPy. Replaced with transparent, exact closed-form `scipy.stats` two-proportion z-test and Wilson score 95% confidence intervals.
  3. **Exact deduplication trap caught proactively:** Verified that `df.drop_duplicates()` removes only **1,133** rows, missing **2,569** true duplicate `order_id`s caused by differing city spellings and UTC/IST source-system copies.
