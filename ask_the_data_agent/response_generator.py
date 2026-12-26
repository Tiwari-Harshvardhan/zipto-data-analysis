def compact_result_markdown(df, max_rows: int = 30) -> str:
    if df is None or getattr(df, "empty", True):
        return "No rows."
    return df.head(max_rows).to_csv(index=False)


def compact_result_summary(df) -> str:
    if df is None or getattr(df, "empty", True):
        return "No matching records"
    return f"{len(df)} row(s); columns: {', '.join(str(column) for column in df.columns)}"


def csv_export(df):
    return df.to_csv(index=False).encode("utf-8-sig")
