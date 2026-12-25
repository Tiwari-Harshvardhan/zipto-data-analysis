-- Q2: Net GMV by city since launch (ranked)
SELECT
    city,
    SUM(gmv) AS gross_gmv,
    SUM(refund_amount) AS refunded_gmv,
    SUM(net_gmv) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM analytics_orders
WHERE since_launch
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: Night order share (%) since launch
SELECT
    100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*) AS q03_night_share_pct
FROM analytics_orders
WHERE since_launch;

-- Q4: Night vs day AOV (original GMV) since launch
SELECT
    is_night,
    COUNT(*) AS orders,
    AVG(gmv) AS avg_order_value
FROM analytics_orders
WHERE since_launch
GROUP BY is_night;

-- Q5: On-time % since launch
SELECT
    is_night,
    100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END) AS on_time_pct
FROM analytics_orders
WHERE since_launch
GROUP BY is_night;

-- Q8: Night repeat rate (2+ night orders / 1+ night order) since launch
WITH night_cust AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM analytics_orders
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT
    100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*) AS q08_night_repeat_rate_pct
FROM night_cust;

-- Q9: Refund rate (refunded GMV / original GMV) for night vs day since launch
SELECT
    is_night,
    SUM(refund_amount) AS refunded_gmv,
    SUM(gmv) AS original_gmv,
    100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0) AS refund_rate_pct
FROM analytics_orders
WHERE since_launch
GROUP BY is_night;
