import pandas as pd
import plotly.express as px


def chart_for_result(df: pd.DataFrame, kind: str, title: str):
    if df is None or df.empty:
        return None
    if kind == "line":
        return px.line(df, x=df.columns[0], y=df.columns[1], markers=True, title=title)
    if kind == "comparison":
        x = df.columns[0]
        numeric = [c for c in df.columns if c != x and pd.api.types.is_numeric_dtype(df[c])]
        if numeric:
            return px.bar(df, x=x, y=numeric[:2], barmode="group", title=title)
    if kind == "none":
        return None
    if len(df.columns) >= 2:
        return px.bar(df, x=df.columns[0], y=df.columns[1], title=title)
    return None
