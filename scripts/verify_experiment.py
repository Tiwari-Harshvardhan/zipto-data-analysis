"""Re-run the existing experiment notebook's analysis in a temporary directory."""
from pathlib import Path
import contextlib
import io
import json
import os
import tempfile

import matplotlib
matplotlib.use("Agg")
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]


def main():
    os.chdir(ROOT)
    notebook = json.loads((ROOT / "experiment_analysis.ipynb").read_text(encoding="utf-8"))
    cell = next("".join(c["source"]) for c in notebook["cells"]
                if "def run_experiment_analysis(" in "".join(c.get("source", [])))
    namespace = {"__name__": "submission_verification"}
    exec(compile(cell, "experiment_analysis.ipynb", "exec"), namespace)
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        computed = namespace["run_experiment_analysis"](output_dir=tmp)
    saved = pd.read_csv(ROOT / "outputs/experiment/experiment_summary.csv")
    actual = computed["summary"]
    assert saved.metric.tolist() == actual.metric.tolist()
    for col in ["treat_value", "ctrl_value", "diff", "lift_pct", "ci_low", "ci_high", "p_value"]:
        np.testing.assert_allclose(saved[col], actual[col], rtol=1e-8, atol=1e-8)
    weekly = pd.read_csv(ROOT / "outputs/experiment/weekly_novelty_effect.csv")
    pd.testing.assert_frame_equal(weekly, computed["weekly"], check_exact=False, rtol=1e-8, atol=1e-8)
    assert saved.significant_95.tolist() == actual.significant_95.tolist()
    # Exploratory comparison of change from week 1 to week 8 at the randomized user level.
    orders = pd.read_csv(ROOT / "dataset/processed/orders_delivered_clean.csv",
                         usecols=["customer_id", "created_at_ist_naive", "is_night"])
    orders["week"] = ((pd.to_datetime(orders.created_at_ist_naive) - pd.Timestamp("2026-09-28")).dt.days // 7) + 1
    counts = (orders[orders.is_night & orders.week.isin([1, 8])]
              .groupby(["customer_id", "week"]).size().unstack(fill_value=0).reindex(columns=[1, 8], fill_value=0))
    users = pd.read_csv(ROOT / "dataset/raw/experiment_assignment.csv").merge(
        counts, on="customer_id", how="left").fillna({1: 0, 8: 0})
    change = users[8] - users[1]
    t = change[users.experiment_group == "free_delivery"]
    c = change[users.experiment_group == "control"]
    test = stats.ttest_ind(t, c, equal_var=False)
    result = {"summary_rows_verified": len(saved), "weekly_rows_verified": len(weekly),
              "method": "Existing notebook rerun, 2,000 seeded bootstrap draws",
              "exploratory_week8_minus_week1": {"treatment_change": t.mean(), "control_change": c.mean(),
                  "difference_in_changes": t.mean()-c.mean(), "welch_p_value": test.pvalue},
              "note": "Exploratory endpoint comparison, not a prespecified linear trend test."}
    (ROOT / "submission/experiment_verification.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
