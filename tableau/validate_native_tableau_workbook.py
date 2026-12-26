"""Check native workbook structure and packaged extract references."""
from pathlib import Path
from xml.etree import ElementTree as ET
import json
import zipfile
import csv

ROOT = Path(__file__).resolve().parent
TWB = ROOT / "Zippto_Night_Owl.twb"
TWBX = ROOT / "Zippto_Night_Owl.twbx"


def inspect(root, package_names=None):
    assert root.tag == "workbook", "Expected a Tableau workbook"
    assert root.get("version") and root.get("original-version"), "Missing version metadata"
    assert root.get("source-build"), "Missing source build"
    sources = root.findall("./datasources/datasource")
    source_ids = {s.get("name") for s in sources}
    assert len(source_ids) == len(sources) == 12, "Unexpected or duplicate sources"
    extracts = set()
    for source in sources:
        connection = source.find("./extract/connection")
        assert connection is not None and connection.get("class") == "hyper"
        name = connection.get("dbname")
        assert name and name.endswith(".hyper")
        extracts.add(name)
        if package_names is None:
            assert (ROOT / name).is_file(), f"Missing local extract {name}"
        else:
            assert name in package_names, f"Missing packaged extract {name}"
    sheets = root.findall("./worksheets/worksheet")
    sheet_names = {s.get("name") for s in sheets}
    assert len(sheet_names) == len(sheets) == 41
    for sheet in sheets:
        for source in sheet.findall("./table/view/datasources/datasource"):
            assert source.get("name") in source_ids, f"Unknown source in {sheet.get('name')}"
    dashboards = root.findall("./dashboards/dashboard")
    assert len(dashboards) == 4
    for dashboard in dashboards:
        for zone in dashboard.findall(".//zone"):
            name = zone.get("name")
            if name:
                assert name in sheet_names, f"Unknown worksheet {name}"
    dashboard_names = {d.get("name") for d in dashboards}
    actions = root.findall("./actions/action")
    for action in actions:
        source = action.find("source")
        assert source is not None
        assert source.get("dashboard") in dashboard_names
        assert source.get("worksheet") in sheet_names
    return {
        "version": root.get("version"),
        "source_build": root.get("source-build"),
        "datasource_count": len(sources),
        "extract_count": len(extracts),
        "worksheet_count": len(sheets),
        "dashboard_count": len(dashboards),
        "dashboard_names": [d.get("name") for d in dashboards],
        "action_count": len(actions),
    }


def main():
    workbook = TWB.read_bytes()
    local = inspect(ET.fromstring(workbook))
    with zipfile.ZipFile(TWBX) as archive:
        assert archive.testzip() is None, "Corrupt package"
        names = set(archive.namelist())
        assert archive.read(TWB.name) == workbook, "Packaged workbook differs"
        packaged = inspect(ET.fromstring(archive.read(TWB.name)), names)
    reconciliation = json.loads((ROOT / "data/dashboard_reconciliation.json").read_text(encoding="utf-8"))
    totals = dict(orders=0, post=0, night=0, net=0.0, fixed=0.0, night_cm=0.0, zero=0)
    with (ROOT / "data/dashboard_order_cube.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            orders = int(row["delivered_orders"])
            totals["orders"] += orders
            totals["net"] += float(row["net_gmv"])
            if row["period"] == "Post-launch":
                totals["post"] += orders
                if row["hour_band"] == "Night":
                    totals["night"] += orders
                    cost = float(row["night_store_cost"])
                    totals["fixed"] += cost
                    totals["night_cm"] += float(row["cm_before_fixed"]) - cost
                    totals["zero"] += int(row["zero_order_store_nights"])
    for actual, expected in [
        (totals["orders"], reconciliation["delivered_orders_all"]),
        (totals["post"], reconciliation["post_launch_orders"]),
        (totals["night"], reconciliation["night_orders"]),
        (totals["net"], reconciliation["net_gmv_all"]),
        (totals["fixed"], reconciliation["night_fixed_cost"]),
        (totals["night_cm"], reconciliation["night_cm_after_fixed"]),
        (totals["zero"], reconciliation["zero_order_store_nights"]),
    ]:
        assert abs(actual - expected) < 0.05, f"Reconciliation failed: {actual} vs {expected}"
    with (ROOT / "data/dashboard_experiment.csv").open(encoding="utf-8", newline="") as handle:
        assigned = {row["experiment_group"]: int(row["assigned_users"]) for row in csv.DictReader(handle)}
    assert sum(assigned.values()) == reconciliation["assigned_users"]
    result = {"twb": local, "twbx": packaged, "reconciliation": "passed", "ready": True}
    (ROOT / "native_workbook_validation.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
