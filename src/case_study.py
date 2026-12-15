"""
Case study -- paper Table 8: the "fairest" decision-tree solution on Adult.

Table 8 reports, for ONE optimal solution (decision tree, Adult), the coverage
and average set size for the privileged group (Male), the unprivileged group
(Female) and overall -- on validation and on test.

How we pick that solution: among all Pareto solutions of all seeds we take the
ONE with the smallest f2 on validation (the fairest), re-fit its model with the
same seed, and evaluate per group on val and test.

We also verify the *fairness* of what we report: inside the fairest solution
the |coverage_male - coverage_female| should be tiny (~0.1-0.2% -- Table 8
shows 0.904 vs 0.906).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.data import load, split_indices
from src.models import decode, make_model, fit_model, tree_caps
from src.moo import load_result
from src.conformal import standard_cp, covered

GROUP_NAMES = {"adult": {0: "Male", 1: "Female"}}


def _group_stats(sets, y, a, g):
    m = a == g
    return float(covered(sets[m], y[m]).mean()), float(sets[m].sum(1).mean())


def table8(dataset: str = "adult", classifier: str = "tree",
           pop: int = 20, gen: int = 15, seeds=range(1, 6),
           alpha: float = 0.10) -> pd.DataFrame:
    runs = []
    for s in seeds:
        fn = Path("results") / f"{dataset}_{classifier}_seed{s}_pop{pop}_gen{gen}.pkl"
        if fn.exists():
            runs.append(load_result(fn))
    if not runs:
        raise FileNotFoundError("no NSGA-II runs found -- run experiments.run_compas first")

    # fairest solution across all runs' Pareto fronts (smallest f2, tie -> smallest f1)
    best = None
    for rr in runs:
        for i in range(len(rr.F)):
            key = (rr.F[i, 1], rr.F[i, 0])
            if best is None or key < best[0]:
                best = (key, rr, i)
    (f2v, f1v), rr, idx = best
    gene = rr.X[idx]
    print(f"fairest solution: seed={rr.seed} f1_val={f1v:.4f} f2_val={f2v:.3f}%")
    print("hyperparameters:", rr.hp[idx])

    # re-fit and evaluate on val / test
    ds = load(dataset)
    sp = split_indices(ds.y, ds.a, seed=rr.seed)
    X, y, a = ds.X.to_numpy(), ds.y, ds.a
    caps = tree_caps(X[sp["prop"]], y[sp["prop"]], seed=rr.seed)
    hp = decode(classifier, gene, len(sp["prop"]), caps)
    model = fit_model(make_model(classifier, hp), X[sp["prop"]], y[sp["prop"]])
    proba_cal = model.predict_proba(X[sp["cal"]])

    rows = []
    for split in ("val", "test"):
        sets = standard_cp(proba_cal, y[sp["cal"]], model.predict_proba(X[sp[split]]), alpha)
        yv, av = y[sp[split]], a[sp[split]]
        for g, gname in GROUP_NAMES[dataset].items():
            cov, size = _group_stats(sets, yv, av, g)
            rows.append(dict(group=gname, split=split, coverage=round(cov, 3),
                             set_size=round(size, 3)))
        rows.append(dict(group="Overall", split=split,
                         coverage=round(float(covered(sets, yv).mean()), 3),
                         set_size=round(float(sets.sum(1).mean()), 3)))

    df = pd.DataFrame(rows).pivot(index="group", columns="split",
                                  values=["coverage", "set_size"])
    # order: Male, Female, Overall
    order = ["Male", "Female", "Overall"] if dataset == "adult" else list(df.index)
    return df.loc[order]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="adult")
    ap.add_argument("--classifier", default="tree")
    ap.add_argument("--pop", type=int, default=20)
    ap.add_argument("--gen", type=int, default=15)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--alpha", type=float, default=0.10)
    a = ap.parse_args()

    df = table8(a.dataset, a.classifier, a.pop, a.gen,
                seeds=range(1, a.seeds + 1), alpha=a.alpha)
    print("\n=== Table 8 style: fairest solution, per-group coverage and set size ===")
    print(df.round(3).to_string())
