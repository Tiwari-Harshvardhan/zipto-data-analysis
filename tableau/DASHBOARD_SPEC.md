# Zippto Night Owl Tableau Dashboard Specification

## Delivery

Build in Tableau Desktop from `tableau/data/`. Use `orders_fact.csv` or `orders_fact.parquet` as the
primary order fact and the supplied CSV output tables as separate supplemental sources. Tableau
Desktop requires visual layout and dashboard assembly after connecting the extracts.

Do not use the static PNG/HTML preview as a Tableau deliverable. Native `.twb` and `.twbx`
workbooks must be saved from Tableau Desktop or a genuine Tableau-generated template.

## Page 1 — Executive Overview

- KPI cards: delivered orders, net GMV, AOV, contribution margin per order, and night order share.
- Comparison table: night vs day for orders, GMV, on-time percent, refund rate, and CM/order.
- Filters: City, Week, Hour band, Experiment group, Post-Launch.
- Default executive scope: all four cities and all 16 weeks; post-launch toggle default on for launch insights.

## Page 2 — Night Operations

- Hour 0–23 distribution. Highlight 0–3 with an Hour band filter.
- City night net GMV, night orders, CM/order, and zero-order store-nights.
- Hourly rider cost curve paired with hourly CM/order.
- Ranked store night profitability and fixed-cost drag.
- On-time and refund rates, night vs day and city drill-down.

## Page 3 — Experiment Analysis

- Use experiment assignment as the ITT denominator, retaining assigned users with zero night orders.
- Compare free_delivery and control for conversion and night orders per assigned user.
- Show lift and confidence/significance annotations from `experiment_summary.csv`.
- Show weekly novelty/decay from `weekly_novelty_effect.csv`.
- AOV and margin should be labeled as business impact and separate from statistical significance.

## Page 4 — Customer Behaviour & Forecast

- Heatmap by `cohort_week` and `week_lag`, masking `is_observed=false`.
- Cohort late-censoring notice.
- Night vs non-night daytime behavior and pre-launch bias note.
- Overall/city forecast with CI band plus historical actual versus fitted.
- Break-even orders by city/store with impossible marker for negative variable contribution.

## Mandatory Drill-down

```text
All cities
  -> Individual city
  -> Individual store
  -> Individual hour / night
```

## Calculated Fields

| Field | Formula |
|---|---|
| Night | `Hour >= 0 AND Hour <= 3` |
| Post-launch | `created_at_ist >= #2026-09-28 00:00:00#` |
| Week | IST timestamp truncated to week |
| Refund GMV | Sum of `refund_gmv_abs` on original delivered rows |
| Net GMV | `SUM(GMV) - SUM(refund_gmv_abs)` |
| Net revenue | `GMV - discount + delivery_fee - refund_gmv_abs` |
| Contribution margin/order | `(0.22*(GMV-discount) + delivery_fee - refund_gmv_abs - rider_cost - ₹7)`; then subtract allocated store cost for night totals |
| On-time % | `AVG(IF delivered_minutes <= promised_minutes THEN 1 ELSE 0 END)` |
| Night repeat rate | Customers with >=2 night orders / customers with >=1 night order |

## Read-only and Isolation

The build script only reads existing project inputs and writes under `tableau/`. It does not rewrite
CSV/SQL/notebook/output files outside `tableau/`.
