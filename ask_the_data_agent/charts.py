"""Choose charts from actual result values, including restored chat results."""
from dataclasses import dataclass
import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go

PALETTE = ("#4d58d9", "#16836b", "#d97706", "#64748b")
IDENTIFIER = re.compile(r"(^id$|_id$|^id_|^rank$|_rank$)", re.I)
NUMBER_TEXT = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")
TIME_NAME = re.compile(r"(^|_)(date|day|week|month|year|hour|timestamp|time|ds)(_|$)", re.I)


def label(name):
    return str(name).replace("_", " ").strip().capitalize()


def unit(name):
    text = str(name).lower().replace("_", " ")
    words = set(text.split())
    if words & {"pct", "percent", "percentage", "rate", "lift", "share"}:
        return "percent"
    if words & {"cm", "gmv", "aov", "revenue", "profit", "profitability", "margin",
                "contribution", "cost", "costs", "fee", "fees", "discount", "price", "inr"}:
        return "inr"
    if words & {"orders", "order", "customers", "users", "stores", "count", "counts",
                "volume", "units", "rows"}:
        return "count"
    return "number"


def numeric_series(series):
    """Parse numeric results and common display-formatted INR/percent values."""
    if pd.api.types.is_bool_dtype(series):
        return None
    if pd.api.types.is_numeric_dtype(series):
        result = pd.to_numeric(series, errors="coerce").astype(float)
    else:
        def parse(value):
            if not isinstance(value, str):
                return np.nan
            s = value.strip().replace("−", "-").replace("₹", "").replace(",", "").strip()
            if s.endswith("%"):
                s = s[:-1].strip()
            if s.startswith("(") and s.endswith(")"):
                s = "-" + s[1:-1].strip()
            return float(s) if NUMBER_TEXT.fullmatch(s) else np.nan
        result = series.map(parse).astype(float)
    result = result.replace([np.inf, -np.inf], np.nan)
    nonempty = int(series.notna().sum())
    return result if nonempty and result.notna().sum() >= max(1, nonempty * .9) else None


@dataclass
class ChartSpec:
    kind: str
    frame: pd.DataFrame
    x: str
    values: list
    units: dict
    note: str = ""
    group: str | None = None


def chart_spec(df, hint="none"):
    if df is None or df.empty or not df.columns.is_unique:
        return None
    frame = df.copy()
    measures, dimensions, times = [], [], []
    for col in frame.columns:
        s = frame[col]
        name = str(col)
        if ((TIME_NAME.search(name) and unit(name) == "number")
                or pd.api.types.is_datetime64_any_dtype(s)):
            if s.nunique(dropna=True) >= 2 and s.notna().sum() >= 2:
                times.append(col)
            continue
        numbers = numeric_series(s)
        if numbers is not None and not IDENTIFIER.search(name):
            if numbers.notna().sum():
                frame[col] = numbers
                measures.append(col)
        elif s.nunique(dropna=True) >= 2 and s.notna().sum() >= 2:
            dimensions.append(col)
    units = {c: unit(c) for c in measures}
    if not measures or not any((frame[c].abs() > 0).any() for c in measures):
        return None

    # A single aggregate row can still compare several like-for-like amounts.
    if len(frame) == 1:
        groups = {}
        for col in measures:
            if units[col] != "number" and pd.notna(frame[col].iloc[0]):
                groups.setdefault(units[col], []).append(col)
        groups = {u: cols for u, cols in groups.items()
                  if any(abs(frame[c].iloc[0]) > 0 for c in cols)}
        group = max(groups.values(), key=len, default=[])
        if len(group) < 2:
            return None
        group = group[:8]
        data = pd.DataFrame({"Metric": [label(c) for c in group],
                             "Value": [frame[c].iloc[0] for c in group]})
        return ChartSpec("horizontal", data, "Metric", ["Value"], {"Value": units[group[0]]})

    dimension = times[0] if times else (dimensions[0] if dimensions else None)
    if dimension is not None:
        valid = frame.dropna(subset=[dimension]).copy()
        if valid[dimension].nunique() < 2:
            return None
        first = next(c for c in measures if (frame[c].abs() > 0).any())
        if (not times and IDENTIFIER.search(str(dimension)) and len(valid) >= 8
                and valid[first].nunique() >= 3):
            return ChartSpec("histogram", valid, first, [], units)
        values = [c for c in measures if units[c] == units[first]
                  and (frame[c].abs() > 0).any()][:3]
        valid = valid.dropna(subset=values, how="all")
        if valid.empty:
            return None
        note = ""
        if times and valid[dimension].nunique() > 500:
            return None
        if not times and valid[dimension].nunique() > 24:
            valid = valid.assign(_magnitude=valid[first].abs()).nlargest(20, "_magnitude")
            note = "Top 20 rows by absolute value of " + label(first) + "."
        group = None
        if valid[dimension].duplicated().any():
            group = next((c for c in dimensions if c != dimension
                          and 2 <= valid[c].nunique() <= 8
                          and not valid.duplicated([dimension, c]).any()), None)
            if group is None:
                # Do not silently aggregate different groups or periods.
                return None
            values = [first]
            valid = valid.dropna(subset=[group])
        kind = "line" if times else ("horizontal" if len(values) == 1 else "bar")
        if times:
            valid = valid.sort_values(dimension)
        elif kind == "horizontal":
            valid = valid.sort_values(first)
        return ChartSpec(kind, valid, dimension, values, units, note, group)

    # Numeric pairs can show a relationship without a categorical dimension.
    if len(frame) >= 3 and len(measures) >= 2:
        x, y = measures[:2]
        valid = frame.dropna(subset=[x, y])
        if valid[x].nunique() >= 2 and valid[y].nunique() >= 2:
            return ChartSpec("scatter", valid, x, [y], units)
    if len(measures) == 1 and len(frame) >= 8 and frame[measures[0]].nunique() >= 3:
        return ChartSpec("histogram", frame, measures[0], [], units)
    return None


