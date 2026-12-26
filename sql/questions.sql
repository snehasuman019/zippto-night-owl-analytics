-- Zippto Night Owl: Official 12 Business Questions (SQLite)
-- Definitions:
--   Night = 00:00 to 03:59 IST (is_night = 1)
--   Day   = 04:00 to 23:59 IST (is_night = 0)
--   Since launch = created_at_ist >= '2026-09-28 00:00:00' (is_since_launch = 1)
--   Cleaned delivered orders = orders_delivered (deduped on order_id, test orders removed,
--                              city spellings normalized, UTC->IST converted, refunds linked via parent_order_id)
--   Net revenue (per cost_sheet.json) = 0.22 * (gmv - discount) + delivery_fee

-- ============================================================================
-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
-- ============================================================================
SELECT
    COUNT(*) AS delivered_orders_all_16_weeks
FROM orders_delivered;

-- ============================================================================
-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
-- ============================================================================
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
ORDER BY city_rank;

-- ============================================================================
-- Q3: What share of orders since launch are night orders (%)?
-- ============================================================================
SELECT
    COUNT(*) AS total_orders_since_launch,
    SUM(is_night) AS night_orders_since_launch,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_order_share_pct
FROM orders_delivered
WHERE is_since_launch = 1;

-- ============================================================================
-- Q4: What is the average order value (GMV) of night and day orders since launch?
-- ============================================================================
SELECT
    day_or_night,
    COUNT(*) AS delivered_orders,
    ROUND(AVG(gmv), 2) AS aov_gross_gmv,
    ROUND(AVG(net_gmv), 2) AS aov_net_gmv
FROM orders_delivered
WHERE is_since_launch = 1
GROUP BY day_or_night
ORDER BY day_or_night DESC;

-- ============================================================================
-- Q5: What is the on-time % (delivered within promised minutes) for night and day orders since launch?
-- ============================================================================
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
ORDER BY day_or_night DESC;

-- ============================================================================
-- Q6: Contribution margin per order for night and day orders since launch
--     (Net revenue after discounts - rider cost - packaging - night store cost,
--      INCLUDING store-nights with zero orders)
-- ============================================================================
WITH night_fixed AS (
    SELECT
        SUM(night_store_cost_inr) AS total_night_store_cost_all,
        SUM(CASE WHEN is_spillover_date = 0 THEN night_store_cost_inr ELSE 0 END) AS total_night_store_cost_56d,
        COUNT(*) AS store_nights_all,
        SUM(has_zero_orders) AS zero_order_store_nights_all,
        SUM(CASE WHEN is_spillover_date = 0 THEN has_zero_orders ELSE 0 END) AS zero_order_store_nights_56d
    FROM store_nights
),
segment_agg AS (
    SELECT
        day_or_night,
        COUNT(*) AS orders,
        SUM(net_revenue_gross) AS total_net_revenue,
        SUM(rider_cost_per_order) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost,
        SUM(cm_before_store_cost) AS total_cm_before_store
    FROM orders_delivered
    WHERE is_since_launch = 1
    GROUP BY day_or_night
)
SELECT
    s.day_or_night,
    s.orders,
    ROUND(s.total_net_revenue / s.orders, 2) AS net_rev_per_order,
    ROUND(s.total_rider_cost / s.orders, 2) AS rider_cost_per_order,
    ROUND(s.total_packaging_cost / s.orders, 2) AS packaging_per_order,
    ROUND(
        CASE WHEN s.day_or_night = 'Night' THEN nf.total_night_store_cost_all / s.orders ELSE 0.0 END,
        2
    ) AS night_store_cost_per_order_incl_zero_57d,
    ROUND(
        CASE WHEN s.day_or_night = 'Night' THEN (s.total_cm_before_store - nf.total_night_store_cost_all) / s.orders
             ELSE s.total_cm_before_store / s.orders END,
        2
    ) AS cm_per_order_57d,
    ROUND(
        CASE WHEN s.day_or_night = 'Night' THEN nf.total_night_store_cost_56d / s.orders ELSE 0.0 END,
        2
    ) AS night_store_cost_per_order_56d,
    ROUND(
        CASE WHEN s.day_or_night = 'Night' THEN (s.total_cm_before_store - nf.total_night_store_cost_56d) / s.orders
             ELSE s.total_cm_before_store / s.orders END,
        2
    ) AS cm_per_order_56d
FROM segment_agg s
CROSS JOIN night_fixed nf
ORDER BY s.day_or_night DESC;

-- ============================================================================
-- Q7: Which city has the most negative contribution margin per night order?
-- ============================================================================
WITH city_night_fixed AS (
    SELECT
        city,
        SUM(night_store_cost_inr) AS fixed_cost_57d,
        SUM(CASE WHEN is_spillover_date = 0 THEN night_store_cost_inr ELSE 0 END) AS fixed_cost_56d,
        COUNT(*) AS store_nights_57d,
        SUM(has_zero_orders) AS zero_order_sn_57d
    FROM store_nights
    GROUP BY city
),
city_night_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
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
    ROUND(o.total_net_rev / o.night_orders, 2) AS net_rev_per_order,
    ROUND(o.total_rider_cost / o.night_orders, 2) AS rider_per_order,
    ROUND(o.total_pkg_cost / o.night_orders, 2) AS pkg_per_order,
    ROUND(f.fixed_cost_57d / o.night_orders, 2) AS store_cost_per_order_57d,
    ROUND((o.total_cm_before_store - f.fixed_cost_57d) / o.night_orders, 2) AS cm_per_night_order_57d,
    ROUND((o.total_cm_before_store - f.fixed_cost_56d) / o.night_orders, 2) AS cm_per_night_order_56d,
    f.zero_order_sn_57d
FROM city_night_orders o
JOIN city_night_fixed f ON o.city = f.city
ORDER BY cm_per_night_order_57d ASC;

-- ============================================================================
-- Q8: Night repeat rate: of customers with >=1 night order since launch,
--     what % placed 2 or more?
-- ============================================================================
WITH customer_night_counts AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE is_since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM customer_night_counts;

-- ============================================================================
-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch
-- ============================================================================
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
ORDER BY day_or_night DESC;

-- ============================================================================
-- Q10: How many duplicate order rows did you remove? (Audited in cleaning_audit.json)
-- Q11: How many raw rows have timestamps stamped in UTC? (Audited in cleaning_audit.json)
-- ============================================================================

-- ============================================================================
-- Q12: Experiment: night orders per assigned user (free_delivery vs control)
--      since launch, and % lift (ITT with all 42,000 assigned users)
-- ============================================================================
WITH user_night AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(COUNT(o.order_id), 0) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN orders_delivered o
        ON e.customer_id = o.customer_id
       AND o.is_since_launch = 1
       AND o.is_night = 1
    GROUP BY e.customer_id, e.experiment_group
),
grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders * 1.0) AS night_orders_per_user,
        SUM(CASE WHEN night_orders > 0 THEN 1 ELSE 0 END) AS converting_users,
        100.0 * SUM(CASE WHEN night_orders > 0 THEN 1 ELSE 0 END) / COUNT(*) AS conversion_rate_pct
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 6) AS night_orders_per_user,
    converting_users,
    ROUND(conversion_rate_pct, 2) AS conversion_rate_pct
FROM grp
ORDER BY experiment_group DESC;
