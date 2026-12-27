-- Run from the repository root with DuckDB. Each Q block returns its own result.
-- Setup uses the canonical delivered table; refund reversals are already linked.
CREATE OR REPLACE TEMP VIEW costs AS
SELECT * FROM read_json_auto('dataset/raw/cost_sheet.json');
CREATE OR REPLACE TEMP VIEW riders_hour AS
SELECT * FROM read_csv_auto('dataset/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE TEMP VIEW clean_orders AS
SELECT o.*, CAST(created_at_ist_naive AS TIMESTAMP) >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
       c.gross_margin_on_goods * (gmv - discount + refund_gmv_signed - refund_discount_signed)
       + delivery_fee - r.rider_cost_per_order - c.packaging_cost_per_order AS cm_before_fixed
FROM read_csv_auto('dataset/processed/orders_delivered_clean.csv', sample_size=-1) o
JOIN riders_hour r ON o.hour = r.hour CROSS JOIN costs c;
CREATE OR REPLACE TEMP VIEW fixed_city AS
SELECT city, COUNT(*) * (SELECT night_store_cost_per_store_per_night_inr FROM costs) AS fixed_cost
FROM read_csv_auto('dataset/raw/stores.csv') s
CROSS JOIN generate_series(DATE '2026-09-28',
    (SELECT MAX(CAST(created_at_ist_naive AS DATE)) FROM clean_orders), INTERVAL 1 DAY) d
WHERE night_enabled GROUP BY city;
CREATE OR REPLACE TEMP VIEW raw_normalized AS
SELECT * REPLACE (CASE lower(trim(city))
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'banglore' THEN 'Bengaluru'
    WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad'
    ELSE lower(trim(city)) END AS city)
FROM read_csv_auto('dataset/raw/orders.csv', sample_size=-1, all_varchar=true);

-- Q1
SELECT COUNT(*) AS delivered_orders FROM clean_orders;

-- Q2
SELECT city, SUM(net_gmv) AS net_gmv, RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM clean_orders WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;

-- Q3
SELECT 100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*) AS night_share_pct
FROM clean_orders WHERE since_launch;

-- Q4
SELECT is_night, COUNT(*) AS orders, AVG(gmv) AS aov
FROM clean_orders WHERE since_launch GROUP BY is_night ORDER BY is_night;

-- Q5
SELECT is_night, 100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END) AS on_time_pct
FROM clean_orders WHERE since_launch GROUP BY is_night ORDER BY is_night;

-- Q6
SELECT is_night, COUNT(*) AS orders,
       SUM(cm_before_fixed) - CASE WHEN is_night THEN (SELECT SUM(fixed_cost) FROM fixed_city) ELSE 0 END AS cm,
       (SUM(cm_before_fixed) - CASE WHEN is_night THEN (SELECT SUM(fixed_cost) FROM fixed_city) ELSE 0 END) / COUNT(*) AS cm_per_order
FROM clean_orders WHERE since_launch GROUP BY is_night ORDER BY is_night;

-- Q7
SELECT o.city, COUNT(*) AS night_orders, SUM(cm_before_fixed) - f.fixed_cost AS night_cm,
       (SUM(cm_before_fixed) - f.fixed_cost) / COUNT(*) AS cm_per_order
FROM clean_orders o JOIN fixed_city f ON o.city = f.city
WHERE since_launch AND is_night GROUP BY o.city, f.fixed_cost ORDER BY cm_per_order;

-- Q8
WITH customers_night AS (
    SELECT customer_id, COUNT(*) AS n FROM clean_orders
    WHERE since_launch AND is_night GROUP BY customer_id
)
SELECT 100.0 * COUNT(*) FILTER (WHERE n >= 2) / COUNT(*) AS night_repeat_pct FROM customers_night;

-- Q9
SELECT is_night, SUM(refund_gmv_abs) AS refunded_gmv, SUM(gmv) AS original_gmv,
       100.0 * SUM(refund_gmv_abs) / SUM(gmv) AS refund_pct
FROM clean_orders WHERE since_launch GROUP BY is_night ORDER BY is_night;

-- Q10
WITH distinct_rows AS (SELECT DISTINCT * FROM raw_normalized),
original_ids AS (
    SELECT order_id, COUNT(*) AS n FROM distinct_rows
    WHERE CAST(gmv AS DOUBLE) >= 0 GROUP BY order_id
)
SELECT (SELECT COUNT(*) FROM raw_normalized) - (SELECT COUNT(*) FROM distinct_rows)
       + (SELECT COALESCE(SUM(n - 1), 0) FROM original_ids) AS duplicate_rows_removed;

-- Q11
SELECT COUNT(*) AS raw_utc_rows FROM read_csv_auto('dataset/raw/orders.csv', all_varchar=true)
WHERE ends_with(upper(trim(created_at)), 'Z');

-- Q12
WITH counts AS (
    SELECT customer_id, COUNT(*) AS n FROM clean_orders
    WHERE since_launch AND is_night GROUP BY customer_id
), groups AS (
    SELECT experiment_group, COUNT(*) AS assigned_users, AVG(COALESCE(n, 0)) AS orders_per_user
    FROM read_csv_auto('dataset/raw/experiment_assignment.csv') a
    LEFT JOIN counts c USING (customer_id) GROUP BY experiment_group
)
SELECT MAX(orders_per_user) FILTER (WHERE experiment_group = 'free_delivery') AS treatment,
       MAX(orders_per_user) FILTER (WHERE experiment_group = 'control') AS control,
       100.0 * (MAX(orders_per_user) FILTER (WHERE experiment_group = 'free_delivery') /
       MAX(orders_per_user) FILTER (WHERE experiment_group = 'control') - 1) AS lift_pct
FROM groups;
