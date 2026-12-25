WITH user_night_orders AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COUNT(a.base_order_id) AS night_orders_since_launch
    FROM experiment_assignment e
    LEFT JOIN analytics_orders a
        ON e.customer_id = a.customer_id
       AND a.since_launch
       AND a.is_night
    GROUP BY e.customer_id, e.experiment_group
),
group_metrics AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders_since_launch) AS total_night_orders,
        1.0 * SUM(night_orders_since_launch) / COUNT(*) AS orders_per_user
    FROM user_night_orders
    GROUP BY experiment_group
)
SELECT
    t.orders_per_user AS treatment_orders_per_user,
    c.orders_per_user AS control_orders_per_user,
    100.0 * (t.orders_per_user - c.orders_per_user) / c.orders_per_user AS lift_pct
FROM group_metrics t
CROSS JOIN group_metrics c
WHERE t.experiment_group = 'free_delivery'
  AND c.experiment_group = 'control';
