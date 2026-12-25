-- Q6 & Q7: Contribution margin per order (day vs night since launch, and worst night city)

WITH launch_bounds AS (
    SELECT
        DATE '2026-09-28' AS launch_date,
        CAST(MAX(TRY_CAST(created_at_ist AS TIMESTAMP)) AS DATE) AS max_order_date
    FROM analytics_orders
),
date_spine AS (
    SELECT
        CAST(d AS DATE) AS night_date
    FROM launch_bounds,
         RANGE(launch_date, max_order_date + INTERVAL 1 DAY, INTERVAL 1 DAY) AS t(d)
),
night_stores AS (
    SELECT
        store_id,
        city,
        night_enabled
    FROM stores
    WHERE CAST(night_enabled AS BOOLEAN) = TRUE
),
store_nights AS (
    SELECT
        s.store_id,
        s.city,
        d.night_date
    FROM night_stores s
    CROSS JOIN date_spine d
),
orders_base AS (
    SELECT
        base_order_id,
        store_id,
        city,
        TRY_CAST(created_at_ist AS TIMESTAMP) AS ts_ist,
        CAST(TRY_CAST(created_at_ist AS TIMESTAMP) AS DATE) AS order_date,
        CAST(is_night AS BOOLEAN) AS is_night,
        CAST(since_launch AS BOOLEAN) AS since_launch,
        COALESCE(gmv, 0.0) AS gmv,
        COALESCE(discount, 0.0) AS discount,
        COALESCE(delivery_fee, 0.0) AS delivery_fee,
        COALESCE(rider_cost_per_order, 0.0) AS rider_cost_per_order,
        (
            0.22 * (COALESCE(gmv, 0.0) - COALESCE(discount, 0.0))
            + COALESCE(delivery_fee, 0.0)
            - COALESCE(rider_cost_per_order, 0.0)
            - 7.0
        ) AS order_cm_before_store_cost
    FROM analytics_orders
    WHERE CAST(since_launch AS BOOLEAN) = TRUE
),
night_orders_by_store_night AS (
    SELECT
        store_id,
        order_date AS night_date,
        COUNT(*) AS night_orders,
        SUM(order_cm_before_store_cost) AS night_cm_before_store_cost
    FROM orders_base
    WHERE is_night = TRUE
    GROUP BY store_id, order_date
),
store_night_joined AS (
    SELECT
        sn.store_id,
        sn.city,
        sn.night_date,
        COALESCE(o.night_orders, 0) AS night_orders,
        COALESCE(o.night_cm_before_store_cost, 0.0) AS night_cm_before_store_cost,
        2300.0 AS night_store_cost
    FROM store_nights sn
    LEFT JOIN night_orders_by_store_night o
        ON sn.store_id = o.store_id
       AND sn.night_date = o.night_date
),
day_summary AS (
    SELECT
        'day' AS daypart,
        COUNT(*) AS orders,
        SUM(order_cm_before_store_cost) AS cm_before_store_cost,
        0.0 AS night_store_nights,
        0.0 AS total_night_store_cost,
        SUM(order_cm_before_store_cost) AS total_cm,
        SUM(order_cm_before_store_cost) / NULLIF(COUNT(*), 0) AS cm_per_order
    FROM orders_base
    WHERE is_night = FALSE
),
night_summary AS (
    SELECT
        'night' AS daypart,
        SUM(night_orders) AS orders,
        SUM(night_cm_before_store_cost) AS cm_before_store_cost,
        COUNT(*) AS night_store_nights,
        SUM(night_store_cost) AS total_night_store_cost,
        SUM(night_cm_before_store_cost) - SUM(night_store_cost) AS total_cm,
        (SUM(night_cm_before_store_cost) - SUM(night_store_cost)) / NULLIF(SUM(night_orders), 0) AS cm_per_order
    FROM store_night_joined
)
-- Q6: Contribution margin per order for day vs night since launch
SELECT * FROM day_summary
UNION ALL
SELECT * FROM night_summary;

-- Q7: City with the most negative contribution margin per night order
WITH launch_bounds AS (
    SELECT
        DATE '2026-09-28' AS launch_date,
        CAST(MAX(TRY_CAST(created_at_ist AS TIMESTAMP)) AS DATE) AS max_order_date
    FROM analytics_orders
),
date_spine AS (
    SELECT
        CAST(d AS DATE) AS night_date
    FROM launch_bounds,
         RANGE(launch_date, max_order_date + INTERVAL 1 DAY, INTERVAL 1 DAY) AS t(d)
),
store_nights AS (
    SELECT
        s.store_id,
        s.city,
        d.night_date
    FROM stores s
    CROSS JOIN date_spine d
    WHERE CAST(s.night_enabled AS BOOLEAN) = TRUE
),
night_orders_city AS (
    SELECT
        store_id,
        CAST(TRY_CAST(created_at_ist AS TIMESTAMP) AS DATE) AS night_date,
        COUNT(*) AS night_orders,
        SUM(
            0.22 * (COALESCE(gmv, 0.0) - COALESCE(discount, 0.0))
            + COALESCE(delivery_fee, 0.0)
            - COALESCE(rider_cost_per_order, 0.0)
            - 7.0
        ) AS night_cm_before_store_cost
    FROM analytics_orders
    WHERE CAST(since_launch AS BOOLEAN) = TRUE
      AND CAST(is_night AS BOOLEAN) = TRUE
    GROUP BY store_id, CAST(TRY_CAST(created_at_ist AS TIMESTAMP) AS DATE)
),
city_night_pool AS (
    SELECT
        sn.city,
        COUNT(*) AS night_store_nights,
        SUM(COALESCE(o.night_orders, 0)) AS night_orders,
        SUM(COALESCE(o.night_cm_before_store_cost, 0.0)) AS cm_before_store_cost,
        COUNT(*) * 2300.0 AS total_night_store_cost,
        SUM(COALESCE(o.night_cm_before_store_cost, 0.0)) - (COUNT(*) * 2300.0) AS total_night_cm
    FROM store_nights sn
    LEFT JOIN night_orders_city o
        ON sn.store_id = o.store_id
       AND sn.night_date = o.night_date
    GROUP BY sn.city
)
SELECT
    city,
    night_orders,
    night_store_nights,
    total_night_store_cost,
    total_night_cm,
    total_night_cm / NULLIF(night_orders, 0) AS night_cm_per_order,
    RANK() OVER (ORDER BY (total_night_cm / NULLIF(night_orders, 0)) ASC) AS worst_night_city_rank
FROM city_night_pool
ORDER BY night_cm_per_order ASC;
