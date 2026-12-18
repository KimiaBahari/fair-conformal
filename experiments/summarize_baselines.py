from pathlib import Path

import pandas as pd


baseline_dir = Path("results_splitfix/baselines")
files = sorted(baseline_dir.glob("*.csv"))

if not files:
    raise FileNotFoundError(f"No baseline CSV files found in {baseline_dir}")

df = pd.concat((pd.read_csv(path) for path in files), ignore_index=True)

summary = (
    df.groupby(["dataset", "classifier", "method", "split"])[
        ["f1", "f2", "coverage"]
    ]
    .agg(["mean", "std", "count"])
    .round(4)
)

out = Path("results_splitfix/baseline_summary.csv")
summary.to_csv(out)
print(summary.to_string())
print(f"\nSaved: {out}")
