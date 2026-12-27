# Submission readiness checklist

| Requirement | Status | Evidence |
|---|---|---|
| M1 · Data quality | Complete | [Audit](data_quality_audit.md), [CSV](data_quality_audit.csv), [JSON](data_quality_audit.json), [builder](../scripts/build_submission_data.py) |
| M2 · Unit economics | Complete | [Summary](unit_economics_summary.md), [verification](unit_economics_verification.json), [reproduction](../scripts/verify_unit_economics.py) |
| M3 · Twelve answers | Complete | [Answers and queries](answers.md), [CSV](answers.csv), [DuckDB SQL](../sql/all_12_business_questions.sql), [notebook comparison](notebook_verification.json) |
| M4 · Experiment | Complete | [Analysis](experiment_analysis.md), [balance](../outputs/experiment/randomization_balance.csv), [verification](experiment_verification.json), [rerun](../scripts/verify_experiment.py) |
| M5 · Native Tableau | Complete with interaction limits | [Workbook](../tableau/Zippto_Night_Owl.twbx), [structural validation](../tableau/native_workbook_validation.json), [status](../tableau/NATIVE_WORKBOOK_STATUS.md). All four public tabs rendered and the Hyderabad city filter responded. Other hosted interactions were not exhaustively tested. |
| M6 · CFO memo | Complete | [One-page A4 PDF](CFO_Memo.pdf), [editable source](CFO_Memo.md) |
| M7 · AI judgment | Complete | [Specific failure and verification](AI_Judgment.md) |

## Other deliverables

- [Final report PDF](Final_Analysis_Report.pdf) and [editable source](Final_Analysis_Report.md)
- [Project landing page](../README.md) and [Tableau guide](../tableau/README.md)
- [Report builder](../scripts/build_submission_report.py) and [dependencies](../requirements-submission.txt)

## Reconciliation

- 340,249 raw rows. Exact duplicates after city normalization total 2,155.
  Removing 1,497 conflicting original-ID rows brings total duplicate removals
  to 3,652. The older verification notebook's Q10 counts exact duplicates only.
- After original-ID deduplication, 336,597 rows remain. Excluding 900 test
  rows, 8,661 non-test cancelled originals and 10,055 non-test refunds leaves
  316,981 delivered orders. All 10,055 refund rows matched originals.
- 102,224 raw timestamps end in Z. The other 238,025 are naive.
- Post-launch deliveries total 173,726, including 29,343 night orders.
  The 896 eligible store-nights cost ₹2,060,800, with zero zero-order nights.
- Night contribution is ₹1,345,697.81 before fixed cost and −₹715,102.19
  after it. The corresponding per-order result is −₹24.37. The older
  verification notebook omits refund reversals from contribution. The
  published unit-economics outputs and the new SQL include them.
- Experiment assignment counts are 21,098 and 20,902. Night orders per
  assigned user are 0.746706 and 0.650129, a 14.8550% lift. Maximum absolute
  pre-treatment SMD is 0.0207.

## Validation performed

- All 12 DuckDB queries executed and were checked against pandas calculations
  and the saved verification notebook, with the Q6 and Q10 differences documented.
- City, hour, store, daypart and store-night ledger economics reconciled.
- The experiment notebook reproduced 11 outcome rows and eight weekly rows.
- The native workbook validator passed with 12 extracts, 41 worksheets,
  four dashboards and three actions. The published Tableau view and Streamlit
  landing page loaded. The public GitHub repository was visible as Public.
- Application tests passed in two runs, with 26 and 16 passing respectively.
  Three analyst tests were deselected in the second run. Live-provider and
  security-focused tests were not run.
- PDF structure checks found one A4 page in the memo and eight A4 pages in the
  report. The renderer checked text bounds and embedded four charts in the
  report. Local visual PDF inspection was unavailable in this environment.

## Remaining account actions

The changes are local. Review and commit the intended files, then push them to
the public repository when ready. No Tableau republishing or Streamlit
deployment was performed. The public links were checked for accessibility,
but the hosted apps have not been updated with these local submission files.
