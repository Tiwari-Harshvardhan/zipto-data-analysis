# Zippto Night Owl Tableau dashboards

## Open

Open [Zippto_Night_Owl.twbx](Zippto_Night_Owl.twbx) in Tableau Desktop or Tableau
Public Desktop. The package includes the workbook and local Hyper extracts.
The [TWB](Zippto_Night_Owl.twb) also opens alongside the `data/` directory.
Tableau Public 2026.1 was used for compatibility testing.

## Dashboards

1. **Zippto Night Owl — Executive Overview** — Post-launch KPIs, city GMV,
   day/night profitability and weekly trends.
2. **Midnight Operations & Profitability** — Hourly orders and rider cost,
   night margin, fixed cost, zero-order nights, service rates and store detail.
3. **Free Delivery Experiment — Impact Analysis** — Assigned users, ITT
   conversion and order frequency, purchaser AOV, margin, lift and weekly trends.
   Hover over comparison marks for confidence intervals and p-values.
4. **Customer Intelligence & Demand Forecast** — Daytime behaviour, repeat
   rates, observed cohort retention, daily forecasts and interval bounds over
   four weeks, and break-even orders per store-night.

Use the city, week, hour-band and period controls on the first two dashboards.
Select a city bar to filter the dashboard and clear the selection to reset it.
The operations store detail responds to city selection and shows hours for the
selected city. Select a daypart on the executive view to highlight related marks.
The experiment-group control applies to the experiment comparison sheets.
The workbook uses filter controls for selection. It does not include a
separate Tableau parameter control.
Weekly experiment and forecast series are precomputed outputs and retain their
own scope. Order filters do not change these independent analyses.

## Publish and share

1. Open the TWBX and review the four dashboard tabs. Check the desired default
   filters and clear any selections.
2. In Tableau Public Desktop choose **File → Save to Tableau Public As**.
   In Tableau Desktop, use **Server → Tableau Public → Save to Tableau Public**
   if available.
3. Sign in to your Tableau Public account and choose a visualization name.
   Review the data before publishing. Tableau Public makes published content
   publicly accessible, including downloadable data where enabled.
4. Publish and open the resulting visualization in your browser. Verify the
   dashboard tabs and filters in the published view.
5. Copy the visualization URL from the browser or **Share** and add it to the
   [project README](../README.md). The Share dialog also supplies an embed option.

No public URL exists in this repository yet. Publishing requires your account
and is a manual step.

## Rebuild and verify

From the project root, with pandas, a Parquet engine and `tableauhyperapi`
installed in the Python environment

```powershell
.\.venv\Scripts\python.exe tableau/prepare_dashboard_data.py
.\.venv\Scripts\python.exe tableau/build_native_workbook.py
.\.venv\Scripts\python.exe tableau/validate_native_tableau_workbook.py
```

The builder uses the Tableau-saved [template](native_template.twb) and
[sort manifest](native_sort_manifest.xml). It creates or refreshes Hyper
extracts when their CSV inputs are newer. Hyper creation requires a working
Tableau Hyper runtime. See [data scope](DASHBOARD_SPEC.md) and
[validation status](NATIVE_WORKBOOK_STATUS.md).

[HTML and PNG previews](index.html) are optional static previews. The TWBX is
the interactive deliverable.
