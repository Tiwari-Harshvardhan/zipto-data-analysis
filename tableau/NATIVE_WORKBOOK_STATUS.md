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
- The city filter was exercised in Tableau during development. Other
  interactions require the additional checks in the handoff.

The workbook uses native filter controls for time, city, hour band, period
and experiment group. A separate parameter selector is not included.
An attempted GMV-basis parameter produced an unreliable city chart in Tableau,
so the verified net-GMV chart was retained.

The installed application was Tableau Public Desktop. Tableau Desktop
Professional and the hosted Tableau Public rendering environment were not
separately tested. No workbook has been published.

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
