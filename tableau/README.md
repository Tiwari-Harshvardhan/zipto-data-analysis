# Zippto Night Owl in Tableau

The [packaged native workbook](Zippto_Night_Owl.twbx) is the dashboard deliverable.
Open it in Tableau Public Desktop or Tableau Desktop. The companion
[TWB](Zippto_Night_Owl.twb) is the workbook definition.

## Published view

[Open Tableau Public](https://public.tableau.com/app/profile/harshvardhan.tiwari1777/viz/Zippto_Night_Owl/ZipptoNightOwlExecutiveOverview)

Use the dashboard tabs to explore four views

1. **Executive Overview** — orders, net GMV, AOV and contribution, with city and time filters.
2. **Midnight Operations & Profitability** — hourly, city and store economics. Select a city or use the city filter to focus the detail.
3. **Free Delivery Experiment** — assigned-user outcomes, order economics and weekly novelty. Clear the experiment-group filter to compare both arms.
4. **Customer Intelligence & Demand Forecast** — customer behaviour, cohorts and the 28-day demand outlook.

Clear filters to return to the full view. A Day selection can empty night-only
views. Forecast intervals depend on the model and customer comparisons are
observational.

## Validation

The local structural validator checks workbook equality inside the package,
extract presence, dashboard and worksheet counts, action references and
reconciled data totals. Run from the project root

~~~powershell
python tableau/validate_native_tableau_workbook.py
~~~

See [validation results](native_workbook_validation.json),
[workbook status](NATIVE_WORKBOOK_STATUS.md) and
[dashboard scope](DASHBOARD_SPEC.md). The public view was opened and all four
tabs rendered during the submission audit. The city filter was exercised with
Hyderabad. Other action combinations were not exhaustively tested on the host.
