# Native Tableau Workbook Status

## Installed software

- Tableau Public 2026.1
- Executable: `C:\Program Files\Tableau\Tableau Public 2026.1\bin\tabpublic.exe`
- Product version: `2026.1.0 (20261.26.0226.1626)`

## Genuine templates found

The following local Tableau-generated workbooks were found and inspected:

- `C:\Users\harsh\Documents\My Tableau Repository\Workbooks\Book2.twb`
- `C:\Users\harsh\Documents\My Tableau Repository\Workbooks\olympics_cleaned_v2.twb`

Both have valid root metadata:

- `original-version="18.1"`
- `source-build="2026.1.0 (20261.26.0226.1626)"`
- `source-platform="win"`
- `version="18.1"`

## Why no native `.twb` or `.twbx` is committed

The previous and generated XML variants were rejected by Tableau 2026.1. Tableau reported:

- `metadata-records` placement/content-model errors
- invalid worksheet layout/title elements
- worksheet/dashboard root element ordering errors

No invalid workbook is being disguised as a valid Tableau deliverable. Native authoring must be
completed in Tableau Desktop or by editing a genuine generated `.twb` in Tableau itself.

## Required next step

Follow [TABLEAU_DESKTOP_HANDOFF.md](./TABLEAU_DESKTOP_HANDOFF.md). When complete, save:

- `tableau/Zippto_Night_Owl.twb`
- `tableau/Zippto_Night_Owl.twbx`

Then run:

```powershell
.venv\Scripts\python.exe tableau\validate_native_tableau_workbook.py
```
