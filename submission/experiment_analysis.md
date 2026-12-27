# Free-delivery experiment

## Assignment and balance

There are 21,098 free-delivery and 20,902 control users. All assigned users remain in ITT denominators, including non-purchasers. Balance uses city, signup month, pre-launch delivered orders, pre-launch GMV and pre-launch daytime order count. Numeric SMD is the mean difference divided by the pooled standard deviation. Categorical rows use level-proportion SMDs and an omnibus Pearson chi-square test. See [the full balance table](../outputs/experiment/randomization_balance.csv).

| Characteristic | Max abs. SMD | Minimum p | Method |
| --- | --- | --- | --- |
| city | 0.0129 | 0.4925 | Pearson chi-square, omnibus |
| pre_day_orders | 0.0021 | 0.8257 | Welch t |
| pre_gmv | 0.0061 | 0.5337 | Welch t |
| pre_orders | 0.0021 | 0.8257 | Welch t |
| signup_month | 0.0207 | 0.08917 | Pearson chi-square, omnibus |

The largest absolute SMD is 0.0207, indicating close observed balance. This does not prove balance on unobserved characteristics. Multiple comparisons are descriptive.

## Outcomes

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

Conversion and frequency use assigned users. AOV uses orders, and repeat rate conditions on purchasers. These conditional comparisons can change with treatment-induced selection. Contribution in this experiment is before shared fixed store costs and uses the notebook's original-order revenue definition. Do not allocate network fixed costs to individual arms. The confidence intervals are for absolute differences, in the metric's native units. Proportions are displayed as fractions. Percentage lift is relative to control.

The notebook uses pooled two-proportion z tests with unpooled Wald intervals, Welch tests for user frequency, and 2,000 seeded percentile bootstrap draws for financial metrics. Bootstrap resampling follows the notebook's order-level method for per-order metrics, which can understate uncertainty when orders from the same user are correlated. A bootstrap p of zero means no sampled differences crossed zero in the relevant tail, not a true zero probability.

## Novelty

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

Lift falls from 36.57% in week 1 to -0.03% in week 8, with intervening fluctuations. The final week shows little observed lift. An exploratory user-level Welch comparison of week 8 minus week 1 changes gives a difference in changes of -0.0291 orders per assigned user, p=1.69e-12. This endpoint test is not a prespecified linear trend test.

The saved notebook was rerun with its original seed and its 11 outcome rows and eight weekly rows matched the saved outputs. Reproduce with scripts/verify_experiment.py. Existing charts are in [experiment outputs](../outputs/experiment/).
