# Dashboard design and data scope

The four native dashboards are in [Zippto_Night_Owl.twbx](Zippto_Night_Owl.twbx).
The workbook uses separate extracts for order activity, fixed-cost ledger,
experiment summaries, weekly novelty, cohorts, forecasts, break-even and
behaviour. Separate sources preserve each analytical grain.

## Executive Overview

The five KPI cards default to post-launch orders. Net GMV is displayed in
crore rupees. AOV uses gross GMV divided by delivered orders. Contribution
per order uses contribution before fixed costs less eligible night fixed
costs, divided by delivered orders. City ranking, daypart comparison and
weekly trends respond to the shared order filters.

## Midnight Operations & Profitability

Night covers 00:00–03:59. The hourly view uses delivered orders. Night
profitability includes the canonical store-night fixed-cost ledger, including
eligible nights with zero orders. Select a city in the margin chart to
filter store and hourly detail. The hour-band filter also affects night-only
views, so choosing Day can leave those views empty. Clear it to restore them.

## Free Delivery Experiment

Assigned users include users with zero orders. Night orders per assigned user
and conversion are intention-to-treat metrics. AOV and per-order contribution
are purchaser/order-based comparisons. Lift and interval values come from the
existing experiment summary. Significance does not establish profitability.
Weekly novelty uses its independently prepared output.

## Customer Intelligence & Demand Forecast

Behaviour comparisons are observational. Cohort cells are shown only when
observed, so later cohorts have censored weeks. Forecasts use the existing
28-day output and its 95% interval bounds. Break-even values come from the
existing unit-economics outputs.

## Integrity

The order cube aggregates unique delivered order IDs. Refunds affect net GMV
and contribution without creating extra delivered orders. Fixed costs are
separate rows at store-night grain and are not multiplied by order rows.
Experiment denominators come from assignment records. No many-to-many
physical joins are used. See [reconciliation](data/dashboard_reconciliation.json).
