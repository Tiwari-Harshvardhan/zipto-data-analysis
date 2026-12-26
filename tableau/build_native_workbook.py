"""Build native sheets and dashboards from a Tableau 2026.1 saved template.

Open the result in Tableau and validate it before publication. This script uses
the native template's connection, worksheet and dashboard structures.
"""
from copy import deepcopy
from pathlib import Path
import csv
import json
import uuid
import xml.etree.ElementTree as E
import zipfile

import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
TEMPLATE = HERE / "native_template.twb"
USER_NS = "http://www.tableausoftware.com/xml/user"
E.register_namespace("user", USER_NS)


def uid():
    return "{" + str(uuid.uuid4()).upper() + "}"


def elem(parent, tag, **attrs):
    return E.SubElement(parent, tag, {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def caption(field):
    return field.replace("_", " ").title().replace("Gmv", "GMV").replace("Cm ", "CM ")


def field_types(filename):
    frame = pd.read_csv(DATA / filename)
    result = {}
    for col, dtype in frame.dtypes.items():
        if pd.api.types.is_bool_dtype(dtype):
            kind = "string"
        elif pd.api.types.is_integer_dtype(dtype):
            kind = "integer"
        elif pd.api.types.is_numeric_dtype(dtype):
            kind = "real"
        else:
            kind = "string"
        result[col] = kind
    return result


def create_extract(filename, types):
    from tableauhyperapi import (HyperProcess, Telemetry, Connection, CreateMode,
                                 TableDefinition, TableName, SqlType, Inserter)
    folder = DATA / "Extracts"
    folder.mkdir(exist_ok=True)
    path = folder / (Path(filename).stem + ".hyper")
    if path.exists() and path.stat().st_mtime >= (DATA / filename).stat().st_mtime:
        return path
    frame = pd.read_csv(DATA / filename)
    sql = {"string": SqlType.text(), "integer": SqlType.big_int(), "real": SqlType.double()}
    definition = TableDefinition(TableName("Extract", "Extract"), [
        TableDefinition.Column(name, sql[kind]) for name, kind in types.items()
    ])
    def rows():
        for values in frame.itertuples(index=False, name=None):
            yield tuple(None if pd.isna(v) else str(v) if types[c] == "string"
                        else int(v) if types[c] == "integer" else float(v)
                        for c, v in zip(types, values))
    with HyperProcess(Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU) as hyper:
        with Connection(hyper.endpoint, path, CreateMode.CREATE_AND_REPLACE) as connection:
            connection.catalog.create_schema("Extract")
            connection.catalog.create_table(definition)
            with Inserter(connection, definition) as inserter:
                inserter.add_rows(rows())
                inserter.execute()
    return path


def make_source(proto, filename, index, dimensions, calculations=None):
    source = deepcopy(proto)
    stem = Path(filename).stem
    dsid = f"federated.zippto{index:04d}"
    scan = f"textscan.zippto{index:04d}"
    objid = f"{filename}_{index:032X}"
    source.attrib.update(name=dsid, caption=caption(stem))
    for child in list(source):
        if child.tag not in {"connection", "aliases", "extract", "layout", "object-graph"}:
            source.remove(child)
    connection = source.find("connection")
    named = connection.find("./named-connections/named-connection")
    named.attrib.update(name=scan, caption=stem)
    named.find("connection").attrib.update(directory="Data", filename=filename)
    relation = connection.find("relation")
    relation.attrib.update(connection=scan, name=filename, table=f"[{stem}#csv]")
    types = field_types(filename)
    extract_path = create_extract(filename, types)
    cols = relation.find("columns")
    cols.clear()
    cols.attrib.update({"character-set": "UTF-8", "header": "yes", "locale": "en_IN", "separator": ","})
    for i, (field, kind) in enumerate(types.items()):
        elem(cols, "column", datatype=kind, name=field, ordinal=i)
    records = connection.find("metadata-records")
    prototypes = {}
    for record in list(records):
        if record.get("class") == "column":
            prototypes.setdefault(record.findtext("local-type"), deepcopy(record))
            records.remove(record)
        else:
            record.find("parent-name").text = f"[{filename}]"
    for i, (field, kind) in enumerate(types.items()):
        rec = deepcopy(prototypes[kind])
        for tag, value in {
            "remote-name": field, "local-name": f"[{field}]", "parent-name": f"[{filename}]",
            "remote-alias": field, "ordinal": str(i), "object-id": f"[{objid}]",
        }.items():
            rec.find(tag).text = value
        records.append(rec)
    extract = source.find("extract")
    extract_connection = extract.find("connection")
    extract_connection.set("dbname", f"Data/Extracts/{extract_path.name}")
    extract_connection.attrib.pop("update-time", None)
    extract_records = extract_connection.find("metadata-records")
    extract_prototypes = {}
    for rec in list(extract_records):
        extract_prototypes.setdefault(rec.findtext("local-type"), deepcopy(rec))
        extract_records.remove(rec)
    for i, (field, kind) in enumerate(types.items()):
        rec = deepcopy(extract_prototypes[kind])
        for tag, value in {
            "remote-name": field, "local-name": f"[{field}]", "parent-name": "[Extract]",
            "remote-alias": field, "ordinal": str(i), "family": filename, "object-id": f"[{objid}]",
        }.items():
            node = rec.find(tag)
            if node is None:
                node = elem(rec, tag)
            node.text = value
        extract_records.append(rec)
    graph = source.find("./object-graph/objects/object")
    graph.attrib.update(caption=filename, id=objid)
    props = graph.find("properties")
    props.remove(props.find("relation"))
    props.append(deepcopy(relation))
    column_nodes = []
    for field, kind in types.items():
        dim = field in dimensions or kind == "string"
        node = elem(source, "column", caption=caption(field), datatype=kind, name=f"[{field}]",
                    role="dimension" if dim else "measure", type="nominal" if dim else "quantitative")
        if field in {"gmv", "net_gmv", "rider_cost", "night_store_cost", "cm_before_fixed",
                     "cm_after_store_cost", "breakeven_orders_exact"}:
            if field != "breakeven_orders_exact":
                node.set("default-format", 'c"₹"#,##0.00')
        column_nodes.append(node)
    for field, formula in (calculations or {}).items():
        col = elem(source, "column", caption=field, datatype="real", name=f"[{field}]",
                   role="measure", type="quantitative")
        elem(col, "calculation", **{"class": "tableau", "formula": formula})
        if field in {"Night share", "On time rate", "Refund rate"}:
            col.set("default-format", "p0.0%")
        if field in {"AOV", "CM per order", "Total CM", "Net GMV crore", "City GMV selected"}:
            col.set("default-format", 'c"₹"#,##0.00')
        column_nodes.append(col)
        types[field] = "real"
    for col in column_nodes:
        source.remove(col)
    for i, col in enumerate(column_nodes, list(source).index(source.find("aliases")) + 1):
        source.insert(i, col)
    return source, {"id": dsid, "caption": caption(stem), "types": types,
                    "dims": set(dimensions) | {f for f, t in types.items() if t == "string"},
                    "source": source}


def instance(ds, field, agg=None):
    if agg is None:
        suffix = "nk" if ds["types"][field] == "string" else "ok"
        return f"none:{field}:{suffix}"
    prefix = {"User": "usr", "Count": "cnt", "Avg": "avg", "Sum": "sum"}[agg]
    return f"{prefix}:{field}:qk"


def ref(ds, field, agg=None):
    return f'[{ds["id"]}].[{instance(ds, field, agg)}]'


def add_filter(view, ds, field, value=None):
    level = instance(ds, field)
    f = elem(view, "filter", **{"class": "categorical", "column": ref(ds, field)})
    if (value is None and field in {"city", "week", "hour_band", "period", "experiment_group"}) or field == "period":
        f.set("filter-group", str({"city": 11, "week": 12, "hour_band": 13,
                                   "period": 14, "experiment_group": 15}[field]))
    if value is None:
        g = elem(f, "groupfilter", function="level-members", level=f"[{level}]")
        g.set(f"{{{USER_NS}}}ui-enumeration", "all")
        g.set(f"{{{USER_NS}}}ui-marker", "enumerate")
    else:
        elem(f, "groupfilter", function="member", level=f"[{level}]", member=f'"{value}"')


def make_sheet(proto, name, ds, row=None, col=None, mark="Bar", color=None,
               text=None, filters=None, tooltip=None):
    sheet = deepcopy(proto)
    sheet.set("name", name)
    sheet.find("simple-id").set("uuid", uid())
    table = sheet.find("table")
    table.clear()
    view = elem(table, "view")
    dss = elem(view, "datasources")
    elem(dss, "datasource", caption=ds["caption"], name=ds["id"])
    deps = elem(view, "datasource-dependencies", datasource=ds["id"])
    uses = [v for v in [row, col, color, text, *(tooltip or [])] if v]
    for field, agg in uses:
        source_col = next(c for c in ds["source"].findall("column") if c.get("name") == f"[{field}]")
        if not any(c.get("name") == f"[{field}]" for c in deps.findall("column")):
            deps.append(deepcopy(source_col))
        inst = f"[{instance(ds, field, agg)}]"
        if not any(c.get("name") == inst for c in deps.findall("column-instance")):
            elem(deps, "column-instance", column=f"[{field}]", derivation=agg or "None",
                 name=inst, pivot="key", type="quantitative" if agg else
                 ("nominal" if ds["types"][field] == "string" else "ordinal"))
    for field, value in (filters or {}).items():
        if not any(c.get("name") == f"[{field}]" for c in deps.findall("column")):
            source_col = next(c for c in ds["source"].findall("column") if c.get("name") == f"[{field}]")
            deps.append(deepcopy(source_col))
        inst = f"[{instance(ds, field)}]"
        if not any(c.get("name") == inst for c in deps.findall("column-instance")):
            elem(deps, "column-instance", column=f"[{field}]", derivation="None",
                 name=inst, pivot="key", type="nominal" if ds["types"][field] == "string" else "ordinal")
        add_filter(view, ds, field, value)
    elem(view, "aggregation", value="true")
    if mark == "Bar" and row and col and row[1] is None and col[1] in {"Sum", "Avg"}:
        sorts = E.Element("shelf-sorts")
        elem(sorts, "shelf-sort-v2", **{
            "dimension-to-sort": ref(ds, *row), "direction": "DESC",
            "is-on-innermost-dimension": "true", "measure-to-sort-by": ref(ds, *col),
            "shelf": "rows",
        })
        view.insert(list(view).index(view.find("aggregation")), sorts)
    style = elem(table, "style")
    rule = elem(style, "style-rule", element="worksheet")
    elem(rule, "format", attr="background-color", value="#FFFFFF")
    panes = elem(table, "panes")
    pane = elem(panes, "pane", selection_relaxation_option="selection-relaxation-allow")
    elem(elem(pane, "view"), "breakdown", value="auto")
    elem(pane, "mark", **{"class": mark})
    enc = elem(pane, "encodings")
    for kind, field in [("color", color), ("text", text)]:
        if field:
            elem(enc, kind, column=ref(ds, *field))
    if tooltip:
        formatted = elem(elem(pane, "customized-tooltip"), "formatted-text")
        for field, agg in tooltip:
            elem(formatted, "run").text = f"{caption(field)}: <{ref(ds, field, agg)}>\n"
    rule = elem(elem(pane, "style"), "style-rule", element="mark")
    loss = any(s in name.lower() for s in ["night margin", "cm per order", "contribution per order"])
    elem(rule, "format", attr="mark-color", value="#C44747" if loss else "#167C80")
    if color and color[0] == "hour_band":
        color_rule = elem(style, "style-rule", element="mark")
        palette = elem(color_rule, "encoding", attr="color", field=f"[{instance(ds, 'hour_band')}]", type="palette")
        colors = {"Day": "#167C80", "Night": "#C44747" if loss else "#D49A32"}
        for label, hue in colors.items():
            elem(elem(palette, "map", to=hue), "bucket").text = f'"{label}"'
    if mark == "Text":
        elem(rule, "format", attr="font-size", value="12" if "note" in name.lower() else "24")
    elem(table, "rows").text = ref(ds, *row) if row else ""
    elem(table, "cols").text = ref(ds, *col) if col else ""
    return sheet


def make_dashboard(proto, name, layout, filters):
    dash = deepcopy(proto)
    dash.set("name", name)
    dash.find("simple-id").set("uuid", uid())
    dash.find("size").attrib.clear()
    dash.find("size").attrib.update(minwidth="1440", maxwidth="1440", minheight="1000", maxheight="1000")
    for tag in ["devicelayouts", "datasources", "datasource-dependencies"]:
        node = dash.find(tag)
        if node is not None:
            dash.remove(node)
    zones = dash.find("zones")
    zones.clear()
    root = elem(zones, "zone", id=1, type_v2="layout-basic", x=0, y=0, w=100000, h=100000)
    style_proto = proto.find(".//zone-style")
    title = elem(root, "zone", id=2, type_v2="title", x=0, y=0, w=100000, h=5000)
    title.append(deepcopy(style_proto))
    for i, (sheet, x, y, w, h) in enumerate(layout, 3):
        zone = elem(root, "zone", id=i, name=sheet, x=x, y=y, w=w, h=h)
        zone.append(deepcopy(style_proto))
    control_count = len(filters)
    for i, (sheet, ds, field) in enumerate(filters, 100):
        zone = elem(zones, "zone", id=i, name=sheet, type_v2="filter", mode="checkdropdown",
                    param=ref(ds, field), x=(i-100)*(100000//control_count), y=5000,
                    w=100000//control_count, h=8000)
        zone.append(deepcopy(style_proto))
    return dash


def main():
    root = E.parse(TEMPLATE).getroot()
    assert root.get("source-build", "").startswith("2026.1")
    old_manifest = root.find("document-format-change-manifest")
    position = list(root).index(old_manifest)
    root.remove(old_manifest)
    root.insert(position, E.parse(HERE / "native_sort_manifest.xml").getroot())
    source_proto = deepcopy(root.find("./datasources/datasource"))
    sheet_proto = deepcopy(root.find("./worksheets/worksheet"))
    dash_proto = deepcopy(root.find("./dashboards/dashboard"))
    window_proto = deepcopy(root.find("./windows/window[@class='worksheet']"))
    dash_window_proto = deepcopy(root.find("./windows/window[@class='dashboard']"))
    for tag in ["datasources", "worksheets", "dashboards", "windows", "thumbnails", "mapsources"]:
        node = root.find(tag)
        if node is not None:
            if tag in {"thumbnails", "mapsources"}:
                root.remove(node)
            else:
                node.clear()
    sources, sheets, dashboards, windows = [root.find(t) for t in
                                         ["datasources", "worksheets", "dashboards", "windows"]]
    specs = [
        ("dashboard_order_cube.csv", {"hour"}, {
            "AOV": "SUM([gmv]) / SUM([delivered_orders])",
            "Net GMV crore": "SUM([net_gmv]) / 10000000",
            "CM per order": "(SUM([cm_before_fixed]) - SUM([night_store_cost])) / SUM([delivered_orders])",
            "Night share": 'SUM(IF [hour_band] = "Night" THEN [delivered_orders] ELSE 0 END) / SUM([delivered_orders])',
            "On time rate": "SUM([on_time_orders]) / SUM([delivered_orders])",
            "Refund rate": "SUM([refunded_orders]) / SUM([delivered_orders])",
            "Total CM": "SUM([cm_before_fixed]) - SUM([night_store_cost])",
        }),
        ("dashboard_store_nights.csv", {"night_date"}, None),
        ("dashboard_experiment.csv", set(), None),
        ("weekly_novelty_effect.csv", {"week_num"}, None),
        ("cohort_retention_long.csv", {"cohort_week", "week_lag"}, None),
        ("forecast_28d_overall_daily.csv", {"ds"}, None),
        ("forecast_28d_by_city_daily.csv", {"ds"}, None),
        ("breakeven_by_city.csv", set(), None),
        ("breakeven_by_store.csv", set(), None),
        ("dashboard_behavior.csv", set(), None),
        ("cm_by_week.csv", {"week_start_ist"}, None),
        ("dashboard_notes.csv", set(), None),
    ]
    data = []
    for index, (filename, dims, calcs) in enumerate(specs, 1):
        source, ds = make_source(source_proto, filename, index, dims, calcs)
        sources.append(source)
        data.append(ds)
    cube, ledger, exp, weekly, cohort, forecast, cityfc, be, bestore, behavior, weeks, notes = data
    # Sheet definitions use independent source grains to avoid multiplying measures.
    pages = []
    current = []
    def add(name, ds, **kwargs):
        if ds is cube:
            kwargs["filters"] = {"city": None, "week": None, "hour_band": None,
                                 **kwargs.get("filters", {})}
        if ds is exp:
            kwargs["filters"] = {"experiment_group": None, **kwargs.get("filters", {})}
        sheets.append(make_sheet(sheet_proto, name, ds, **kwargs))
        win = deepcopy(window_proto)
        win.set("name", name)
        win.find("simple-id").set("uuid", uid())
        right = win.find("./cards/edge[@name='right']")
        if right is not None:
            win.find("cards").remove(right)
        windows.append(win)
        current.append(name)
        return name
    post = {"period": "Post-launch"}
    for title, field, agg in [
        ("Delivered orders", "delivered_orders", "Sum"), ("Net GMV (₹ crore)", "Net GMV crore", "User"),
        ("Average order value", "AOV", "User"), ("Contribution per order", "CM per order", "User"),
        ("Night order share", "Night share", "User"),
    ]:
        add(title, cube, mark="Text", text=(field, agg), filters=post)
    add("City net GMV", cube, row=("city", None), col=("net_gmv", "Sum"), filters=post)
    add("Night vs day CM per order", cube, row=("hour_band", None), col=("CM per order", "User"),
        color=("hour_band", None), filters=post)
    add("Weekly delivered orders", cube, row=("delivered_orders", "Sum"), col=("week", None), mark="Line", filters=post)
    add("Weekly net GMV", cube, row=("net_gmv", "Sum"), col=("week", None), mark="Line", filters=post)
    add("Daypart orders", cube, row=("hour_band", None), col=("delivered_orders", "Sum"), filters=post)
    pages.append(("Zippto Night Owl — Executive Overview", current, "executive"))
    current = []
    add("Orders by hour", cube, row=("delivered_orders", "Sum"), col=("hour", None),
        color=("hour_band", None), filters={**post, "record_type": "Orders"})
    night = {**post, "hour_band": "Night"}
    add("City night margin", cube, row=("city", None), col=("Total CM", "User"), filters=night)
    add("Store night margin", cube, row=("store_id", None), col=("Total CM", "User"), filters=night)
    add("Rider cost by hour", cube, row=("rider_cost", "Sum"), col=("hour", None),
        mark="Line", filters={**post, "record_type": "Orders"})
    add("Night fixed cost", cube, row=("city", None), col=("night_store_cost", "Sum"), filters=night)
    add("Zero order store nights", cube, row=("city", None), col=("zero_order_store_nights", "Sum"),
        text=("zero_order_store_nights", "Sum"), filters=night)
    add("On time delivery", cube, row=("hour_band", None), col=("On time rate", "User"), filters=post)
    add("Refund rate", cube, row=("hour_band", None), col=("Refund rate", "User"), filters=post)
    add("Store hour detail", cube, row=("store_id", None), col=("hour", None),
        color=("delivered_orders", "Sum"), mark="Square", filters={**night, "record_type": "Orders"})
    pages.append(("Midnight Operations & Profitability", current, "operations"))
    current = []
    for name, metric in [
        ("Night orders per assigned user", "night_orders_per_user_itt_q12"),
        ("Night conversion", "conversion_rate_night"), ("All conversion", "conversion_rate_all"),
        ("Purchaser AOV", "aov_all_orders"),
        ("Night CM before store", "cm_before_store_per_order_night"),
    ]:
        add(name, exp, row=("experiment_group", None), col=("value", "Avg"), filters={"metric": metric},
            tooltip=[("lift_pct", "Avg"), ("ci_low", "Avg"), ("ci_high", "Avg"), ("p_value", "Avg")])
    add("Assigned users", exp, row=("experiment_group", None), col=("assigned_users", "Avg"),
        filters={"metric": "conversion_rate_night"})
    add("Weekly treatment lift", weekly, row=("night_orders_lift_pct", "Avg"), col=("week_num", None), mark="Line")
    add("Weekly treatment orders", weekly, row=("treat_night_orders_per_user", "Avg"), col=("week_num", None), mark="Line")
    add("Weekly control orders", weekly, row=("ctrl_night_orders_per_user", "Avg"), col=("week_num", None), mark="Line")
    add("Night order lift", exp, row=("experiment_group", None), col=("lift_pct", "Avg"),
        filters={"metric": "night_orders_per_user_itt_q12", "experiment_group": "free_delivery"})
    add("Night lift significance at 95%", exp, mark="Text", text=("significant_95", None),
        filters={"metric": "night_orders_per_user_itt_q12", "experiment_group": "free_delivery"})
    add("Experiment note", notes, mark="Text", text=("note", None), filters={"note_id": "experiment"})
    pages.append(("Free Delivery Experiment — Impact Analysis", current, "experiment"))
    current = []
    add("Day orders per customer", behavior, row=("customer_group", None), col=("value", "Avg"),
        filters={"Metric": "Day orders per customer"})
    add("Day repeat rate by customer", behavior, row=("customer_group", None), col=("value", "Avg"),
        filters={"Metric": "Day repeat rate (%)"})
    add("Night cohort retention", cohort, row=("cohort_week", None), col=("week_lag", None),
        mark="Square", color=("retention_pct", "Avg"), filters={"is_observed": "True"})
    for name, ds in [("Overall night forecast", forecast), ("City night forecast", cityfc)]:
        add(name, ds, row=("forecast_night_orders", "Avg"), col=("ds", None), mark="Line",
            color=("city", None) if ds is cityfc else None,
            tooltip=[("ci_95_low", "Avg"), ("ci_95_high", "Avg")])
    add("Forecast lower interval", forecast, row=("ci_95_low", "Avg"), col=("ds", None), mark="Line")
    add("Forecast upper interval", forecast, row=("ci_95_high", "Avg"), col=("ds", None), mark="Line")
    add("Break-even by city", be, row=("city", None), col=("breakeven_orders_exact", "Avg"))
    add("Break-even by store", bestore, row=("store_id", None), col=("breakeven_orders_exact", "Avg"))
    add("Customer note", notes, mark="Text", text=("note", None), filters={"note_id": "customer"})
    pages.append(("Customer Intelligence & Demand Forecast", current, "customer"))
    actions = E.Element("actions")
    for name, names, kind in pages:
        layout = []
        filter_zones = []
        if kind == "executive":
            for i, sheet in enumerate(names[:5]):
                layout.append((sheet, i*20000+500, 14000, 19000, 14000))
            for i, sheet in enumerate(names[5:7]):
                layout.append((sheet, 1000+i*49500, 29000, 48000, 34000))
            for i, sheet in enumerate(names[7:]):
                layout.append((sheet, 1000+i*33000, 64000, 32000, 34000))
        else:
            has_note = kind in {"experiment", "customer"}
            charts = names[:-1] if has_note else names
            rows = (len(charts)+2)//3
            available = 78000 if has_note else 84000
            for i, sheet in enumerate(charts):
                layout.append((sheet, 1000+(i%3)*33000, 14000+(i//3)*(available//rows),
                               32000, available//rows-1000))
            if has_note:
                layout.append((names[-1], 1000, 93000, 98000, 6000))
        if kind in {"executive", "operations"}:
            anchor = names[0] if kind == "executive" else names[0]
            filter_zones = [(anchor, cube, f) for f in ["city", "week", "hour_band", "period"]]
        elif kind == "experiment":
            filter_zones = [(names[0], exp, "experiment_group")]
        dashboards.append(make_dashboard(dash_proto, name, layout, filter_zones))
        win = deepcopy(dash_window_proto)
        win.set("name", name)
        win.find("simple-id").set("uuid", uid())
        viewpoints = win.find("viewpoints")
        viewpoints.clear()
        for sheet in names:
            elem(elem(viewpoints, "viewpoint", name=sheet), "zoom", type="entire-view")
        windows.append(win)
        if kind in {"executive", "operations"}:
            source_sheet = names[5] if kind == "executive" else names[1]
            action = elem(actions, "action", caption="Filter by city", name=f"[Action_{uuid.uuid4().hex.upper()}]")
            elem(action, "activation", auto_clear="true", type="on-select")
            elem(action, "source", dashboard=name, type="sheet", worksheet=source_sheet)
            command = elem(action, "command", command="tsc:tsl-filter")
            elem(command, "param", name="special-fields", value="all")
            elem(command, "param", name="target", value=name)
        if kind == "executive":
            highlight = elem(actions, "action", caption="Highlight daypart",
                             name=f"[Action_{uuid.uuid4().hex.upper()}]")
            elem(highlight, "activation", auto_clear="true", type="on-select")
            elem(highlight, "source", dashboard=name, type="sheet", worksheet="Daypart orders")
            command = elem(highlight, "command", command="tsc:brush")
            elem(command, "param", name="field-captions", value="Hour Band")
            elem(command, "param", name="target", value=name)
    root.insert(list(root).index(sheets), actions)
    # Tableau opens the last active window when no explicit start sheet is stored.
    executive_window = next(w for w in windows.findall("window")
                            if w.get("class") == "dashboard" and w.get("name") == pages[0][0])
    windows.remove(executive_window)
    windows.append(executive_window)
    windows.set("saved-dpi-scale-factor", "1.25")
    windows.set("source-height", "37")
    output = HERE / "Zippto_Night_Owl.twb"
    E.indent(root, space="  ")
    E.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)
    with zipfile.ZipFile(HERE / "Zippto_Night_Owl.twbx", "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(output, output.name)
        for filename, _, _ in specs:
            archive.write(DATA / filename, f"Data/{filename}")
            hyper = DATA / "Extracts" / (Path(filename).stem + ".hyper")
            archive.write(hyper, f"Data/Extracts/{hyper.name}")
    print(f"Created {output} and packaged workbook")


if __name__ == "__main__":
    main()
