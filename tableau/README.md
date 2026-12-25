# Zippto Night Owl Tableau Deliverable

## Files

- `build_tableau_extracts.py` - rebuilds exports and reconciles key totals.
- `data/` - Tableau-ready flat/star extracts and copied existing output tables.
- `DASHBOARD_SPEC.md` - four-page layout, filters, drill-down, and calculated fields.
- `index.html` - judge-friendly static dashboard preview.
- `previews/` - the four static dashboard PNG pages.

## Rebuild

From the project root:

```powershell
.venv\Scripts\python.exe tableau\build_tableau_extracts.py
```

The script prints reconciliation totals and creates/refreshes every file below `tableau/`.

## Tableau Desktop

No valid `.twb` or `.twbx` is currently committed. A native workbook could not be fabricated safely
from Tableau XML in this environment. Tableau Public 2026.1 rejected generated XML, and no genuine
Zippto template was available. Follow [TABLEAU_DESKTOP_HANDOFF.md](./TABLEAU_DESKTOP_HANDOFF.md)
to create the workbook in Tableau Desktop.

See [NATIVE_WORKBOOK_STATUS.md](./NATIVE_WORKBOOK_STATUS.md) for the exact software version,
validation findings, and why no fake native workbook is committed.

The native files must be named:

- `tableau/Zippto_Night_Owl.twb`
- `tableau/Zippto_Night_Owl.twbx`

The old static HTML/PNG preview is optional and is not a substitute for Tableau.

## Judge-friendly browser preview

Open [index.html](./index.html) directly in any browser. It requires no Tableau Desktop or Python runtime.
The preview contains four dashboard pages as static PNG views:

```text
Executive Overview
Night Operations
Experiment Analysis
Customer Behaviour & Forecast
```

To rebuild all preview images and the browser page:

```powershell
.venv\Scripts\python.exe tableau\build_static_preview.py
```

## Visual preview

Open [tableau/index.html](./index.html) locally, or enable GitHub Pages.

### Executive Overview

![Executive Overview](./previews/01_executive_overview.png)

### Night Operations

![Night Operations](./previews/02_night_operations.png)

### Experiment Analysis

![Experiment Analysis](./previews/03_experiment_analysis.png)

### Customer Behaviour & Forecast

![Customer Behaviour and Forecast](./previews/04_customer_forecast.png)

The static preview is also embedded in this README. For a hosted submission, enable GitHub Pages and
publish the repository root or upload the `tableau/` folder to a static host.

## Data Lineage

- Primary fact: `dataset/processed/orders_delivered_clean.csv`.
- Refund guardrail: `dataset/processed/refunds_clean.csv`, aggregated by `base_order_id`.
- Store and rider joins: `dataset/raw/stores.csv`, `dataset/raw/experiment_assignment.csv`,
  and `dataset/raw/cost_rider_by_hour.csv`.
- Existing reconciled outputs are copied/read as supplemental Tableau tables.
- No source dataset or existing output is modified.

## Metric and Business Rules

- IST timezone: `Asia/Kolkata`.
- Night: 00:00–03:59 IST.
- Launch: 2026-09-28 00:00 IST.
- Refund reversals: `-R`/`-r` linked to `base_order_id`; original orders are counted once.
- Unit economics: 22% margin on `(GMV - discount)`, plus delivery fee, less rider cost and ₹7 packaging.
- Night store fixed cost: ₹2,300 for every night-enabled store-night after launch.
- Experiment: ITT denominators retain all assigned users, including zero-order users.

## Reconciliation and Caveats

`data/reconciliation_summary.csv` records key totals derived from the workbook inputs. Night store
fixed-cost allocation and zero-order store-nights are explicitly represented in `store_night_fact.csv`.

Experiment and cohort files are observational/experimental outputs already present in `outputs/`;
they are not regenerated or reinterpreted as live causal claims. Forecast data remains illustrative,
confidence intervals come from existing forecast outputs, and late cohorts can be censored. Pre-launch
night-versus-non-night comparisons are subject to selection bias.