def infer_chart_kind(df):
    spec = chart_spec(df)
    if spec is None:
        return "none"
    return {"horizontal": "comparison", "bar": "comparison"}.get(spec.kind, spec.kind)


def axis_format(fig, axis, name, value_unit):
    title = label(name)
    if name == "Value" and value_unit == "inr":
        title = "Amount (₹)"
    options = {"title_text": title, "tickformat": ",.2f"}
    if value_unit == "inr":
        options["tickprefix"] = "₹"
    elif value_unit == "percent":
        options["ticksuffix"] = "%"
    getattr(fig, "update_" + axis + "axes")(**options)


def chart_for_result(df, kind="none", title=""):
    spec = chart_spec(df, kind)
    if spec is None:
        return None
    data, x, values = spec.frame, spec.x, spec.values
    fig = go.Figure()
    if spec.kind == "horizontal":
        y = values[0]
        if spec.group:
            for i, (group, rows) in enumerate(data.groupby(spec.group, sort=False)):
                fig.add_bar(x=rows[y], y=rows[x].astype(str), orientation="h",
                            marker_color=PALETTE[i % len(PALETTE)], name=str(group))
        else:
            colors = ["#c2413b" if value < 0 else "#16836b" for value in data[y]]
            fig.add_bar(x=data[y], y=data[x].astype(str), orientation="h",
                        marker_color=colors, name=label(y))
        fig.update_traces(hovertemplate="%{y}<br>%{x:,.2f}<extra></extra>")
        axis_format(fig, "x", y, spec.units[y])
        fig.update_yaxes(title_text="", automargin=True)
    elif spec.kind == "histogram":
        fig.add_histogram(x=data[x].dropna(), marker_color=PALETTE[0])
        axis_format(fig, "x", x, spec.units[x])
        fig.update_yaxes(title_text="Rows")
    elif spec.group:
        y = values[0]
        for i, (group, rows) in enumerate(data.groupby(spec.group, sort=False)):
            color = PALETTE[i % len(PALETTE)]
            if spec.kind == "line":
                fig.add_scatter(x=rows[x], y=rows[y], mode="lines+markers", name=str(group),
                                line=dict(color=color))
            else:
                fig.add_bar(x=rows[x].astype(str), y=rows[y], name=str(group), marker_color=color)
        fig.update_xaxes(title_text=label(x))
        axis_format(fig, "y", y, spec.units[y])
    else:
        for i, y in enumerate(values):
            if spec.kind in ("line", "scatter"):
                fig.add_scatter(x=data[x], y=data[y], mode="markers" if spec.kind == "scatter"
                                else "lines+markers", name=label(y),
                                line=dict(color=PALETTE[i]), marker=dict(color=PALETTE[i]))
            else:
                fig.add_bar(x=data[x].astype(str), y=data[y], name=label(y),
                            marker_color=PALETTE[i])
        if spec.kind == "scatter":
            axis_format(fig, "x", x, spec.units[x])
        else:
            fig.update_xaxes(title_text=label(x), automargin=True)
        axis_format(fig, "y", values[0] if len(values) == 1 else "Value", spec.units[values[0]])
    heading = str(title).strip()
    if not heading or len(heading) > 72 or heading.lower() in ("data-derived cfo analysis", "result"):
        heading = ("Financial comparison" if x == "Metric" else
                   label(values[0] if values else x))
    fig.update_layout(template="plotly_white", height=380, autosize=True,
                      title=dict(text=heading, x=.02, xanchor="left", font=dict(size=17)),
                      margin=dict(l=35, r=25, t=60, b=50), barmode="group",
                      showlegend=len(values) > 1 or bool(spec.group), legend_title_text="",
                      paper_bgcolor="white", plot_bgcolor="white",
                      hovermode="closest", font=dict(color="#17253b"))
    if spec.note:
        fig.add_annotation(text=spec.note, xref="paper", yref="paper", x=0, y=-.22,
                           showarrow=False, font=dict(size=11, color="#63748b"))
        fig.update_layout(margin=dict(b=80))
    return fig
