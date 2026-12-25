-- Q10: Exact duplicate rows removed (after city normalization, before/during cleaning)
SELECT 
    (SELECT COUNT(*) FROM order_city_cleaned) - (SELECT COUNT(*) FROM(SELECT DISTINCT * FROM order_city_cleaned)) AS duplicate_rows_removed;
-- Q11: Raw rows with UTC ('Z') timestamps
SELECT COUNT(*) AS utc_raw_rows FROM orders WHERE TRIM(created_at) LIKE '%Z' OR TRIM(created_at) LIKE '%z';

CREATE OR REPLACE VIEW analytics_orders AS
SELECT
    o.base_order_id,
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    CAST(o.created_at_ist AS TIMESTAMPTZ) AS created_at_ist,
    EXTRACT(HOUR FROM CAST(o.created_at_ist AS TIMESTAMPTZ))::INT AS hour,
    CAST(DATE_TRUNC('week', CAST(o.created_at_ist AS TIMESTAMPTZ)) AS DATE) AS week,
    (EXTRACT(HOUR FROM CAST(o.created_at_ist AS TIMESTAMPTZ)) BETWEEN 0 AND 3) AS is_night,
    (CAST(o.created_at_ist AS TIMESTAMPTZ) >= TIMESTAMPTZ '2026-09-28 00:00:00+05:30') AS since_launch,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.promised_minutes,
    o.delivered_minutes,
    COALESCE(o.refund_gmv_abs, 0.0) AS refund_amount,
    COALESCE(o.refund_gmv_signed, 0.0) AS refund_gmv_signed,
    (o.gmv + COALESCE(o.refund_gmv_signed, 0.0)) AS net_gmv,
    s.night_enabled,
    r.rider_cost_per_order,
    e.experiment_group
FROM orders_delivered_clean o
LEFT JOIN stores s
    ON o.store_id = s.store_id
LEFT JOIN cost_rider_by_hour r
    ON EXTRACT(HOUR FROM CAST(o.created_at_ist AS TIMESTAMPTZ))::INT = r.hour
LEFT JOIN experiment_assignment e
    ON o.customer_id = e.customer_id;

-- Q1: Total distinct cleaned delivered orders (all 16 weeks)
SELECT COUNT(DISTINCT base_order_id) AS q01_delivered_orders
FROM analytics_orders;
