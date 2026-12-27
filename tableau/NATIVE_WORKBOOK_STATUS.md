# Native workbook validation

- Installed application tested — Tableau Public 2026.1.0
  (20261.26.0226.1626), Windows.
- Workbook metadata comes from a workbook saved by that application.
  Version and original version are 18.1.
- Both TWB and TWBX opened in Tableau Public and rendered the executive view.
- Structural validation checks 12 sources and extracts, 41 worksheets,
  four dashboards, action references and packaged workbook equality.
- The validator also checks the order cube and assignment totals against
  the reconciliation output.
- The city filter was exercised in Tableau during development and with
  Hyderabad on the public view during the submission audit. All four public
  tabs rendered. Other hosted interactions were not exhaustively tested.

The workbook uses native filter controls for time, city, hour band, period
and experiment group. A separate parameter selector is not included.
An attempted GMV-basis parameter produced an unreliable city chart in Tableau,
so the verified net-GMV chart was retained.

The installed application was Tableau Public Desktop. Tableau Desktop
Professional was not separately tested. The published view was accessible at
the [Tableau Public URL](https://public.tableau.com/app/profile/harshvardhan.tiwari1777/viz/Zippto_Night_Owl/ZipptoNightOwlExecutiveOverview)
during the submission audit. The audit did not republish the workbook.

## Dashboard coverage

| Dashboard | Worksheets and controls |
|---|---|
| Executive Overview | Delivered orders, net GMV, AOV, contribution per order, city and weekly trends |
| Midnight Operations & Profitability | Orders by hour, city and store night margin, on-time delivery, refund rate, rider and fixed costs |
| Free Delivery Experiment | Night orders per assigned user, conversion, purchaser AOV, contribution before store cost, weekly lift and experiment-group filter |
| Customer Intelligence & Demand Forecast | Day repeat rate, night cohort retention, demand forecasts, interval bounds and break-even views |

The workbook contains city, week, hour-band, period and experiment-group
filters where applicable. The hosted city filter was changed to Hyderabad
and the order and margin views updated. The structural validator checks action
references; individual hosted action combinations remain untested.

## Reconciled totals

| Measure | Value |
| --- | ---: |
| Delivered orders, all periods | 316,981 |
| Net GMV, all periods | ₹176,240,813.70 |
| Post-launch orders | 173,726 |
| Night orders | 29,343 |
| Night fixed cost | ₹2,060,800 |
| Night contribution after fixed cost | −₹715,102.19 |
| Zero-order store-nights | 0 |
| Assigned experiment users | 42,000 |

See [machine validation](native_workbook_validation.json) and
[reconciliation output](data/dashboard_reconciliation.json).
