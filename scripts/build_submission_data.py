"""Rebuild submission tables from local source files."""
from pathlib import Path
import ast
import json
import re

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "dataset/raw"
PROC = ROOT / "dataset/processed"
OUT = ROOT / "submission"
LAUNCH = pd.Timestamp("2026-09-28")
CITY = {
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "bengaluru": "Bengaluru", "banglore": "Bengaluru",
    "bangalore": "Bengaluru", "blr": "Bengaluru",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}


def write_text(name, text):
    (OUT / name).write_text(text, encoding="utf-8")


def normalize_city(raw):
    lower = raw.city.str.strip().str.lower()
    return lower.map(CITY).fillna(lower)


def audit(raw, clean, refunds):
    norm = raw.copy()
    norm["city"] = normalize_city(raw)
    dedup = norm.drop_duplicates()
    refund = dedup[(dedup.status == "REFUNDED") & ~dedup.is_test & (dedup.gmv < 0)]
    originals = dedup[dedup.gmv >= 0].copy()
    originals["_complete"] = originals.notna().sum(axis=1)
    unique_originals = originals.sort_values(
        ["order_id", "created_at", "_complete"], ascending=[True, True, False]
    ).drop_duplicates("order_id").drop(columns="_complete")
    eligible = unique_originals[(unique_originals.status == "DELIVERED") & ~unique_originals.is_test]
    z = raw.created_at.astype(str).str.strip().str.upper().str.endswith("Z")
    ids = raw.order_id.value_counts()
    conflicts = dedup.groupby("order_id", dropna=False).size()
    base = refund.order_id.astype(str).str.strip().str.replace(r"-[Rr]$", "", regex=True)
    matches = base.isin(set(eligible.order_id.astype(str).str.strip()))
    ctime = pd.to_datetime(clean.created_at_ist_naive)
    expected = clean.created_at.astype(str).str.strip()
    cz = expected.str.upper().str.endswith("Z")
    parsed = pd.Series(pd.NaT, index=clean.index, dtype="datetime64[ns]")
    parsed.loc[cz] = pd.to_datetime(expected[cz], utc=True, format="mixed").dt.tz_convert(
        "Asia/Kolkata").dt.tz_localize(None)
    parsed.loc[~cz] = pd.to_datetime(expected[~cz], format="mixed")
    assert (parsed == ctime).all(), "IST conversion mismatch"
    assert (ctime.dt.hour == clean.hour).all()
    assert ((ctime.dt.hour < 4) == clean.is_night).all()
    assert clean.order_id.is_unique and len(eligible) == len(clean)
    assert set(eligible.order_id) == set(clean.order_id)
    assert len(refund) == len(refunds) and matches.all()
    city_table = pd.DataFrame({"original_spelling": raw.city, "normalized_city": norm.city})
    city_table = city_table.groupby(["original_spelling", "normalized_city"], dropna=False).size().reset_index(name="rows")
    source = pd.crosstab(raw.source_system, z).rename(columns={True: "utc_z", False: "naive"})
    source.columns.name = None
    source = source.reset_index().to_dict("records")
    stages = [
        ("Raw transaction rows", len(raw)),
        ("Exact duplicate rows before city normalization", int(raw.duplicated().sum())),
        ("Rows after city normalization and exact deduplication", len(dedup)),
        ("Exact duplicates after city normalization", len(raw) - len(dedup)),
        ("Conflicting original rows removed by order ID", len(originals) - len(unique_originals)),
        ("Total duplicate rows removed", len(raw) - len(dedup) + len(originals) - len(unique_originals)),
        ("Raw rows marked test", int(raw.is_test.sum())),
        ("Raw refund rows", int(((raw.status == "REFUNDED") & (raw.gmv < 0)).sum())),
        ("Raw refunded GMV absolute", float(-raw.loc[(raw.status == "REFUNDED") & (raw.gmv < 0), "gmv"].sum())),
        ("Deduplicated rows marked test", int(dedup.is_test.sum())),
        ("Rows after original-ID deduplication, refunds retained", len(unique_originals) + int((dedup.gmv < 0).sum())),
        ("Test rows after original-ID deduplication", int(unique_originals.is_test.sum())),
        ("Non-test cancelled originals", int(((unique_originals.status == "CANCELLED") & ~unique_originals.is_test).sum())),
        ("Deduplicated non-test refund rows", len(refund)),
        ("Valid delivered orders", len(eligible)),
        ("Final cleaned analytical orders", len(clean)),
        ("Raw UTC Z rows", int(z.sum())),
        ("Raw naive timestamp rows", int((~z).sum())),
        ("Raw duplicate order IDs (distinct IDs)", int((ids > 1).sum())),
        ("Conflicting order IDs after normalized exact deduplication", int((conflicts > 1).sum())),
        ("Matched refund rows", int(matches.sum())),
        ("Unmatched refund rows", int((~matches).sum())),
        ("Refunded GMV absolute, deduplicated non-test", float(-refund.gmv.sum())),
        ("Cleaned linked refunded GMV", float(clean.refund_gmv_abs.sum())),
        ("Post-launch delivered orders", int((ctime >= LAUNCH).sum())),
        ("Post-launch night orders", int(((ctime >= LAUNCH) & clean.is_night).sum())),
    ]
    data = {"metrics": dict(stages), "city_variants": city_table.to_dict("records"),
            "timestamp_sources": source, "normalized_city_counts": norm.city.value_counts().to_dict(),
            "launch_ist": str(LAUNCH), "night_rule": "00:00 inclusive to 04:00 exclusive IST"}
    (OUT / "data_quality_audit.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    pd.DataFrame(stages, columns=["metric", "value"]).to_csv(OUT / "data_quality_audit.csv", index=False)
    md = ["# Data quality audit", "", "Counts are computed from the raw and processed CSVs. "
          "Raw row counts, distinct IDs and exclusions have different units and can overlap.", "",
          "| Measure | Value |", "|---|---:|"]
    md += [f"| {k} | {v:,.2f} |" if isinstance(v, float) else f"| {k} | {v:,} |" for k, v in stages]
    md += ["", "## City normalization", "", "| Original spelling | Normalized city | Rows |", "|---|---|---:|"]
    md += [f"| '{r.original_spelling}' | {r.normalized_city} | {r.rows:,} |" for r in city_table.itertuples()]
    md += ["", "### Normalized city totals", "", "| City | Raw rows after normalization |", "|---|---:|"]
    md += [f"| {city} | {count:,} |" for city, count in norm.city.value_counts().items()]
    md += ["", "## Timestamp source split", "", "| Source | UTC Z | Naive |", "|---|---:|---:|"]
    md += [f"| {r['source_system']} | {r.get('utc_z', 0):,} | {r.get('naive', 0):,} |" for r in source]
    md += ["", "## Method and reconciliation", "",
           "Normalize city spelling, then remove identical rows across all original columns. "
           "An order ID appearing twice is not necessarily an identical row. After exact deduplication, "
           "the EDA retains one original per order ID, sorting by raw timestamp ascending and then "
           "by completeness descending. The total removed includes these conflicting originals. "
           "Repeated refund IDs can represent separate reversal rows and are retained after exact deduplication. "
           "Refund IDs retain a -R or -r suffix "
           "in raw records. Strip that suffix to link reversals to the original order ID. "
           "Only non-test DELIVERED rows with nonnegative GMV enter the order table. "
           "Non-test REFUNDED rows with negative GMV are linked separately and never counted as deliveries.",
           "", "The timestamp source split supports the dataset convention that naive timestamps "
           "are already local IST. Z timestamps explicitly denote UTC and are converted to Asia/Kolkata "
           "before deriving date and hour. The script verifies every cleaned timestamp, hour and night flag. "
           "Launch is 28 September 2026 at 00:00 IST, and night is [00:00, 04:00) IST.",
           "", "Net GMV adds the signed refund to original GMV. The economics model reverses goods "
           "margin on the signed refund and discount, while retaining original delivery fees and "
           "incurred rider and packaging costs. Refund and test exclusions are applied after "
           "deduplication, so raw test counts and duplicate counts must not be added as disjoint exclusions.",
           "", "Rebuild with python scripts/build_submission_data.py from the repository root."]
    write_text("data_quality_audit.md", "\n".join(md) + "\n")


def balance(clean):
    assignment = pd.read_csv(RAW / "experiment_assignment.csv")
    customers = pd.read_csv(RAW / "customers.csv")
    assert assignment.customer_id.is_unique and customers.customer_id.is_unique
    pre = clean[pd.to_datetime(clean.created_at_ist_naive) < LAUNCH].copy()
    pre["day_order"] = (~pre.is_night).astype(int)
    hist = pre.groupby("customer_id").agg(pre_orders=("order_id", "size"),
        pre_gmv=("gmv", "sum"), pre_day_orders=("day_order", "sum"))
    users = assignment.merge(customers, on="customer_id", how="left", validate="one_to_one").merge(
        hist, on="customer_id", how="left", validate="one_to_one")
    assert users.city.notna().all() and users.signup_date.notna().all()
    for col in hist.columns:
        users[col] = users[col].fillna(0)
    users["signup_month"] = pd.to_datetime(users.signup_date).dt.to_period("M").astype(str)
    rows = []
    t = users.experiment_group == "free_delivery"
    assert set(users.experiment_group) == {"free_delivery", "control"}
    for col in ["pre_orders", "pre_gmv", "pre_day_orders"]:
        a, b = users.loc[t, col], users.loc[~t, col]
        sd = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        rows.append(dict(characteristic=col, level="mean", treatment=a.mean(), control=b.mean(),
                         smd=(a.mean()-b.mean())/sd if sd else 0,
                         p_value=stats.ttest_ind(a, b, equal_var=False).pvalue, method="Welch t"))
    for col in ["city", "signup_month"]:
        tab = pd.crosstab(users[col], users.experiment_group)
        p = stats.chi2_contingency(tab, correction=False).pvalue
        for level, counts in tab.iterrows():
            a = counts["free_delivery"] / t.sum()
            b = counts["control"] / (~t).sum()
            sd = np.sqrt((a*(1-a) + b*(1-b))/2)
            rows.append(dict(characteristic=col, level=level, treatment=a, control=b,
                             smd=(a-b)/sd if sd else 0, p_value=p, method="Pearson chi-square, omnibus"))
    result = pd.DataFrame(rows)
    result.to_csv(ROOT / "outputs/experiment/randomization_balance.csv", index=False)
    return users, result


QUESTIONS = [
    "How many delivered orders are there after cleaning (all 16 weeks)?",
    "What is net GMV by city since launch? Rank the cities.",
    "What share of orders since launch are night orders?",
    "What is average order value of night and day orders since launch?",
    "What is on-time percentage for night and day orders since launch?",
    "What is contribution margin per order for night and day since launch?",
    "Which city has the most negative contribution margin per night order?",
    "Of customers with at least one night order since launch, what percentage placed two or more?",
    "What is the refund rate for night and day since launch?",
    "How many duplicate order rows were removed?",
    "How many raw rows have UTC timestamps?",
    "How many night orders per assigned user did free delivery and control place, and what is the lift?",
]
INTERPRET = [
    "Counts delivered originals once, excluding tests and separate reversals.",
    "Net GMV subtracts linked refunds from original GMV.",
    "Night is determined by local IST hour.",
    "AOV uses original GMV per delivered order.",
    "On time means delivered minutes do not exceed promised minutes.",
    "Night includes eligible store-night fixed costs, including zero-order nights. Both day and night reverse goods margin on refunds. The older verification notebook omits that reversal.",
    "This ranks per order, which can differ from the ranking by total loss.",
    "The denominator contains night purchasers only.",
    "The rate is refunded GMV divided by original GMV.",
    "Includes exact duplicates after city normalization and conflicting original IDs removed by the EDA. The verification notebook Q10 counts exact duplicates only.",
    "The raw timestamp suffix Z identifies UTC.",
    "Intention-to-treat includes assigned users with zero night orders.",
]
SOURCES = ["dataset/processed/orders_delivered_clean.csv"] * 9 + [
    "dataset/raw/orders.csv", "dataset/raw/orders.csv",
    "dataset/raw/experiment_assignment.csv and dataset/processed/orders_delivered_clean.csv"]
for index in (5, 6):
    SOURCES[index] += " + dataset/raw/cost_sheet.json + dataset/raw/cost_rider_by_hour.csv + dataset/raw/stores.csv"


def answers(raw, clean):
    original_questions = re.findall(r"(?m)^\d+\.\s+(.+)$", (RAW / "questions.md").read_text(encoding="utf-8"))
    assert len(original_questions) == 12
    questions = [q.replace("**", "") for q in original_questions]
    sql = (ROOT / "sql/all_12_business_questions.sql").read_text(encoding="utf-8")
    blocks = re.split(r"(?m)^-- Q(\d+)\s*$", sql)
    con = duckdb.connect()
    con.execute(blocks[0])
    results, queries = {}, {}
    for i in range(1, len(blocks), 2):
        n = int(blocks[i])
        queries[n] = blocks[i+1].strip()
        results[n] = con.execute(queries[n]).fetchdf()
    con.close()
    assert len(results) == 12
    post = clean[pd.to_datetime(clean.created_at_ist_naive) >= LAUNCH].copy()
    costs = json.loads((RAW / "cost_sheet.json").read_text())
    rider = pd.read_csv(RAW / "cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
    stores = pd.read_csv(RAW / "stores.csv")
    days = (pd.to_datetime(clean.created_at_ist_naive).max().normalize() - LAUNCH).days + 1
    fixed = int(stores.night_enabled.sum()) * days * costs["night_store_cost_per_store_per_night_inr"]
    post["cm"] = (costs["gross_margin_on_goods"] * (post.gmv - post.discount + post.refund_gmv_signed - post.refund_discount_signed)
                  + post.delivery_fee - post.hour.map(rider) - costs["packaging_cost_per_order"])
    night = post[post.is_night]
    day = post[~post.is_night]
    assert int(results[1].iloc[0, 0]) == len(clean)
    assert np.isclose(results[2].net_gmv.sum(), post.net_gmv.sum())
    assert np.isclose(results[3].iloc[0, 0], 100*len(night)/len(post))
    for _, row in results[4].iterrows():
        assert np.isclose(row.aov, (night if row.is_night else day).gmv.mean())
    for _, row in results[5].iterrows():
        d = night if row.is_night else day
        assert np.isclose(row.on_time_pct, 100*(d.delivered_minutes <= d.promised_minutes).mean())
    assert np.isclose(results[6].iloc[0].cm_per_order, day.cm.mean())
    assert np.isclose(results[6].iloc[1].cm_per_order, (night.cm.sum()-fixed)/len(night))
    published = pd.read_csv(ROOT / "outputs/unit_economics/daypart_unit_economics.csv").set_index("daypart")
    assert np.isclose(published.loc["night", "contribution_margin"], night.cm.sum()-fixed)
    assert np.isclose(published.loc["day", "contribution_margin"], day.cm.sum())
    city_fixed = stores[stores.night_enabled].groupby("city").size() * days * costs["night_store_cost_per_store_per_night_inr"]
    city = night.groupby("city").cm.agg(["sum", "size"])
    city["per"] = (city["sum"]-city_fixed)/city["size"]
    assert results[7].iloc[0].city == city.per.idxmin()
    counts = night.groupby("customer_id").size()
    assert np.isclose(results[8].iloc[0, 0], 100*(counts >= 2).mean())
    for _, row in results[9].iterrows():
        d = night if row.is_night else day
        assert np.isclose(row.refund_pct, 100*d.refund_gmv_abs.sum()/d.gmv.sum())
    norm = raw.copy()
    norm["city"] = normalize_city(raw)
    distinct = norm.drop_duplicates()
    original = distinct[distinct.gmv >= 0]
    assert int(results[10].iloc[0, 0]) == norm.duplicated().sum() + original.order_id.duplicated().sum()
    assert int(results[11].iloc[0, 0]) == raw.created_at.str.strip().str.upper().str.endswith("Z").sum()
    assignment = pd.read_csv(RAW / "experiment_assignment.csv")
    user = assignment.merge(night.groupby("customer_id").size().rename("n"), on="customer_id", how="left")
    means = user.assign(n=user.n.fillna(0)).groupby("experiment_group").n.mean()
    assert np.isclose(results[12].iloc[0].treatment, means.free_delivery)
    assert np.isclose(results[12].iloc[0].control, means.control)
    # Compare with the saved verification notebook, accounting for its two
    # documented differences in refund treatment and duplicate definitions.
    notebook = json.loads((ROOT / "pandas_sql_verification.ipynb").read_text(encoding="utf-8"))
    saved_text = next(
        "".join(o.get("text", [])) + "".join(o.get("data", {}).get("text/plain", []))
        for cell in notebook["cells"] for o in cell.get("outputs", [])
        if "SQL/query reference" in ("".join(o.get("text", [])) +
                                    "".join(o.get("data", {}).get("text/plain", []))))
    saved = {}
    for line in saved_text.splitlines():
        match = re.search(r"\bQ(0[1-9]|1[0-2])\b", line)
        if match:
            saved[int(match.group(1))] = line[:match.start()].strip()
    assert len(saved) == 12
    def numbers(n):
        return [float(x) for x in re.findall(r"[-+]?\d+(?:\.\d+)?", saved[n])]
    # Printed notebook rows begin with the zero-based display index.
    def vals(n):
        return numbers(n)[1:]
    assert int(vals(1)[0]) == len(clean)
    city_dict = ast.literal_eval(saved[2][saved[2].index("{"):saved[2].rindex("}")+1])
    np.testing.assert_allclose(results[2].set_index("city").net_gmv.sort_index(),
                               pd.Series(city_dict).sort_index(), atol=0.02)
    assert abs(vals(3)[0] - results[3].iloc[0, 0]) < 0.000051
    for n, col in [(4, "aov"), (5, "on_time_pct"), (9, "refund_pct")]:
        by_band = results[n].set_index("is_night")[col]
        np.testing.assert_allclose(vals(n), [by_band[True], by_band[False]], atol=0.0051, rtol=0)
    gross_cm = (costs["gross_margin_on_goods"] * (post.gmv-post.discount) +
                post.delivery_fee - post.hour.map(rider) - costs["packaging_cost_per_order"])
    gross_night = gross_cm[post.is_night].sum()
    gross_day = gross_cm[~post.is_night].mean()
    np.testing.assert_allclose(vals(6), [(gross_night-fixed)/len(night), gross_day], atol=0.0051, rtol=0)
    assert results[7].iloc[0].city in saved[7]
    assert abs(vals(8)[0] - results[8].iloc[0, 0]) < 0.000051
    assert int(vals(10)[0]) == int(norm.duplicated().sum())
    assert int(vals(11)[0]) == int(results[11].iloc[0, 0])
    np.testing.assert_allclose(vals(12), results[12].iloc[0].to_numpy(dtype=float), atol=0.0051, rtol=0)
    (OUT / "notebook_verification.json").write_text(json.dumps({
        "questions_checked": 12, "status": "passed",
        "differences": ["Q6 uses refund-adjusted contribution in the published economics; the notebook uses original GMV.",
                        "Q7 ranking agrees, while refund-adjusted city margins differ.",
                        "Q10 notebook counts exact duplicates only; the EDA also removes conflicting original IDs."]
    }, indent=2), encoding="utf-8")
    def split(n, col, fmt):
        return "; ".join(("Night" if r.is_night else "Day") + " " + fmt(r[col])
                         for _, r in results[n].iterrows())
    values = {
        1: f"{results[1].iloc[0,0]:,}",
        2: "; ".join(f"{r.city} ₹{r.net_gmv:,.2f}" for r in results[2].itertuples()),
        3: f"{results[3].iloc[0,0]:.4f}%",
        4: split(4, "aov", lambda x: f"₹{x:,.2f}"),
        5: split(5, "on_time_pct", lambda x: f"{x:.4f}%"),
        6: split(6, "cm_per_order", lambda x: f"₹{x:,.2f}"),
        7: f"{results[7].iloc[0].city}, ₹{results[7].iloc[0].cm_per_order:,.2f} per order",
        8: f"{results[8].iloc[0,0]:.4f}%",
        9: split(9, "refund_pct", lambda x: f"{x:.4f}%"),
        10: f"{int(results[10].iloc[0,0]):,}", 11: f"{results[11].iloc[0,0]:,}",
        12: f"Free delivery {results[12].iloc[0].treatment:.6f}; control {results[12].iloc[0].control:.6f}; lift {results[12].iloc[0].lift_pct:.4f}%",
    }
    rows, md = [], ["# Twelve business answers", "",
        "Queries use DuckDB and run from the repository root. Execute the setup in "
        "[all_12_business_questions.sql](../sql/all_12_business_questions.sql) first. "
        "The following queries are identical to its Q blocks. Monetary values are INR.", ""]
    for n in range(1, 13):
        rows.append(dict(question_number=f"Q{n}", business_question=questions[n-1],
                         final_answer=values[n], interpretation=INTERPRET[n-1],
                         source=SOURCES[n-1], sql_reference=f"sql/all_12_business_questions.sql#Q{n}"))
        md += [f"## Q{n}. {questions[n-1]}", "", f"**Answer:** {values[n]}", "",
               INTERPRET[n-1], "", f"Source: {SOURCES[n-1]}", "", "~~~sql", queries[n], "~~~", ""]
    pd.DataFrame(rows).to_csv(OUT / "answers.csv", index=False)
    write_text("answers.md", "\n".join(md))


def main():
    OUT.mkdir(exist_ok=True)
    raw = pd.read_csv(RAW / "orders.csv")
    clean = pd.read_csv(PROC / "orders_delivered_clean.csv")
    refunds = pd.read_csv(PROC / "refunds_clean.csv")
    audit(raw, clean, refunds)
    answers(raw, clean)
    users, balance_table = balance(clean)
    print("Audit and all 12 SQL/pandas checks passed.")
    print(users.experiment_group.value_counts().to_string())
    print("Maximum absolute balance SMD:", balance_table.smd.abs().max())


if __name__ == "__main__":
    main()
