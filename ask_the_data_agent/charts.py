import pandas as pd
import plotly.express as px


def chart_for_result(df, kind, title):
    if df is None or df.empty or kind == "none":
        return None
    numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if not numeric:
        return None
    if kind == "histogram":
        fig = px.histogram(df, x=numeric[0], title=title)
    else:
        labels = [c for c in df.columns if c not in numeric]
        x = labels[0] if labels else df.columns[0]
        values = [c for c in numeric if c != x and not str(c).endswith("_id")][:2]
        if not values:
            return None
        if kind == "line":
            fig = px.line(df, x=x, y=values, markers=True, title=title)
        elif len(values) == 1 and any(s in str(x).lower() for s in ("city", "store")):
            fig = px.bar(df.sort_values(values[0]), x=values[0], y=x,
                         orientation="h", title=title)
        else:
            fig = px.bar(df, x=x, y=values, barmode="group", title=title)
    fig.update_layout(template="plotly_white", colorway=["#4d58d9", "#17a398"],
                      margin=dict(l=25, r=25, t=55, b=35), legend_title_text="")
    for axis in fig.layout:
        if axis.startswith(("xaxis", "yaxis")):
            label = str(getattr(fig.layout[axis].title, "text", "") or "").lower()
            if any(word in label for word in ("margin", "cost", "revenue", "_cm", "profit")):
                fig.layout[axis].tickprefix = "₹"
                fig.layout[axis].tickformat = ",.2f"
    return fig
