from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


PROJECT = Path(__file__).resolve().parent.parent
TABLEAU = PROJECT / "tableau"
DATA = TABLEAU / "data"
PREVIEW = TABLEAU / "previews"
PREVIEW.mkdir(parents=True, exist_ok=True)

NAVY = "#102A43"
BLUE = "#0078D4"
TEAL = "#00A6A6"
RED = "#D64545"
GREEN = "#2E8B57"
GOLD = "#D4A72C"
LIGHT = "#F4F7FA"


def style_axis(ax, title):
    ax.set_title(title, loc="left", fontsize=13, fontweight="bold", color=NAVY, pad=10)
    ax.set_facecolor("white")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.grid(axis="y", alpha=0.18)


def kpi(ax, label, value, color=BLUE):
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0.02, 0.05), 0.96, 0.90, transform=ax.transAxes,
                               facecolor="white", edgecolor="#D9E2EC",
                               linewidth=1.2))
    ax.text(0.08, 0.68, label, transform=ax.transAxes, fontsize=11,
            color="#627D98", fontweight="bold")
    ax.text(0.08, 0.32, value, transform=ax.transAxes, fontsize=23,
            color=color, fontweight="bold")


def page_header(fig, title, subtitle):
    fig.patch.set_facecolor(LIGHT)
    fig.text(0.035, 0.955, title, fontsize=22, fontweight="bold", color=NAVY)
    fig.text(0.035, 0.925, subtitle, fontsize=9.5, color="#627D98")


