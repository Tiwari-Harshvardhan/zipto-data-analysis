# Analyst dataset guide

Use the catalog for exact registered names, columns and types. Choose the
smallest source at the right grain. Prefer a published aggregate when its
definition, time range and filters match the question. Use canonical cleaned
orders for custom slices or recalculation. Never combine overlapping versions
as if they were independent orders.

## Source and lineage

- `orders_delivered_clean`: canonical delivered original orders with IST time,
  customer, store, city and linked refund fields. Use for custom order-level
  KPIs, AOV, cohorts, time filters and comparisons.
- `refunds_clean`: deduplicated reversal rows. Link to original orders by
  `base_order_id`; aggregate reversals before joining to avoid multiplying orders.
- `orders`: raw ingestion and timestamp/duplicate audits. It may include
  tests, duplicates and reversal rows. `order_city_cleaned` is an intermediate
  city-normalized export for comparisons with raw ingestion.
- `cleaned_order`, `cleaned_with_real_orders`, `time_id_city_cleaned`: earlier
  pipeline snapshots. Use for lineage and cleaning audits only unless the
  question explicitly requests them. Prefer `orders_delivered_clean` for CFO work.
- `cleaning_summary`: cleaning-run audit counts.
- `customers`: full customer universe and signup dates. Use it for zero-order
  users and full-universe denominators. `stores` maps stores to cities and
  night-enabled status. `riders` provides rider metadata.
- `experiment_assignment`: one assignment per customer. For intention-to-treat
  metrics, start from all assigned customers, including those with no orders.
- `cost_sheet`: goods margin, packaging and nightly store cost assumptions.
  `cost_rider_by_hour`: rider cost per order by IST hour. Join by hour.

## Published financial outputs

- `cm_by_city`: day/night city totals and night margin per order.
- `cm_by_store_night`: store-level night totals, including fixed costs and
  zero-order nights. For closure scenarios distinguish contribution before
  fixed costs from `night_cm` after fixed costs. Savings depend on avoidability.
- `cm_by_hour`: hourly orders, contribution before store costs and allocated
  costs. Specify whether ranking uses total or per-order margin.
- `cm_by_week`: weekly day/night profitability trends.
- `night_revenue_vs_opex` and `night_negative_cm_share`: aggregate cost
  breakdown and negative-margin share respectively.
- `daypart_unit_economics` and `city_night_unit_economics`: daypart/city
  economics including refund reversals and unallocated costs.
- `store_night_ledger`: store-date night costs, including zero-order nights.
  Use for date-specific cost allocation. Do not sum fixed costs again after
  using an after-fixed margin.
- `breakeven_by_city` and `breakeven_by_store`: break-even and unit economics.
  Break-even requires positive contribution before fixed costs.

## Customers and experiments

- `cohort_retention_long`: cohort-week and week-lag retention, with observation
  status. Prefer it for calculations; `cohort_retention_heatmap` is wide display
  data. `cohort_subsequent_repeats` reports subsequent repeat behavior.
- `night_vs_non_night_day_behavior`: daytime behavior of night and non-night
  customer segments. `pre_launch_selection_bias_check` compares pre-launch
  behavior. Segment differences do not establish causality.
- `experiment_summary`: published treatment/control estimates, lift,
  confidence intervals and p-values. `weekly_novelty_effect` shows weekly
  treatment/control trends. `experiment_habit_repeats` reports repeat behavior
  by group. Use assignment plus orders for custom ITT calculations.

## Demand and forecasts

- `daily_city_night_panel`: historical daily city night demand.
  `weekly_seasonality_by_city` summarizes day-of-week patterns;
  `anomalous_spikes` lists flagged observations.
- `forecast_28d_by_city_daily`, `forecast_28d_city_totals` and
  `forecast_28d_overall_daily` contain forecasts. Keep forecasts separate from
  observed orders. `historical_actual_vs_fitted` and
  `holdout_validation_metrics` support model evaluation.

## Efficient analysis

1. Identify metric, grain, period and denominator. Use an exact published
   aggregate when it answers the question; otherwise query canonical facts.
2. Filter dates, city, daypart and required columns early. Aggregate before
   joining dimensions or refunds. Check join cardinality and avoid fan-out.
3. Use SQL to calculate ratios and scenario differences in one query where
   practical. Request additional queries only for missing evidence.
4. Use sums of numerators and denominators for weighted rates. Keep GMV, net
   revenue, before-fixed contribution and after-fixed margin distinct.
5. Treat problem documents and README files as definitions, not numeric tables.
   If a source is missing or definitions differ, state the limitation.
