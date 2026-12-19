"""Evaluate validation-selected Adult/GB/APS front points on the held-out test split."""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.conformal import aps_cp, coverage, fairness_gap, set_size
from src.data import load, split_indices
from src.models import decode, fit_model, make_model, tree_caps
from src.moo import load_result


def evaluate(results_dir: Path, seeds=range(1, 4), alpha: float = 0.10) -> pd.DataFrame:
    ds = load("adult")
    X, y, a = ds.X.to_numpy(), ds.y, ds.a
    rows = []
    for seed in seeds:
        path = results_dir / f"adult_gb_aps_seed{seed}_pop20_gen15.pkl"
        if not path.exists():
            raise FileNotFoundError(path)
        rr = load_result(path)
        index = int(rr.F[:, 1].argmin())  # selection uses validation objectives only
        split = split_indices(y, a, seed=seed)
        caps = tree_caps(X[split["prop"]], y[split["prop"]], seed=seed)
        hp = decode("gb", rr.X[index], len(split["prop"]), caps)
        model = fit_model(make_model("gb", hp), X[split["prop"]], y[split["prop"]])
        p_cal = model.predict_proba(X[split["cal"]])
        p_test = model.predict_proba(X[split["test"]])
        sets = aps_cp(p_cal, y[split["cal"]], p_test, alpha=alpha, seed=7)
        rows.append({
            "seed": seed,
            "f1_val": float(rr.F[index, 0]),
            "f2_val_pct": float(rr.F[index, 1]),
            "f1_test": set_size(sets),
            "f2_test_pct": fairness_gap(sets, y[split["test"]], a[split["test"]], ds.priv),
            "coverage_test": coverage(sets, y[split["test"]]),
        })
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-dir", type=Path, default=Path("results_splitfix"))
    args = parser.parse_args()
    df = evaluate(args.results_dir)
    means = df.drop(columns="seed").agg(["mean", "std"])
    out = args.results_dir / "adult_gb_aps_front_test.txt"
    lines = [
        "Adult / Gradient Boosting / randomized APS",
        "Selection: minimum validation f2 per seed; test is held out from selection.",
        "Settings: corrected split, alpha=0.10, pop=20, gen=15; seeds 1-3.",
        "",
        "Per-seed test results:",
        df.to_string(index=False, float_format=lambda value: f"{value:.6f}"),
        "",
        "Mean and sample standard deviation:",
        means.to_string(float_format=lambda value: f"{value:.6f}"),
    ]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Saved", out)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
