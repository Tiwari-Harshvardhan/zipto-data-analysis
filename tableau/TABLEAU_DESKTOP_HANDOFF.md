# Tableau handoff

Open [the packaged workbook](Zippto_Night_Owl.twbx) and follow the publishing
steps in the [Tableau guide](README.md).

Before publication, review each dashboard at presentation size.

1. Select a city and a week on the executive dashboard. Check that KPIs and
   trends change, then reset both controls.
2. Select Day and Night in the hour-band control. Check the night share and
   clear the selection. Switch the period to pre-launch and back.
3. Select a city bar on each operations view where applicable. Check the store
   detail and hover over hourly marks. Clear the selection.
4. Select a daypart in the executive comparison and check highlighting.
5. Select each experiment group and inspect the comparison marks and tooltips.
   Clear the group filter to compare both groups.
6. Inspect cohort cells, forecast interval charts and break-even values.
7. Publish, verify the public dashboard tabs, and add the resulting URL to
   the project README.

## Optional parameter control

The delivered workbook uses native filters. To add a gross/net GMV selector
in Tableau, create a string parameter named **GMV basis** with list values
**Net GMV** and **Gross GMV**. Set the default to **Net GMV**. Create a
calculated field using

```text
IF [GMV basis] = "Gross GMV" THEN [GMV] ELSE [Net GMV] END
```

Replace the city chart measure with the sum of this field, show the parameter,
and add its control to the dashboard. Verify both values against the source
before saving the packaged workbook.
