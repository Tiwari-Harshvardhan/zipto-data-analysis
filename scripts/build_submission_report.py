"""Build judge-facing Markdown and A4 PDFs from verified local outputs.

Use --pdf-only after editing the Markdown sources manually. PDFs are rendered
locally with matplotlib. No network access is required.
"""
from pathlib import Path
import argparse
import json

import mistune
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SUB = ROOT / "submission"
OUT = ROOT / "outputs"
TABLEAU = "https://public.tableau.com/app/profile/harshvardhan.tiwari1777/viz/Zippto_Night_Owl/ZipptoNightOwlExecutiveOverview"
APP = "https://tiwari-harshvardhan-zipto-data-ana-ask-the-data-agentapp-bwtw4t.streamlit.app/"


def read(path):
    return pd.read_csv(ROOT / path)


def money(x):
    return f"₹{x:,.2f}"


def table(headers, rows):
    def safe(x):
        return str(x).replace("|", "/").replace("\n", " ")
    return "\n".join(["| " + " | ".join(map(safe, headers)) + " |",
                      "| " + " | ".join(["---"] * len(headers)) + " |"] +
                     ["| " + " | ".join(map(safe, row)) + " |" for row in rows])


def write(name, text):
    (SUB / name).write_text(text.strip() + "\n", encoding="utf-8")


