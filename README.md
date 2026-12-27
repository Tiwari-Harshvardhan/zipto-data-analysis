# Zippto Night Owl

**India AI Open · Round 2 · Data Analyst Build**

Should Zippto continue its 00:00–03:59 IST delivery operations? This project
combines audited order data, unit economics, an experiment and demand forecasts
to support a decision on night coverage and pricing.

## Decision in brief

**Modify night operations through targeted pilots.** Across 29,343 post-launch
night orders, contribution after fixed costs was **−₹715,102.19**, or
**−₹24.37 per order**, compared with **₹94.87** by day. Hyderabad had the
lowest night contribution per order (−₹54.67), while Gurugram had the
largest total night loss (−₹280,243.27). Free delivery increased night orders
per assigned user by 14.85% but reduced night contribution per assigned user
before fixed costs by 30.96%.

Night variable contribution was positive before the ₹2,060,800 fixed-cost
pool. Closing stores saves money only to the extent that those costs are
avoidable. Test targeted fees and rider-cost improvements before broad closures.

## Judge materials

- [Final analysis report (PDF)](submission/Final_Analysis_Report.pdf) ·
  [Editable source](submission/Final_Analysis_Report.md)
- [One-page CFO memo (PDF)](submission/CFO_Memo.pdf) ·
  [Editable source](submission/CFO_Memo.md)
- [Twelve answers and exact SQL](submission/answers.md) ·
  [CSV](submission/answers.csv) · [Executable DuckDB SQL](sql/all_12_business_questions.sql)
- [Data quality](submission/data_quality_audit.md) ·
  [Unit economics](submission/unit_economics_summary.md) ·
  [Experiment analysis](submission/experiment_analysis.md) ·
  [AI judgment](submission/AI_Judgment.md)
- [Submission checklist](submission/submission_checklist.md)

## Explore

- [Tableau Public — Zippto Night Owl](https://public.tableau.com/app/profile/harshvardhan.tiwari1777/viz/Zippto_Night_Owl/ZipptoNightOwlExecutiveOverview)
  contains Executive Overview, Midnight Operations & Profitability, Free
  Delivery Experiment, and Customer Intelligence & Demand Forecast. Use the
  dashboard tabs to switch views and the city, week, hour-band and experiment
  controls where applicable.
- [Native Tableau workbook](tableau/Zippto_Night_Owl.twbx) and
  [workbook guide](tableau/README.md) support local exploration.
- [Ask the Data on Streamlit](https://tiwari-harshvardhan-zipto-data-ana-ask-the-data-agentapp-bwtw4t.streamlit.app/)
  provides a conversational analyst, saved chats and a scenario simulator.
  Model availability and scenario assumptions affect results.

## Method

Raw orders are normalized for city spelling and IST timestamps, deduplicated
by full row and original order ID, and filtered to non-test deliveries.
Refunds are linked to their original orders. Night is [00:00, 04:00) IST;
launch is 28 September 2026 at 00:00 IST. Economics use the cost sheet's
22% goods margin, ₹7 packaging and ₹2,300 per eligible store-night, plus
the hourly rider schedule. Refunds reverse goods margin. Store-night costs
include eligible nights with no orders.

The experiment uses assigned users for intention-to-treat metrics. AOV and
repeat measures condition on orders or purchasers. The 28-day forecast uses
holdout-selected seasonal models and is subject to demand changes.
See the report for uncertainty and limitations.

## Repository map

| Location | Purpose |
|---|---|
| dataset/raw/ | Source transactions, dimensions, cost rules and questions |
| dataset/processed/ | Canonical delivered orders, refunds and cleaning summary |
| dataset/cleaned/ | Earlier cleaning snapshots for lineage |
| outputs/ | Unit economics, profitability, experiment, retention, break-even and forecast outputs |
| SQL and notebooks | Analysis and pandas/SQL cross-checks |
| tableau/ | Native workbook, extracts and validation guide |
| ask_the_data_agent/ | Streamlit analyst and scenario simulator |
| submission/ | Judge-facing reports, answers and audit evidence |
| scripts/ | Reproducible submission checks and document generation |

## Reproduce

From the repository root, install the submission dependencies in a virtual
environment with Python 3.11 or later.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-submission.txt
.\.venv\Scripts\python.exe scripts/build_submission_data.py
.\.venv\Scripts\python.exe scripts/verify_unit_economics.py
.\.venv\Scripts\python.exe scripts/verify_experiment.py
.\.venv\Scripts\python.exe tableau/validate_native_tableau_workbook.py
.\.venv\Scripts\python.exe scripts/build_submission_report.py
~~~

The report builder renders A4 PDFs locally with matplotlib. To render edited
Markdown without regenerating its text, add --pdf-only. The DuckDB
SQL uses paths relative to the repository root. The existing notebooks preserve
the original analytical workflow.

To run the app locally, install ask_the_data_agent/requirements.txt and run
Streamlit with ask_the_data_agent/app.py. See the
[application guide](ask_the_data_agent/README.md) for model configuration and
local chat storage.

## Technologies and limitations

Python, pandas, NumPy, SciPy, DuckDB, matplotlib, Jupyter, Tableau and Streamlit
support the analysis and delivery. Fixed-cost avoidability, customer
redistribution, fee sensitivity and rider availability require validation.
Historical comparisons and simulator assumptions do not establish causal
effects. Forecast intervals reflect model assumptions and short history.