def build_executive():
    reconciliation = pd.read_csv(DATA / "reconciliation_summary.csv").iloc[0]
    cm_city = pd.read_csv(DATA / "cm_by_city.csv").sort_values("night_cm_per_order")
    cm_hour = pd.read_csv(DATA / "cm_by_hour.csv")
    daypart = pd.read_csv(DATA / "daypart_unit_economics.csv")

    fig = plt.figure(figsize=(16, 9))
    page_header(fig, "Zippto Night Owl | Executive Overview",
                "Post-launch and 16-week view | IST (Asia/Kolkata)")
    gs = fig.add_gridspec(3, 4, left=0.035, right=0.965, top=0.865, bottom=0.06,
                          hspace=0.48, wspace=0.30)

    kpis = [
        ("Delivered orders", f"{int(reconciliation.source_delivered_rows):,}", BLUE),
        ("Net GMV", f"₹{reconciliation.net_gmv_all_periods / 1e6:.1f}M", TEAL),
        ("AOV", f"₹{reconciliation.aov_post_launch:,.0f}", GOLD),
        ("Night CM / order", f"₹{reconciliation.existing_night_cm_per_order:,.1f}", RED),
    ]
    for i, (label, value, color) in enumerate(kpis):
        kpi(fig.add_subplot(gs[0, i]), label, value, color)

    ax = fig.add_subplot(gs[1:, :2])
    cities = cm_city["city"]
    values = cm_city["night_cm_per_order"]
    colors = [RED if value < 0 else GREEN for value in values]
    ax.barh(cities, values, color=colors)
    ax.axvline(0, color="#243B53", linewidth=1)
    style_axis(ax, "Night contribution margin per order by city")
    ax.set_xlabel("₹ per night order")

    ax = fig.add_subplot(gs[1, 2:])
    night = cm_hour[cm_hour["hour"].between(0, 3)]
    day = cm_hour[~cm_hour["hour"].between(0, 3)]
    ax.plot(night["hour"], night["cm_per_order"], marker="o", color=RED,
            label="Night 00–03")
    ax.plot(day["hour"], day["cm_per_order"], marker="o", linewidth=1,
            color=BLUE, alpha=0.65, label="Day")
    ax.axvspan(-0.5, 3.5, color=RED, alpha=0.07)
    ax.axhline(0, color="#243B53", linewidth=1)
    style_axis(ax, "Profitability by hour")
    ax.set_xticks(range(0, 24, 3))
    ax.legend(frameon=False, ncol=2, loc="lower left")

    ax = fig.add_subplot(gs[2, 2:])
    labels = ["Night", "Day"]
    cm = [
        daypart.loc[daypart["daypart"] == "night", "cm_per_order"].iloc[0],
        daypart.loc[daypart["daypart"] == "day", "cm_per_order"].iloc[0],
    ]
    ax.bar(labels, cm, color=[RED, GREEN])
    ax.axhline(0, color="#243B53", linewidth=1)
    style_axis(ax, "Contribution margin per order")
    ax.set_ylabel("₹")

    fig.savefig(PREVIEW / "01_executive_overview.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def build_operations():
    cm_hour = pd.read_csv(DATA / "cm_by_hour.csv")
    cm_city = pd.read_csv(DATA / "cm_by_city.csv").sort_values("night_cm_per_order")
    store = pd.read_csv(DATA / "cm_by_store_night.csv").sort_values("cm_per_order")

    fig = plt.figure(figsize=(16, 9))
    page_header(fig, "Zippto Night Owl | Night Operations",
                "Fixed cost includes ₹2,300 for every night-enabled store-night")
    gs = fig.add_gridspec(2, 2, left=0.055, right=0.965, top=0.865, bottom=0.08,
                          hspace=0.38, wspace=0.24)

    ax = fig.add_subplot(gs[0, 0])
    ax.bar(cm_hour["hour"], cm_hour["orders"], color=[RED if h <= 3 else BLUE
                                                       for h in cm_hour["hour"]])
    ax.axvspan(-0.5, 3.5, color=RED, alpha=0.10)
    style_axis(ax, "Hourly order distribution")
    ax.set_xticks(range(0, 24, 2))

    ax = fig.add_subplot(gs[0, 1])
    ax.plot(cm_hour["hour"], cm_hour["rider_cost"] / cm_hour["orders"],
            marker="o", color=GOLD)
    ax.axvspan(-0.5, 3.5, color=RED, alpha=0.10)
    style_axis(ax, "Hourly rider cost per order")
    ax.set_xticks(range(0, 24, 3))
    ax.set_ylabel("₹")

    ax = fig.add_subplot(gs[1, 0])
    ax.barh(cm_city["city"], cm_city["night_cm_per_order"],
            color=[RED if v < 0 else GREEN for v in cm_city["night_cm_per_order"]])
    ax.axvline(0, color="#243B53", linewidth=1)
    style_axis(ax, "City night performance")
    ax.set_xlabel("CM / night order")

    ax = fig.add_subplot(gs[1, 1])
    ax.barh(store["store_id"], store["cm_per_order"],
            color=[RED if v < 0 else GREEN for v in store["cm_per_order"]])
    ax.axvline(0, color="#243B53", linewidth=1)
    style_axis(ax, "Store-level night profitability")
    ax.set_xlabel("₹ / night order")

    fig.savefig(PREVIEW / "02_night_operations.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def build_experiment():
    experiment = pd.read_csv(DATA / "experiment_summary.csv")
    weekly = pd.read_csv(DATA / "weekly_novelty_effect.csv")
    night = experiment.loc[experiment["metric"] == "night_orders_per_user_itt_q12"].iloc[0]
    conversion = experiment.loc[experiment["metric"] == "conversion_rate_night"].iloc[0]
    aov = experiment.loc[experiment["metric"] == "aov_night_orders"].iloc[0]
    margin = experiment.loc[experiment["metric"] == "cm_before_store_per_order_night"].iloc[0]

    fig = plt.figure(figsize=(16, 9))
    page_header(fig, "Zippto Night Owl | Experiment Analysis",
                "Intent-to-treat | includes assigned users with zero night orders")
    gs = fig.add_gridspec(2, 2, left=0.07, right=0.955, top=0.865, bottom=0.08,
                          hspace=0.38, wspace=0.28)

    ax = fig.add_subplot(gs[0, 0])
    ax.bar(["Control", "Free delivery"], [night["ctrl_value"], night["treat_value"]],
           color=[BLUE, TEAL])
    style_axis(ax, "Night orders per assigned user")
    ax.set_ylabel("Orders / assigned user")
    ax.text(0.5, 0.80, f"+{night['lift_pct']:.1f}% lift",
            transform=ax.transAxes, ha="center", fontsize=14,
            color=GREEN, fontweight="bold")

    ax = fig.add_subplot(gs[0, 1])
    ax.bar(["Control", "Free delivery"],
           [conversion["ctrl_value"] * 100, conversion["treat_value"] * 100],
           color=[BLUE, TEAL])
    style_axis(ax, "Night conversion rate")
    ax.set_ylabel("%")

    ax = fig.add_subplot(gs[1, 0])
    ax.plot(weekly["week_num"], weekly["night_orders_lift_pct"], marker="o",
            color=TEAL, linewidth=2.5)
    ax.axhline(0, color="#627D98", linewidth=1)
    style_axis(ax, "Weekly night-order lift (%)")
    ax.set_xlabel("Post-launch week")
    ax.set_xticks(weekly["week_num"])

    ax = fig.add_subplot(gs[1, 1])
    ax.bar(["AOV", "CM / order"],
           [aov["lift_pct"], margin["lift_pct"]],
           color=[GOLD, RED])
    ax.axhline(0, color="#243B53", linewidth=1)
    style_axis(ax, "Business impact vs control (lift %)")
    ax.set_ylabel("Lift %")

    fig.savefig(PREVIEW / "03_experiment_analysis.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def build_customer_forecast():
    cohort = pd.read_csv(DATA / "cohort_retention_long.csv")
    forecast = pd.read_csv(DATA / "forecast_28d_overall_daily.csv")
    by_city = pd.read_csv(DATA / "forecast_28d_by_city_daily.csv")
    breakeven = pd.read_csv(DATA / "breakeven_by_city.csv")
    behavior = pd.read_csv(DATA / "night_vs_non_night_day_behavior.csv")

    fig = plt.figure(figsize=(16, 9))
    page_header(fig, "Zippto Night Owl | Customer Behaviour & Forecast",
                "Cohorts note: late cohorts are censored | forecast is not causal")
    gs = fig.add_gridspec(2, 2, left=0.06, right=0.965, top=0.865, bottom=0.08,
                          hspace=0.38, wspace=0.25)

    ax = fig.add_subplot(gs[0, 0])
    pivot = cohort.pivot(index="cohort_week", columns="week_lag",
                         values="retention_pct")
    im = ax.imshow(pivot.values, cmap="RdYlGn", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(len(pivot.columns)), pivot.columns)
    ax.set_yticks(range(len(pivot.index)), [str(v)[:10] for v in pivot.index])
    ax.set_title("Night cohort retention (%)", loc="left", fontsize=13,
                 fontweight="bold", color=NAVY, pad=10)
    ax.set_xlabel("Weeks after first night order")
    plt.colorbar(im, ax=ax, fraction=0.046)

    ax = fig.add_subplot(gs[0, 1])
    ds = pd.to_datetime(forecast["ds"])
    ax.plot(ds, forecast["forecast_night_orders"], color=TEAL, label="Forecast")
    ax.fill_between(ds, forecast["ci_95_low"], forecast["ci_95_high"],
                    color=TEAL, alpha=0.18, label="95% CI")
    style_axis(ax, "Four-week overall night-order forecast")
    ax.set_xlabel("Date")
    ax.legend(frameon=False)

    ax = fig.add_subplot(gs[1, 0])
    row = behavior.set_index("Metric")
    metrics = ["Day orders per customer", "Day AOV", "Day repeat rate (%)"]
    x = range(len(metrics))
    ax.bar([v - 0.18 for v in x],
           [row.loc[m, "Night users"] for m in metrics],
           width=0.36, color=TEAL, label="Night users")
    ax.bar([v + 0.18 for v in x],
           [row.loc[m, "Non-night users"] for m in metrics],
           width=0.36, color=BLUE, label="Non-night users")
    ax.set_xticks(list(x), ["Day orders", "Day AOV", "Repeat rate"])
    style_axis(ax, "Night vs non-night daytime behavior")
    ax.legend(frameon=False)

    ax = fig.add_subplot(gs[1, 1])
    breakeven = breakeven.sort_values("breakeven_orders_ceil")
    ax.barh(breakeven["city"], breakeven["breakeven_orders_ceil"], color=GOLD,
            label="Required")
    ax.scatter(breakeven["actual_orders_per_store_night"],
               range(len(breakeven)), color=BLUE, s=70, zorder=3, label="Actual")
    ax.set_yticks(range(len(breakeven)), breakeven["city"])
    style_axis(ax, "Break-even orders per store-night")
    ax.set_xlabel("Orders")
    ax.legend(frameon=False)

    fig.savefig(PREVIEW / "04_customer_forecast.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def write_html():
    pages = [
        ("Executive Overview", "01_executive_overview.png"),
        ("Night Operations", "02_night_operations.png"),
        ("Experiment Analysis", "03_experiment_analysis.png"),
        ("Customer Behaviour & Forecast", "04_customer_forecast.png"),
    ]
    cards = "\n".join(
        f'<section id="{index+1}"><h2>{index+1}. {title}</h2>'
        f'<img src="previews/{filename}" alt="{title} dashboard"></section>'
        for index, (title, filename) in enumerate(pages)
    )
    nav = "\n".join(
        f'<a href="#{index+1}">{index+1}. {title}</a>'
        for index, (title, _) in enumerate(pages)
    )
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Zippto Night Owl - Dashboard Preview</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 0; background: #f4f7fa; color: #102a43; }}
    nav {{ position: sticky; top: 0; z-index: 10; background: white; padding: 14px 24px;
           border-bottom: 1px solid #d9e2ec; display: flex; gap: 18px; flex-wrap: wrap; }}
    nav a {{ color: #0078d4; text-decoration: none; font-weight: bold; }}
    main {{ max-width: 1720px; margin: 24px auto; padding: 0 20px 60px; }}
    section {{ margin: 18px 0 35px; }}
    h1 {{ margin-bottom: 4px; }}
    h2 {{ margin: 12px 0; }}
    img {{ width: 100%; height: auto; background: white; border: 1px solid #d9e2ec;
           border-radius: 8px; box-shadow: 0 5px 18px rgba(16,42,67,.08); }}
  </style>
</head>
<body>
  <nav>{nav}</nav>
  <main>
    <h1>Zippto Night Owl - Static Preview</h1>
    <p>Static images only. Open Zippto_Night_Owl.twbx in Tableau for interactive dashboards.</p>
    {cards}
  </main>
</body>
</html>
"""
    (TABLEAU / "index.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    build_executive()
    build_operations()
    build_experiment()
    build_customer_forecast()
    write_html()
    print(PREVIEW)
