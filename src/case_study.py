"""
Case study -- paper Table 8: the "fairest" decision-tree solution on Adult.

Table 8 reports, for ONE optimal solution (decision tree, Adult), the coverage
and average set size for the privileged group (Male), the unprivileged group
(Female) and overall -- on validation and on test.

Selection rule:

  For every NSGA-II run (seed) we take that run's FAIREST solution on the
  validation front, i.e. the smallest f2 -- **subject to an efficiency
  budget**: the solution's validation set size f1 must not exceed the
  validation set size of the STANDARD conformal predictor with default
  hyperparameters (same seed, same split).

  Why the budget?  Without it, the "fairest" point of a front is often the
  degenerate corner of the trade-off: f1 close to K (the prediction set
  contains almost every label) where the coverage gap trivially collapses
  to ~0.  That solution is "fair" only because it is uninformative.  The
  budget keeps the case study meaningful: the reported predictor must be at
  least as efficient as the off-the-shelf baseline, and still improve
  fairness.

  Then every chosen solution is re-fit and evaluated per group on
  validation and test, and the numbers are AVERAGED OVER SEEDS (the paper's
  wording: "the fairest solution chosen averaged across 10 independent
  runs").  With budget="none", the f1 constraint is disabled and the minimum-f2
  validation point is selected independently for every seed. This provides
  a no-budget comparison using the same seed set.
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


def select_fairest(F: np.ndarray, f1_budget: float | None = None):
    """Index of the fairest solution of a (f1, f2) front (smallest f2).

    Candidates are restricted to ``f1 <= f1_budget`` when a budget is given;
    ties on f2 are broken by the smaller f1.  If no solution satisfies the
    budget, fall back to the smallest-f1 solution and report it
    (returns ``(index, under_budget)``).
    """
    F = np.asarray(F, dtype=float)
    if f1_budget is None:
        feas = np.ones(len(F), dtype=bool)
    else:
        feas = F[:, 0] <= float(f1_budget) + 1e-12
    if not feas.any():
        return int(np.argmin(F[:, 0])), False
    idx = np.flatnonzero(feas)
    best = idx[np.lexsort((F[idx, 0], F[idx, 1]))[0]]   # min f2, tie -> min f1
    return int(best), True


def _baseline_budget(dataset, classifier, seed, alpha, results_dir="results",
                     method="standard") -> float:
    """Validation f1 of the default-hyperparameter baseline (same seed)."""
    p = Path(results_dir) / "baselines" / f"{dataset}_{classifier}_seed{seed}.csv"
    if p.exists():
        df = pd.read_csv(p)
        d = df[(df["method"] == method) & (df["split"] == "val")]
        if len(d):
            return float(d["f1"].iloc[0])
    from src.baselines import evaluate_baselines
    df = evaluate_baselines(dataset, classifier, seed=seed, alpha=alpha,
                            save_dir=results_dir)
    d = df[(df["method"] == method) & (df["split"] == "val")]
    return float(d["f1"].iloc[0])


def table8(dataset: str = "adult", classifier: str = "tree",
           pop: int = 20, gen: int = 15, seeds=range(1, 6),
           alpha: float = 0.10, budget: str = "standard",
           results_dir: str | Path = "results", return_seeds: bool = False):
    """Table 8 style evaluation: per-seed fairest solution (with an
    efficiency budget), averaged over seeds.

    budget: "standard" | "mondrian" | "none"
        f1 budget = validation set size of that baseline (same seed);
        "none" disables the budget (old, degenerate-prone behaviour).
    """
    if budget not in ("standard", "mondrian", "none"):
        raise ValueError(budget)
    runs = []
    for s in seeds:
        fn = Path(results_dir) / f"{dataset}_{classifier}_seed{s}_pop{pop}_gen{gen}.pkl"
        if fn.exists():
            runs.append(load_result(fn))
    if not runs:
        raise FileNotFoundError("no NSGA-II runs found -- run experiments.run_compas first")

    ds = load(dataset)
    X, y, a = ds.X.to_numpy(), ds.y, ds.a
    rows, per_seed = [], []
    for rr in runs:
        sp = split_indices(ds.y, ds.a, seed=rr.seed)
        caps = tree_caps(X[sp["prop"]], y[sp["prop"]], seed=rr.seed)
        b = None if budget == "none" else _baseline_budget(
            dataset, classifier, rr.seed, alpha, results_dir, budget)
        i, ok = select_fairest(rr.F, b)
        f1v, f2v = float(rr.F[i, 0]), float(rr.F[i, 1])
        gene = rr.X[i]
        hp = decode(classifier, gene, len(sp["prop"]), caps)
        model = fit_model(make_model(classifier, hp), X[sp["prop"]], y[sp["prop"]])
        proba_cal = model.predict_proba(X[sp["cal"]])

        rec = dict(seed=rr.seed, f1_val=f1v, f2_val=f2v,
                   budget=(None if b is None else round(b, 4)),
                   under_budget=(None if b is None else bool(ok)), hp=hp)
        print(f"seed={rr.seed}: f1_val={f1v:.4f} f2_val={f2v:.3f}% "
              f"budget={'-' if b is None else f'{b:.4f}'}"
              f"{'' if ok or b is None else '  [fallback: no solution under budget]'}")

        for split in ("val", "test"):
            sets = standard_cp(proba_cal, y[sp["cal"]],
                               model.predict_proba(X[sp[split]]), alpha)
            yv, av = y[sp[split]], a[sp[split]]
            for g, gname in GROUP_NAMES[dataset].items():
                cov, size = _group_stats(sets, yv, av, g)
                rec[f"{split}_{gname}_coverage"] = cov
                rec[f"{split}_{gname}_set_size"] = size
                rows.append(dict(seed=rr.seed, group=gname, split=split,
                                 coverage=cov, set_size=size))
            overall_cov = float(covered(sets, yv).mean())
            overall_size = float(sets.sum(1).mean())
            rec[f"{split}_Overall_coverage"] = overall_cov
            rec[f"{split}_Overall_set_size"] = overall_size
            rows.append(dict(seed=rr.seed, group="Overall", split=split,
                             coverage=overall_cov, set_size=overall_size))
        per_seed.append(rec)

    long = pd.DataFrame(rows)
    agg = (long.groupby(["group", "split"])[["coverage", "set_size"]]
               .mean().round(3))
    piv = agg.unstack("split").swaplevel(axis=1).sort_index(axis=1)
    order = ["Male", "Female", "Overall"] if dataset == "adult" else list(piv.index)
    mean_df = piv.loc[order]

    per_seed_df = pd.DataFrame(per_seed)
    if return_seeds:
        return mean_df, per_seed_df
    return mean_df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="adult")
    ap.add_argument("--classifier", default="tree")
    ap.add_argument("--pop", type=int, default=20)
    ap.add_argument("--gen", type=int, default=15)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--alpha", type=float, default=0.10)
    ap.add_argument("--budget", choices=["standard", "mondrian", "none"],
                    default="standard")
    ap.add_argument("--results-dir", default="results")
    a = ap.parse_args()

    df = table8(a.dataset, a.classifier, a.pop, a.gen,
                seeds=range(1, a.seeds + 1), alpha=a.alpha,
                budget=a.budget, results_dir=a.results_dir)
    print("\n=== Table 8 style: fairest solution per seed, averaged over seeds ===")
    print(df.round(3).to_string())
