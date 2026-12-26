# Independent Analytical Audit — Zippto Night Owl

**Audit Date:** 27 December 2026  
**Audit Script:** [`src/independent_audit.py`](../src/independent_audit.py)  
**Machine-Readable Evidence:** [`outputs/final_validation.json`](final_validation.json)  
**Overall Status:** **PASS** (all 8 verification checks reconciled against raw CSVs & SQLite DB with documented boundary notes)

---

## Summary Matrix

| # | Audit Item | Status | Evidence / Finding |
|---|---|---|---|
| 1 | **Q5:** `promised_minutes` source & on-time calculation | **PASS** | Explicit raw column: strictly `15 min` for all 29,343 night orders, `10 min` for all 144,383 day orders. |
| 2 | **Q10:** `3,702` duplicate `order_id`s vs `1,133` exact rows & refund safety | **PASS** | Exact partition: `1,133` identical + `1,022` diff city + `775` diff source/ts + `772` both + `0` financial conflicts. `0` missing unique refunds; `₹0.00` GMV diff. |
| 3 | **Q6:** Zero-order store-nights & cost allocation exactly once | **PASS** | Fixed cost reconciliation gap = **`₹0.000000`**. `56d = ₹2,060,800` (`−₹21.52/ord`); `57d = ₹2,097,600` (`−₹22.78/ord`). |
| 4 | **Q12:** Experiment assignment, denominators, lift, CIs & novelty | **PASS** | `n = 42,000` (100% matched), SRM `p = 0.3389`, Welch `t = 6.3914`, `p = 1.6610e-10`, bootstrap 95% CI `[+10.10%, +19.93%]`. |
| 5 | **Q7:** City-level CM consistency | **PASS** | City totals sum to overall Q6 Night total within **`₹0.01`** rounding. Worst city = **Hyderabad** under both 56d & 57d. |
| 6 | Reconciliation of all 12 official answers vs DB & SQL | **PASS** | Q1–Q12 independently re-queried against `zippto.db`; every figure matches `analysis_results.json`. |
| 7 | Dashboard parity vs `analysis_results.json` | **PASS** | `app.py` queries `zippto.db` directly for filtered KPIs/charts and reads `analysis_results.json` directly for official Q1–Q12 and experiment tables. |
| 8 | CFO recommendation grounded in actual findings | **PASS** | Recommendation ("reconfigure: end free delivery, consolidate Hyderabad/Gurugram hubs, keep Bengaluru/Mumbai") follows directly from unit-economics and novelty-decay evidence. |

---

## Detailed Findings & Notes

### 1. Q5 — `promised_minutes` Field Verification
- `promised_minutes` is a **raw input column** in `orders.csv` (not inferred or hardcoded).
- Distribution across all post-launch delivered orders (`173,726`):
  - **Night (`29,343`):** 100% have `promised_minutes = 15`. Actual delivery: min `4.0`, avg **`12.51`**, max `27.0` min.
  - **Day (`144,383`):** 100% have `promised_minutes = 10`. Actual delivery: min `4.0`, avg **`9.12`**, max `25.0` min.
- Boundary check (`<=` vs `<`):
  - **Night:** `71.66%` strictly `< 15 min` + `8.65%` exactly `= 15 min` = **`80.31%`** on-time.
  - **Day:** `55.62%` strictly `< 10 min` + `10.96%` exactly `= 10 min` = **`66.58%`** on-time.
- *Takeaway:* Comparing raw on-time % across Night vs Day is misleading without stating the 15-min vs 10-min SLA difference.

### 2. Q10 — Duplicate `order_id` Breakdown & Refund Preservation
- Raw `orders.csv` has **3,702** duplicate `order_id` records (`1,133` exact row duplicates + `2,569` non-exact duplicates).
- Pair-by-pair classification across all 3,702 duplicate `order_id`s:
  - `exact_identical`: **1,133**
  - `diff_city_only`: **1,022**
  - `diff_source_ts_only`: **775** (same instant represented in naive IST vs UTC `Z`)
  - `diff_city_and_source_ts`: **772**
  - `diff_financial_or_other`: **0** *(zero conflicts in `gmv`, `discount`, `delivery_fee`, `status`, `customer_id`, `store_id`, `rider_id`, `promised_minutes`, `is_test`)*
