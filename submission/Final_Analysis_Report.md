# Zippto Night Owl

## India AI Open · Round 2 · Data Analyst Build

**Final analysis report**  
Prepared for the Zippto leadership team  
Decision focus · Night operations, unit economics and free delivery

<div class="pagebreak"></div>

## Executive summary

Modify night operations rather than closing the entire network. After fixed costs, 29,343 night orders generated ₹-715,102.19, or ₹-24.37 per order. Day contribution was ₹94.87 per order. Hyderabad is weakest per order, while Gurugram has the largest total night loss.

Free delivery increased night orders per assigned user by 14.85% but reduced night contribution per assigned user before fixed costs by 30.96%. Test targeted fees and rider-cost improvements before changing store coverage.

## Business context and data

Night is 00:00–03:59 IST. Launch begins 28 September 2026 at 00:00 IST. The project combines raw transaction and dimension files, canonical delivered orders and linked refunds, cost schedules, and customer-level experiment assignment. Post-launch analysis contains 173,726 deliveries, including 29,343 night orders.

## Data quality and reconciliation

The raw file contains 340,249 transaction rows. City normalization and exact deduplication removed 2,155 rows. Resolving conflicting original IDs removed another 1,497. The final analytical table has 316,981 delivered orders. Tests, cancellations and refunds are excluded from delivered-order counts. The 10,055 deduplicated non-test refunds all match originals, with ₹3,390,392.50 linked refunded GMV.

UTC Z rows total 102,224; naive rows total 238,025. Legacy POS uses UTC, while app timestamps are naive IST. Convert UTC before deriving local hour. The audit verifies all cleaned hours and night flags. The full stage reconciliation and city variants appear in [data quality audit](data_quality_audit.md).

<div class="pagebreak"></div>

## Unit economics

Goods margin is 22% of GMV less discounts, plus delivery fees. Linked refunds reverse goods margin on signed GMV less signed discount. Subtract the IST-hour rider cost and ₹7 packaging once per delivered order. Subtract ₹2,300 per eligible night-enabled store per calendar night, including zero-order nights. Day orders carry no night fixed cost. Hourly fixed costs are allocated in proportion to night orders for reporting.

| Daypart | Orders | Net revenue | Rider | Packaging | Fixed | CM | CM/order |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Day | 144,383 | ₹19,734,757.23 | ₹5,026,270.00 | ₹1,010,681.00 | ₹0.00 | ₹13,697,806.23 | ₹94.87 |
| Night | 29,343 | ₹3,252,992.81 | ₹1,701,894.00 | ₹205,401.00 | ₹2,060,800.00 | ₹-715,102.19 | ₹-24.37 |

The cost calendar covers 896 store-nights, including 0 with no orders. Night variable contribution is ₹1,345,697.81. Fixed costs are charged once per store-night, never once per order.

### City profitability

| City | Night orders | Fixed cost | Night CM | CM/order |
| --- | --- | --- | --- | --- |
| Hyderabad | 5,061 | ₹515,200.00 | ₹-276,700.42 | ₹-54.67 |
| Gurugram | 5,239 | ₹515,200.00 | ₹-280,243.27 | ₹-53.49 |
| Mumbai | 8,973 | ₹515,200.00 | ₹-110,832.15 | ₹-12.35 |
| Bengaluru | 10,070 | ₹515,200.00 | ₹-47,326.36 | ₹-4.70 |

![Night contribution by city](../outputs/profitability/02_city_wise_night_cm.png)

<div class="pagebreak"></div>

## Hour and store economics

The hourly view allocates fixed cost across night orders for comparability. It does not measure the incremental cost of opening a particular hour. Store-level calculations use the store-night ledger. See [the full unit economics summary](unit_economics_summary.md) for hourly and store tables.

![Hourly profitability](../outputs/profitability/03_hour_wise_profitability.png)

Store closure savings depend on cost avoidability. A store with negative after-fixed contribution can still contribute positively before fixed costs. Assess demand migration and service coverage before closing it.

## Twelve business questions

| Question | Answer |
| --- | --- |
| Q1 | 316,981 |
| Q2 | Bengaluru ₹32,121,169.32; Mumbai ₹29,161,178.50; Gurugram ₹17,015,338.94; Hyderabad ₹16,814,771.92 |
| Q3 | 16.8904% |
| Q4 | Day ₹575.30; Night ₹475.08 |
| Q5 | Day 66.5840%; Night 80.3122% |
| Q6 | Day ₹94.87; Night ₹-24.37 |
| Q7 | Hyderabad, ₹-54.67 per order |
| Q8 | 85.7159% |
| Q9 | Day 1.8196%; Night 2.7256% |
| Q10 | 3,652 |
| Q11 | 102,224 |
| Q12 | Free delivery 0.746706; control 0.650129; lift 14.8550% |

The exact executable DuckDB queries and interpretations are in [answers](answers.md) and [SQL](../sql/all_12_business_questions.sql). Q10 includes both exact duplicates and conflicting original IDs. The older verification notebook counts only exact duplicates.

<div class="pagebreak"></div>

## Free-delivery experiment

The experiment includes 21,098 treatment and 20,902 control assignments. All assigned users remain in ITT metrics. The largest observed absolute pre-treatment SMD is 0.0207. Balance checks cover city, signup month, historical frequency, GMV and daytime activity. See [experiment analysis](experiment_analysis.md) for full tests and intervals.

