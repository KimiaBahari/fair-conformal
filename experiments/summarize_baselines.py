"""Aggregate corrected-split per-seed baseline CSVs into a shareable summary.

Usage: python -m experiments.summarize_baselines --results-dir results_splitfix
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

METRICS = ["f1", "f2", "coverage"]


def summarize(results_dir: Path) -> pd.DataFrame:
    files = sorted((results_dir / "baselines").glob("*_seed*.csv"))
    if not files:
        raise FileNotFoundError(f"No per-seed baseline CSV files in {results_dir / 'baselines'}")
    data = pd.concat((pd.read_csv(path) for path in files), ignore_index=True)
    required = {"dataset", "classifier", "seed", "method", "split", *METRICS}
    missing = required - set(data.columns)
    if missing:
        raise ValueError(f"Baseline CSVs are missing columns: {sorted(missing)}")

    rows = []
    keys = ["dataset", "classifier", "method", "split"]
    for key, group in data.groupby(keys, sort=True):
        row = dict(zip(keys, key))
        row["n_seeds"] = group["seed"].nunique()
        for metric in METRICS:
            row[f"{metric}_mean"] = group[metric].mean()
            row[f"{metric}_sd"] = group[metric].std(ddof=1) if group[metric].count() > 1 else 0.0
        rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-dir", type=Path, default=Path("results_splitfix"))
    args = parser.parse_args()
    summary = summarize(args.results_dir)
    path = args.results_dir / "baseline_summary.csv"
    summary.to_csv(path, index=False, float_format="%.6f")
    print(f"Saved {path} ({len(summary)} groups)")
    print(summary.to_string(index=False, float_format=lambda x: f"{x:.4f}"))


if __name__ == "__main__":
    main()
