# Twelve business answers

Queries use DuckDB and run from the repository root. Execute the setup in [all_12_business_questions.sql](../sql/all_12_business_questions.sql) first. The following queries are identical to its Q blocks. Monetary values are INR.

## Q1. How many delivered orders are there after cleaning (all 16 weeks)?

**Answer:** 316,981

Counts delivered originals once, excluding tests and separate reversals.

Source: dataset/processed/orders_delivered_clean.csv

~~~sql
SELECT COUNT(*) AS delivered_orders FROM clean_orders;
~~~

## Q2. What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.

**Answer:** Bengaluru ₹32,121,169.32; Mumbai ₹29,161,178.50; Gurugram ₹17,015,338.94; Hyderabad ₹16,814,771.92

Net GMV subtracts linked refunds from original GMV.

Source: dataset/processed/orders_delivered_clean.csv

~~~sql
SELECT city, SUM(net_gmv) AS net_gmv, RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank
FROM clean_orders WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
~~~

## Q3. What share of orders since launch are night orders (%)?

**Answer:** 16.8904%

Night is determined by local IST hour.

Source: dataset/processed/orders_delivered_clean.csv

~~~sql
SELECT 100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*) AS night_share_pct
FROM clean_orders WHERE since_launch;
~~~

## Q4. What is the average order value (GMV) of night orders and of day orders since launch?

**Answer:** Day ₹575.30; Night ₹475.08

AOV uses original GMV per delivered order.

Source: dataset/processed/orders_delivered_clean.csv

~~~sql
SELECT is_night, COUNT(*) AS orders, AVG(gmv) AS aov
FROM clean_orders WHERE since_launch GROUP BY is_night ORDER BY is_night;
~~~

## Q5. What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?

**Answer:** Day 66.5840%; Night 80.3122%

On time means delivered minutes do not exceed promised minutes.

Source: dataset/processed/orders_delivered_clean.csv

~~~sql
SELECT is_night, 100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END) AS on_time_pct
FROM clean_orders WHERE since_launch GROUP BY is_night ORDER BY is_night;
~~~

## Q6. What is the contribution margin per order for night and for day orders since launch (net revenue after discounts, minus rider cost, packaging and night store cost, including store-nights with no orders)?

**Answer:** Day ₹94.87; Night ₹-24.37

Night includes eligible store-night fixed costs, including zero-order nights. Both day and night reverse goods margin on refunds. The older verification notebook omits that reversal.

Source: dataset/processed/orders_delivered_clean.csv + dataset/raw/cost_sheet.json + dataset/raw/cost_rider_by_hour.csv + dataset/raw/stores.csv

~~~sql
SELECT is_night, COUNT(*) AS orders,
       SUM(cm_before_fixed) - CASE WHEN is_night THEN (SELECT SUM(fixed_cost) FROM fixed_city) ELSE 0 END AS cm,
       (SUM(cm_before_fixed) - CASE WHEN is_night THEN (SELECT SUM(fixed_cost) FROM fixed_city) ELSE 0 END) / COUNT(*) AS cm_per_order
FROM clean_orders WHERE since_launch GROUP BY is_night ORDER BY is_night;
~~~

## Q7. Which city has the most negative contribution margin per night order?

**Answer:** Hyderabad, ₹-54.67 per order

This ranks per order, which can differ from the ranking by total loss.

Source: dataset/processed/orders_delivered_clean.csv + dataset/raw/cost_sheet.json + dataset/raw/cost_rider_by_hour.csv + dataset/raw/stores.csv

~~~sql
SELECT o.city, COUNT(*) AS night_orders, SUM(cm_before_fixed) - f.fixed_cost AS night_cm,
       (SUM(cm_before_fixed) - f.fixed_cost) / COUNT(*) AS cm_per_order
FROM clean_orders o JOIN fixed_city f ON o.city = f.city
WHERE since_launch AND is_night GROUP BY o.city, f.fixed_cost ORDER BY cm_per_order;
~~~

## Q8. What is the night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?

**Answer:** 85.7159%

The denominator contains night purchasers only.

Source: dataset/processed/orders_delivered_clean.csv

~~~sql
WITH customers_night AS (
    SELECT customer_id, COUNT(*) AS n FROM clean_orders
    WHERE since_launch AND is_night GROUP BY customer_id
)
SELECT 100.0 * COUNT(*) FILTER (WHERE n >= 2) / COUNT(*) AS night_repeat_pct FROM customers_night;
~~~

## Q9. What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?

**Answer:** Day 1.8196%; Night 2.7256%

The rate is refunded GMV divided by original GMV.

Source: dataset/processed/orders_delivered_clean.csv

~~~sql
SELECT is_night, SUM(refund_gmv_abs) AS refunded_gmv, SUM(gmv) AS original_gmv,
       100.0 * SUM(refund_gmv_abs) / SUM(gmv) AS refund_pct
FROM clean_orders WHERE since_launch GROUP BY is_night ORDER BY is_night;
~~~

## Q10. How many duplicate order rows did you remove?

**Answer:** 3,652

Includes exact duplicates after city normalization and conflicting original IDs removed by the EDA. The verification notebook Q10 counts exact duplicates only.

Source: dataset/raw/orders.csv

~~~sql
WITH distinct_rows AS (SELECT DISTINCT * FROM raw_normalized),
original_ids AS (
    SELECT order_id, COUNT(*) AS n FROM distinct_rows
    WHERE CAST(gmv AS DOUBLE) >= 0 GROUP BY order_id
)
SELECT (SELECT COUNT(*) FROM raw_normalized) - (SELECT COUNT(*) FROM distinct_rows)
       + (SELECT COALESCE(SUM(n - 1), 0) FROM original_ids) AS duplicate_rows_removed;
~~~

## Q11. How many raw rows have timestamps stamped in UTC?

**Answer:** 102,224

The raw timestamp suffix Z identifies UTC.

Source: dataset/raw/orders.csv

~~~sql
SELECT COUNT(*) AS raw_utc_rows FROM read_csv_auto('dataset/raw/orders.csv', all_varchar=true)
WHERE ends_with(upper(trim(created_at)), 'Z');
~~~

## Q12. Experiment: how many night orders per assigned user did the free-delivery group and the control group place since launch, and what is the % lift?

**Answer:** Free delivery 0.746706; control 0.650129; lift 14.8550%

Intention-to-treat includes assigned users with zero night orders.

Source: dataset/raw/experiment_assignment.csv and dataset/processed/orders_delivered_clean.csv

~~~sql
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
~~~