- Total sum: `1,133 + 1,022 + 775 + 772 = 3,702` (**100% accounted for**).
- Refund verification: **0** unique refund records missing (`10,005 / 10,005` preserved in `refunds_clean` and linked to `DELIVERED` parent orders via `-R` stripping). Sum of `refund_gmv` in `orders_delivered` minus sum of raw unique refund `gmv` = **`₹0.000000`**.

### 3. Q6 — Store-Night Fixed Cost Allocation
- `16` night-enabled stores × `₹2,300/store-night`:
  - **56 launch nights (`2026-09-28` to `2026-11-22`, W9–W16):** `896` store-nights = **`₹2,060,800.00`** (`0` zero-order store-nights) → **CM = `−₹21.52/order`**.
  - **57 nights (incl. `2026-11-23` spillover):** `912` store-nights = **`₹2,097,600.00`** (`16` zero-order store-nights = `₹36,800.00`) → **CM = `−₹22.78/order`**.
- **Exact reconciliation:** `SUM(night_store_cost_allocated)` on `orders_delivered` (`₹2,060,800.00`) + unallocated zero-order store-nights (`₹36,800.00`) = `₹2,097,600.00` (**gap = `₹0.000000`**).
- **Documented note:** Both `sql/questions.sql` and `app.py` apply fixed `store_nights` costs at the aggregate level rather than summing row-level allocations from `orders_delivered`, ensuring zero-order store-nights are never silently dropped and never double-counted.
- `net_revenue_gross` matches `0.22 * (gmv - discount) + delivery_fee` with max row error **`0.0`**.

### 4. Q7 — City-Level Contribution Margin Consistency
| City | Night Orders | Orders / Store-Night (56d) | CM before Store (₹/ord) | Store Cost (56d, ₹/ord) | CM / Order (56d) | CM / Order (57d) |
|---|---:|---:|---:|---:|---:|---:|
| **Hyderabad** | 5,061 | 22.59 | +₹49.65 | −₹101.80 | **−₹52.14** | **−₹53.96** |
| **Gurugram** | 5,239 | 23.39 | +₹47.68 | −₹98.34 | **−₹50.65** | **−₹52.41** |
| **Mumbai** | 8,973 | 40.06 | +₹48.01 | −₹57.42 | **−₹9.41** | **−₹10.43** |
| **Bengaluru** | 10,070 | 44.96 | +₹49.39 | −₹51.16 | **−₹1.77** | **−₹2.68** |

- Sum of city total CM matches overall Q6 total CM within **`₹0.01`** rounding on both 56d and 57d windows.

### 5. Q12 — Independent Experiment Validation
- Re-verified directly with `scipy.stats.ttest_ind(equal_var=False)` and a **2,000-resample non-parametric bootstrap** (seed `42`):
  - Denominators: `free_delivery = 21,098`, `control = 20,902` (`42,000` total assigned users, 100% unique).
  - Means: `0.746706` vs `0.650129` (**diff `+0.096577`**, **lift `+14.85%`**).
  - Welch test: `t = 6.3914`, `p = 1.6610e-10`, diff 95% CI `[+0.066959, +0.126194]`.
  - Bootstrap 95% CI on % lift: **`[+10.10%, +19.93%]`**.
  - Weekly spot checks: W9 **`+36.57%`** (`p = 5.61e-17`), W15 **`+7.47%`** (`p = 0.0620`), W16 **`−0.03%`** (`p = 0.9940`).

### 6. Dashboard & Report Corrections Made
- No calculation errors were found in `cleaning.py`, `analysis.py`, `sql/questions.sql`, or `app.py`.
- All 12 answers, methodology notes, charts, and the `2026-11-23` spillover distinction are preserved verbatim in the final PDF deliverables (`reports/CFO_Report.pdf` and `reports/CFO_Memo_1Page.pdf`).