| Metric | Treatment | Control | Difference | Lift % | 95% CI for difference | p | Significant |
| --- | --- | --- | --- | --- | --- | --- | --- |
| conversion_rate_all | 0.8950 | 0.8946 | 0.0004 | 0.05 | [-0.0055, 0.0063] | 0.891 | No |
| conversion_rate_night | 0.2153 | 0.2118 | 0.0035 | 1.67 | [-0.0043, 0.0114] | 0.377 | No |
| order_frequency_all_itt | 4.2006 | 4.0714 | 0.1292 | 3.17 | [0.0635, 0.1949] | 0.000115 | Yes |
| night_orders_per_user_itt_q12 | 0.7467 | 0.6501 | 0.0966 | 14.85 | [0.0670, 0.1262] | 1.66e-10 | Yes |
| aov_all_orders | 558.5882 | 558.1477 | 0.4405 | 0.08 | [-1.9651, 2.8387] | 0.729 | No |
| aov_night_orders | 475.5359 | 474.5427 | 0.9932 | 0.21 | [-4.2255, 6.0341] | 0.713 | No |
| cm_before_store_per_order_all | 86.7418 | 91.3281 | -4.5863 | -5.02 | [-5.1435, -4.0329] | 0 (boot.) | Yes |
| cm_before_store_per_order_night | 37.2584 | 61.9853 | -24.7269 | -39.89 | [-25.8832, -23.6146] | 0 (boot.) | Yes |
| cm_before_store_per_assigned_user_night | 27.8211 | 40.2984 | -12.4774 | -30.96 | [-14.1702, -10.8277] | 0 (boot.) | Yes |
| repeat_rate_all_purchasers | 0.8444 | 0.8436 | 0.0008 | 0.10 | [-0.0065, 0.0082] | 0.823 | No |
| repeat_rate_night_purchasers | 0.8811 | 0.8326 | 0.0485 | 5.83 | [0.0341, 0.0630] | 5.15e-11 | Yes |

Per-order and repeat metrics condition on orders or purchasers. The experiment's contribution measures exclude shared fixed costs. Confidence intervals are for absolute differences. Bootstrap p values at zero reflect finite resampling resolution.

<div class="pagebreak"></div>

## Novelty and customer behaviour

| Week | Treatment orders/user | Control orders/user | Lift % |
| --- | --- | --- | --- |
| 1 | 0.1084 | 0.0794 | 36.57 |
| 2 | 0.1003 | 0.0789 | 27.19 |
| 3 | 0.0954 | 0.0851 | 12.05 |
| 4 | 0.0904 | 0.0790 | 14.42 |
| 5 | 0.0883 | 0.0801 | 10.19 |
| 6 | 0.0917 | 0.0815 | 12.51 |
| 7 | 0.0880 | 0.0819 | 7.47 |
| 8 | 0.0842 | 0.0843 | -0.03 |

The observed lift declines overall with fluctuations. An exploratory user-level week 8 versus week 1 change comparison gives p=1.69e-12. It does not establish a prespecified linear trend.

![Weekly experiment lift](../outputs/experiment/02_weekly_night_lift_pct.png)

### Daytime behaviour

| Metric | Night users | Non-night users |
| --- | --- | --- |
| Day orders per customer | 3.44 | 3.44 |
| Day AOV | 574.72 | 575.46 |
| Day repeat rate (%) | 80.41 | 80.14 |
| Day GMV per customer | 1,976.54 | 1,978.02 |

Night and non-night customers have similar observed daytime activity. This segmentation is observational and cannot establish that night use causes daytime behaviour. The pre-launch selection check is available in [bonus analysis](../outputs/bonus_analysis/).

<div class="pagebreak"></div>

## Four-week night demand forecast

The notebook compares weekly seasonal naive, additive Holt–Winters and SARIMA candidates on a 14-day holdout. It selects models by holdout WAPE and forecasts 28 days. The following intervals are sums of daily bounds, not calibrated intervals for the total.

| City | Selected model | Holdout WAPE | 28-day orders | Summed daily 95% bounds |
| --- | --- | --- | --- | --- |
| Bengaluru | sarima_101_110_7 | 5.40% | 4,816 | 3,637–5,995 |
| Mumbai | seasonal_naive | 8.52% | 4,444 | 1,070–7,971 |
| Gurugram | sarima_101_110_7 | 6.00% | 2,527 | 1,892–3,161 |
| Hyderabad | holt_winters_add | 7.13% | 2,390 | 616–4,205 |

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

The [native Tableau workbook](../tableau/Zippto_Night_Owl.twbx) contains four dashboards. [Tableau Public](https://public.tableau.com/app/profile/harshvardhan.tiwari1777/viz/Zippto_Night_Owl/ZipptoNightOwlExecutiveOverview) provides the published view. [Ask the Data](https://tiwari-harshvardhan-zipto-data-ana-ask-the-data-agentapp-bwtw4t.streamlit.app/) offers conversational analysis and scenario planning, subject to model availability and the assumptions shown in the app.

Run scripts/build_submission_data.py, scripts/verify_unit_economics.py and scripts/verify_experiment.py from the project root. The SQL setup and all 12 queries are in [the SQL appendix](../sql/all_12_business_questions.sql). Rebuild documents with scripts/build_submission_report.py. Open the packaged workbook in Tableau for native interactions.
