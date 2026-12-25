# Tableau Desktop Native Handoff

## Status

The environment has **Tableau Public 2026.1**, but it is not Tableau Desktop and it has no
genuine native `.twb` template from the Zippto project. Programmatic `.twb` shells and XML
replacements were not accepted by Tableau, so no fake native workbook or fake Tableau Public
URL is committed.

The data exports and reconciliation logic are complete. The remaining work is native authoring
inside Tableau Desktop or Tableau Public with a genuine blank/template `.twb`.

## Inputs to use

- `tableau/data/orders_fact.csv` - local 316,981-row order fact
- `tableau/data/orders_fact.parquet` - compact extract
- `tableau/data/store_night_fact.csv`
- `tableau/data/cm_by_city.csv`
- `tableau/data/cm_by_hour.csv`
- `tableau/data/cm_by_store_night.csv`
- `tableau/data/cm_by_week.csv`
- `tableau/data/daypart_unit_economics.csv`
- `tableau/data/experiment_summary.csv`
- `tableau/data/weekly_novelty_effect.csv`
- `tableau/data/cohort_retention_long.csv`
- `tableau/data/forecast_28d_overall_daily.csv`
- `tableau/data/forecast_28d_by_city_daily.csv`
- `tableau/data/breakeven_by_city.csv`
- `tableau/data/night_vs_non_night_day_behavior.csv`

Do not join refund reversal rows to the order fact. The order fact already contains reconciled
refund fields. Use supplemental output tables as separate data sources or relationships.

## Manual authoring steps

1. Open Tableau Desktop and start a blank workbook.
2. Connect to `tableau/data/orders_fact.csv`.
3. Save the resulting workbook as `tableau/Zippto_Night_Owl.twb`.
4. Use separate connections for the reconciled output CSVs listed above.
5. Build four dashboards:
   - Zippto Night Owl — Executive Overview
   - Midnight Operations & Profitability
   - Free Delivery Experiment — Impact Analysis
   - Customer Intelligence & Demand Forecast
6. Add these filters to relevant sheets:
   - City
   - Week/date
   - Hour band
   - Experiment group
   - Post-launch
7. Configure filter actions, highlight actions, tooltips, and city → store drill-down.
8. Create a Tableau extract for the order fact if needed.
9. Save as `.twb`, then choose **File → Export Packaged Workbook** to produce `.twbx`.
10. Publish to Tableau Public only after signing in to the intended Tableau Public profile.

## Tableau Public publication

1. Sign in from Tableau Desktop or Tableau Public.
2. Publish the packaged workbook.
3. Complete the Tableau Public title and visibility fields.
4. Copy the public visualization URL.
5. Update `tableau/README.md` with that URL.
6. Do not add an embed URL until Tableau Public provides a real public viz URL.

## Validation

After a genuine Tableau workbook is saved, run:

```powershell
.venv\Scripts\python.exe tableau\validate_native_tableau_workbook.py
```

This validator checks XML structure and dashboard count. It cannot prove that filters, layout,
actions, or Tableau Open/Publish behavior are correct; those require Tableau Desktop.