def build_text():
    SUB.mkdir(exist_ok=True)
    audit = json.loads((SUB / "data_quality_audit.json").read_text(encoding="utf-8"))
    m = audit["metrics"]
    daypart = read("outputs/unit_economics/daypart_unit_economics.csv").set_index("daypart")
    city = read("outputs/profitability/cm_by_city.csv").sort_values("night_cm_per_order")
    hour = read("outputs/profitability/cm_by_hour.csv").sort_values("hour")
    store = read("outputs/profitability/cm_by_store_night.csv").sort_values("cm_per_order")
    exp = read("outputs/experiment/experiment_summary.csv")
    weekly = read("outputs/experiment/weekly_novelty_effect.csv")
    balance = read("outputs/experiment/randomization_balance.csv")
    verify = json.loads((SUB / "experiment_verification.json").read_text())
    bonus = read("outputs/bonus_analysis/night_vs_non_night_day_behavior.csv")
    forecast = read("outputs/forecast_night_demand/forecast_28d_city_totals.csv")
    validation = read("outputs/forecast_night_demand/holdout_validation_metrics.csv")
    answers = read("submission/answers.csv")
    n, d = daypart.loc["night"], daypart.loc["day"]
    h = city.iloc[0]
    worst_total = city.loc[city.night_cm.idxmin()]
    q12 = exp[exp.metric == "night_orders_per_user_itt_q12"].iloc[0]
    cm_exp = exp[exp.metric == "cm_before_store_per_assigned_user_night"].iloc[0]
    city_table = table(["City", "Night orders", "Fixed cost", "Night CM", "CM/order"],
        [(r.city, f"{r.night_orders:,}", money(r.night_store_cost), money(r.night_cm),
          money(r.night_cm_per_order)) for r in city.itertuples()])
    hour_table = table(["IST hour", "Orders", "CM before fixed", "Allocated fixed", "CM/order"],
        [(r.hour, f"{r.orders:,}", money(r.cm_before_store), money(r.allocated_night_store_cost),
          money(r.cm_per_order)) for r in hour.itertuples()])
    store_table = table(["Store", "City", "Night orders", "Night CM", "CM/order"],
        [(r.store_id, r.city, f"{r.night_orders:,}", money(r.night_cm), money(r.cm_per_order))
         for r in store.itertuples()])
    day_table = table(["Daypart", "Orders", "Net revenue", "Rider", "Packaging", "Fixed", "CM", "CM/order"],
        [(label, f"{int(r.orders):,}", money(r.net_revenue_after_refunds), money(r.rider_cost),
          money(r.packaging_cost), money(r.night_store_cost), money(r.contribution_margin),
          money(r.cm_per_order)) for label, r in [("Day", d), ("Night", n)]])
    methodology = ("Goods margin is 22% of GMV less discounts, plus delivery fees. "
        "Linked refunds reverse goods margin on signed GMV less signed discount. "
        "Subtract the IST-hour rider cost and ₹7 packaging once per delivered order. "
        "Subtract ₹2,300 per eligible night-enabled store per calendar night, including "
        "zero-order nights. Day orders carry no night fixed cost. Hourly fixed costs "
        "are allocated in proportion to night orders for reporting.")
    write("unit_economics_summary.md", f"""# Verified unit economics

{methodology}

## Day versus night

{day_table}

Night operations are margin-negative after fixed costs. Before fixed cost, night contribution is {money(n.contribution_margin+n.night_store_cost)}. The ledger contains {int(n.store_nights):,} eligible store-nights and {int(n.zero_order_store_nights):,} zero-order nights.

## City

{city_table}

{worst_total.city} has the largest total loss, while {h.city} has the lowest contribution per order.

## Hour

{hour_table}

## Store

{store_table}

Sources include the cost sheet, hourly rider schedule, cleaned orders and existing unit-economics and profitability outputs. Run scripts/verify_unit_economics.py to reproduce the reconciliation.""")
    exp_table = table(["Metric", "Treatment", "Control", "Difference", "Lift %", "95% CI for difference", "p", "Significant"],
        [(r.metric, f"{r.treat_value:.4f}", f"{r.ctrl_value:.4f}", f"{r.diff:.4f}", f"{r.lift_pct:.2f}",
          f"[{r.ci_low:.4f}, {r.ci_high:.4f}]", "0 (boot.)" if r.p_value == 0 else f"{r.p_value:.3g}",
          "Yes" if r.significant_95 else "No") for r in exp.itertuples()])
    week_table = table(["Week", "Treatment orders/user", "Control orders/user", "Lift %"],
        [(r.week_num, f"{r.treat_night_orders_per_user:.4f}", f"{r.ctrl_night_orders_per_user:.4f}",
          f"{r.night_orders_lift_pct:.2f}") for r in weekly.itertuples()])
    balance_table = table(["Characteristic", "Max abs. SMD", "Minimum p", "Method"],
        [(k, f"{v.smd.abs().max():.4f}", f"{v.p_value.min():.4g}", v.method.iloc[0])
         for k, v in balance.groupby("characteristic")])
    trend = verify["exploratory_week8_minus_week1"]
    write("experiment_analysis.md", f"""# Free-delivery experiment

## Assignment and balance

There are 21,098 free-delivery and 20,902 control users. All assigned users remain in ITT denominators, including non-purchasers. Balance uses city, signup month, pre-launch delivered orders, pre-launch GMV and pre-launch daytime order count. Numeric SMD is the mean difference divided by the pooled standard deviation. Categorical rows use level-proportion SMDs and an omnibus Pearson chi-square test. See [the full balance table](../outputs/experiment/randomization_balance.csv).

{balance_table}

The largest absolute SMD is {balance.smd.abs().max():.4f}, indicating close observed balance. This does not prove balance on unobserved characteristics. Multiple comparisons are descriptive.

## Outcomes

{exp_table}

Conversion and frequency use assigned users. AOV uses orders, and repeat rate conditions on purchasers. These conditional comparisons can change with treatment-induced selection. Contribution in this experiment is before shared fixed store costs and uses the notebook's original-order revenue definition. Do not allocate network fixed costs to individual arms. The confidence intervals are for absolute differences, in the metric's native units. Proportions are displayed as fractions. Percentage lift is relative to control.

The notebook uses pooled two-proportion z tests with unpooled Wald intervals, Welch tests for user frequency, and 2,000 seeded percentile bootstrap draws for financial metrics. Bootstrap resampling follows the notebook's order-level method for per-order metrics, which can understate uncertainty when orders from the same user are correlated. A bootstrap p of zero means no sampled differences crossed zero in the relevant tail, not a true zero probability.

## Novelty

{week_table}

Lift falls from {weekly.iloc[0].night_orders_lift_pct:.2f}% in week 1 to {weekly.iloc[-1].night_orders_lift_pct:.2f}% in week 8, with intervening fluctuations. The final week shows little observed lift. An exploratory user-level Welch comparison of week 8 minus week 1 changes gives a difference in changes of {trend['difference_in_changes']:.4f} orders per assigned user, p={trend['welch_p_value']:.3g}. This endpoint test is not a prespecified linear trend test.

The saved notebook was rerun with its original seed and its 11 outcome rows and eight weekly rows matched the saved outputs. Reproduce with scripts/verify_experiment.py. Existing charts are in [experiment outputs](../outputs/experiment/).""")
    memo = f"""# CFO decision memo

**ZIPTTO NIGHT OWL · FINANCE BRIEF**  
**To** CFO and Operations Leadership  
**Decision** Modify night operations through targeted cost and pricing tests.

## Recommendation

Keep the network open while testing targeted interventions in Hyderabad and Gurugram. Pause individual stores only where avoidable costs exceed lost variable contribution and customer spillovers are acceptable.

## Evidence

1. **Night economics** — {int(n.orders):,} night orders generated {money(n.contribution_margin)} after {money(n.night_store_cost)} in fixed costs. Contribution was {money(n.cm_per_order)} per order versus {money(d.cm_per_order)} by day.
2. **City exposure** — {h.city} had the lowest night contribution per order at {money(h.night_cm_per_order)}. {worst_total.city} had the largest total loss at {money(worst_total.night_cm)}.
3. **Free delivery** — Night orders per assigned user rose {q12.lift_pct:.2f}%, while night contribution per assigned user before fixed costs fell {abs(cm_exp.lift_pct):.2f}%. Volume alone did not improve economics.

## Actions

1. Test targeted delivery fees in the lowest-margin stores, with randomized holdouts and repeat-rate monitoring.
2. Negotiate rider rates and pool capacity in low-volume hours. Track variable contribution and service reliability weekly.
3. Review store-level break-even and fixed-cost contracts before selective closures. Retain stores whose variable contribution would be lost without meaningful savings.

## Risks and limits

Fixed costs may persist after closure. Demand and fee sensitivity may differ by city, and rider availability can constrain service. The experiment measures free delivery under the observed conditions, with possible network spillovers. Forecast intervals are wide and do not capture policy changes. Validate pricing and closure effects with controlled pilots.
"""
    write("CFO_Memo.md", memo)
    write("AI_Judgment.md", """# AI judgment

AI assistance was used to develop and debug the Ask the Data application and to help prepare analytical SQL, interpretation and submission documentation. Its outputs require independent checking.

## Verification

The pandas and DuckDB calculations were compared for all 12 questions. The audit rebuilt raw deduplication, timestamp conversion, refund links and test exclusions. Financial checks recomputed order-level contribution from the cost sheet and hourly rider schedule, and compared the store-night calendar and city, hour, store and daypart aggregates with saved outputs. The experiment notebook was rerun with its seeded bootstrap and compared with saved results. Pre-treatment balance and an exploratory endpoint test were calculated separately.

## A specific failure

When asked about stopping night orders at negative-margin Hyderabad stores, the agent asked the user to identify the store-level table, then repeated the question even after the user named cm_by_store_night.csv. The relevant source was already in the project. The response failed to discover and use the available store-grain evidence. The likely issue was missing or poorly selected schema context, although the screenshots alone cannot establish the model's internal cause. The application now catalogs available files and supplies matching schemas and dataset guidance to the analyst. Discovery still depends on the model selecting appropriate evidence.

An independent calculation uses the Hyderabad rows of the store-night output. Their after-fixed contribution totals −₹276,700.42, while contribution before fixed costs is ₹238,499.58 and fixed costs are ₹515,200. These values reconcile to the city output. Closing all such stores would only save the assumed avoidable share of fixed costs. The historical arithmetic alone cannot establish customer redistribution or causal demand effects.

The agent can also encounter provider failures or incomplete queries. Inspect its source and SQL evidence, and use the deterministic analytical outputs for consequential decisions.""")
    answer_table = table(["Question", "Answer"], [(r.question_number, r.final_answer) for r in answers.itertuples()])
    bonus_table = table(["Metric", "Night users", "Non-night users"],
        [(r[0], f"{r[1]:,.2f}", f"{r[2]:,.2f}") for r in bonus.itertuples(index=False, name=None)])
    forecast_table = table(["City", "Selected model", "Holdout WAPE", "28-day orders", "Summed daily 95% bounds"],
        [(r.city, r.selected_model, f"{r.holdout_wape_pct:.2f}%", f"{r.forecast_night_orders:,.0f}",
          f"{r.ci_95_low:,.0f}–{r.ci_95_high:,.0f}") for r in forecast.itertuples()])
    report = f"""# Zippto Night Owl

## India AI Open · Round 2 · Data Analyst Build

**Final analysis report**  
Prepared for the Zippto leadership team  
Decision focus · Night operations, unit economics and free delivery

<div class="pagebreak"></div>

## Executive summary

Modify night operations rather than closing the entire network. After fixed costs, {int(n.orders):,} night orders generated {money(n.contribution_margin)}, or {money(n.cm_per_order)} per order. Day contribution was {money(d.cm_per_order)} per order. {h.city} is weakest per order, while {worst_total.city} has the largest total night loss.

Free delivery increased night orders per assigned user by {q12.lift_pct:.2f}% but reduced night contribution per assigned user before fixed costs by {abs(cm_exp.lift_pct):.2f}%. Test targeted fees and rider-cost improvements before changing store coverage.

## Business context and data

Night is 00:00–03:59 IST. Launch begins 28 September 2026 at 00:00 IST. The project combines raw transaction and dimension files, canonical delivered orders and linked refunds, cost schedules, and customer-level experiment assignment. Post-launch analysis contains {m['Post-launch delivered orders']:,} deliveries, including {m['Post-launch night orders']:,} night orders.

## Data quality and reconciliation

The raw file contains {m['Raw transaction rows']:,} transaction rows. City normalization and exact deduplication removed {m['Exact duplicates after city normalization']:,} rows. Resolving conflicting original IDs removed another {m['Conflicting original rows removed by order ID']:,}. The final analytical table has {m['Final cleaned analytical orders']:,} delivered orders. Tests, cancellations and refunds are excluded from delivered-order counts. The {m['Matched refund rows']:,} deduplicated non-test refunds all match originals, with {money(m['Cleaned linked refunded GMV'])} linked refunded GMV.

UTC Z rows total {m['Raw UTC Z rows']:,}; naive rows total {m['Raw naive timestamp rows']:,}. Legacy POS uses UTC, while app timestamps are naive IST. Convert UTC before deriving local hour. The audit verifies all cleaned hours and night flags. The full stage reconciliation and city variants appear in [data quality audit](data_quality_audit.md).

<div class="pagebreak"></div>

## Unit economics

{methodology}

{day_table}

The cost calendar covers {int(n.store_nights):,} store-nights, including {int(n.zero_order_store_nights):,} with no orders. Night variable contribution is {money(n.contribution_margin+n.night_store_cost)}. Fixed costs are charged once per store-night, never once per order.

### City profitability

{city_table}

![Night contribution by city](../outputs/profitability/02_city_wise_night_cm.png)

<div class="pagebreak"></div>

## Hour and store economics

The hourly view allocates fixed cost across night orders for comparability. It does not measure the incremental cost of opening a particular hour. Store-level calculations use the store-night ledger. See [the full unit economics summary](unit_economics_summary.md) for hourly and store tables.

![Hourly profitability](../outputs/profitability/03_hour_wise_profitability.png)

Store closure savings depend on cost avoidability. A store with negative after-fixed contribution can still contribute positively before fixed costs. Assess demand migration and service coverage before closing it.

## Twelve business questions

{answer_table}

The exact executable DuckDB queries and interpretations are in [answers](answers.md) and [SQL](../sql/all_12_business_questions.sql). Q10 includes both exact duplicates and conflicting original IDs. The older verification notebook counts only exact duplicates.

<div class="pagebreak"></div>

## Free-delivery experiment

The experiment includes 21,098 treatment and 20,902 control assignments. All assigned users remain in ITT metrics. The largest observed absolute pre-treatment SMD is {balance.smd.abs().max():.4f}. Balance checks cover city, signup month, historical frequency, GMV and daytime activity. See [experiment analysis](experiment_analysis.md) for full tests and intervals.

{exp_table}

Per-order and repeat metrics condition on orders or purchasers. The experiment's contribution measures exclude shared fixed costs. Confidence intervals are for absolute differences. Bootstrap p values at zero reflect finite resampling resolution.

<div class="pagebreak"></div>

## Novelty and customer behaviour

{week_table}

The observed lift declines overall with fluctuations. An exploratory user-level week 8 versus week 1 change comparison gives p={trend['welch_p_value']:.3g}. It does not establish a prespecified linear trend.

![Weekly experiment lift](../outputs/experiment/02_weekly_night_lift_pct.png)

### Daytime behaviour

{bonus_table}

Night and non-night customers have similar observed daytime activity. This segmentation is observational and cannot establish that night use causes daytime behaviour. The pre-launch selection check is available in [bonus analysis](../outputs/bonus_analysis/).

<div class="pagebreak"></div>

## Four-week night demand forecast

The notebook compares weekly seasonal naive, additive Holt–Winters and SARIMA candidates on a 14-day holdout. It selects models by holdout WAPE and forecasts 28 days. The following intervals are sums of daily bounds, not calibrated intervals for the total.

{forecast_table}

![City forecast](../outputs/forecast_night_demand/02_city_28d_forecast_totals.png)

Holdout MAE and WAPE by model are in [validation metrics](../outputs/forecast_night_demand/holdout_validation_metrics.csv). Forecasts assume historical patterns persist. Short history, unusual spikes and changes in pricing or coverage can invalidate them.

<div class="pagebreak"></div>

## Management actions and limitations

1. Pilot targeted delivery fees with randomized holdouts, monitoring contribution per assigned user and repeat behaviour.
2. Reduce rider costs and improve capacity utilization in low-volume stores. Compare actual volume with [break-even thresholds](../outputs/breakeven/breakeven_by_city.csv).
3. Review cost contracts before selective closures. Fixed costs may remain, and displaced demand may change other stores' performance.

The model uses a 22% goods margin, ₹7 packaging and ₹2,300 per eligible store-night. Rider availability, fee sensitivity and future demand are uncertain. Experimental effects apply to the tested intervention and population. Purchaser-based metrics may reflect selection. Forecasts are planning inputs and do not identify causal effects.

## AI judgment

The analyst initially failed to locate the store-level contribution table for a Hyderabad question. Catalog-based discovery and source guidance were added, and the store totals were checked against the city output. AI-generated answers should be checked against source evidence. See [AI judgment](AI_Judgment.md).

## Explore and reproduce

The [native Tableau workbook](../tableau/Zippto_Night_Owl.twbx) contains four dashboards. [Tableau Public]({TABLEAU}) provides the published view. [Ask the Data]({APP}) offers conversational analysis and scenario planning, subject to model availability and the assumptions shown in the app.

Run scripts/build_submission_data.py, scripts/verify_unit_economics.py and scripts/verify_experiment.py from the project root. The SQL setup and all 12 queries are in [the SQL appendix](../sql/all_12_business_questions.sql). Rebuild documents with scripts/build_submission_report.py. Open the packaged workbook in Tableau for native interactions.
"""
    write("Final_Analysis_Report.md", report)


def pdfs():
    # Render locally without a browser or network access.
    try:
        from render_submission_pdf import render, matplotlib
    except ModuleNotFoundError:
        from scripts.render_submission_pdf import render, matplotlib
    matplotlib.rcParams["pdf.fonttype"] = 42
    for name in ("CFO_Memo", "Final_Analysis_Report"):
        pages = render(name, SUB / (name + ".pdf"))
        print(f"{name}.pdf: {pages} A4 page(s)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf-only", action="store_true")
    args = parser.parse_args()
    if not args.pdf_only:
        build_text()
    pdfs()
