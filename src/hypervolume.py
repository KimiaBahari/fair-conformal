"""
Hypervolume comparison of Pareto fronts -- the quantitative companion of the
2 x 3 experiment {hinge, APS} x {logit, tree, gb}.

Why: looking at two fronts is not enough to say which one is "better".
Hypervolume (HV) measures the area (volume) dominated by the front up to a
fixed reference point: a LARGER HV means a better front (more of the
trade-off space is covered).

Protocol:
  * objectives are taken on the validation set (that is what NSGA-II sees);
  * before computing HV, both objectives are min-max normalised using GLOBAL
    bounds across every front compared (so the numbers are comparable):
        f1 -> [min_f1, K]     f2 -> [0, max_f2]
  * reference point  = (1.05, 1.05) in the normalised space;
  * HV is computed per seed; we report mean (std) over seeds and
    paired Wilcoxon tests hinge vs aps (same classifier, same seeds) and
    Friedman across classifiers (same score, same seeds).

Run:
    python -m src.hypervolume --dataset compas --pop 20 --gen 15 --seeds 5
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from pymoo.indicators.hv import HV

from src.moo import load_result

CLASSIFIERS = ("logit", "tree", "gb")
SCORES = ("hinge", "aps")
REF = np.array([1.05, 1.05])


def _path(dataset, classifier, score, seed, pop, gen, results_dir="results"):
    tag = "" if score == "hinge" else f"_{score}"
    return Path(results_dir) / f"{dataset}_{classifier}{tag}_seed{seed}_pop{pop}_gen{gen}.pkl"


def load_all(dataset, pop, gen, seeds, results_dir="results"): 
    """dict[(clf, score)][seed] = RunResult (only existing files)."""
    out = {}
    for clf in CLASSIFIERS:
        for score in SCORES:
            runs = {}
            for s in seeds:
                p = _path(dataset, clf, score, s, pop, gen, results_dir)
                if p.exists():
                    runs[s] = load_result(p)
            if runs:
                out[(clf, score)] = runs
    return out


def normalise_fronts(all_runs, K):
    """Global min-max bounds -> list of normalised fronts for each run."""
    f1s = np.concatenate([r.F[:, 0] for runs in all_runs.values() for r in runs.values()])
    f2s = np.concatenate([r.F[:, 1] for runs in all_runs.values() for r in runs.values()])
    lo1, hi1 = float(f1s.min()), float(K)   # set size lives in [min_f1, K]
    lo2, hi2 = 0.0, float(f2s.max()) * 1.05 + 1e-9

    def norm(F):
        n = np.empty_like(F)
        n[:, 0] = (F[:, 0] - lo1) / (hi1 - lo1)
        n[:, 1] = (F[:, 1] - lo2) / (hi2 - lo2)
        return n

    return norm, dict(f1=(lo1, hi1), f2=(lo2, hi2))


def hv_table(dataset, pop, gen, seeds, results_dir="results"):
    all_runs = load_all(dataset, pop, gen, seeds, results_dir=results_dir)
    if not all_runs:
        print("no runs found")
        return None, None
    from src.data import load
    K = load(dataset).K
    norm, bounds = normalise_fronts(all_runs, K)
    ind = HV(ref_point=REF)

    rows = []
    for (clf, score), runs in all_runs.items():
        for s, r in runs.items():
            rows.append(dict(classifier=clf, score=score, seed=s,
                             hv=float(ind(norm(r.F))), n_front=len(r.F)))
    df = pd.DataFrame(rows)

    summary = (df.groupby(["classifier", "score"])["hv"]
                 .agg(["mean", "std", "count"]).round(4))
    print(f"normalisation bounds: f1 in [{bounds['f1'][0]:.3f}, {bounds['f1'][1]:.3f}], "
          f"f2 in [{bounds['f2'][0]:.2f}, {bounds['f2'][1]:.2f}]")
    print("\n=== Hypervolume on validation: mean (std) over seeds (higher is better) ===")
    print(summary.to_string())
    return df, summary


def paired_tests(df):
    from scipy.stats import wilcoxon, friedmanchisquare

    print("\n=== Wilcoxon signed-rank: hinge vs APS (paired on seed) ===")
    for clf in CLASSIFIERS:
        a = df[(df.classifier == clf) & (df.score == "hinge")].set_index("seed")["hv"]
        b = df[(df.classifier == clf) & (df.score == "aps")].set_index("seed")["hv"]
        common = a.index.intersection(b.index)
        if len(common) < 2:
            continue
        d = a.loc[common].values - b.loc[common].values
        try:
            stat, p = wilcoxon(d)
        except ValueError:
            stat, p = np.nan, np.nan
        print(f"  {clf:6s}: n={len(common)}  mean hinge={a.loc[common].mean():.4f}  "
              f"mean aps={b.loc[common].mean():.4f}  wilcoxon p={p:.4f}"
              if not np.isnan(p) else f"  {clf:6s}: n={len(common)} (not enough non-zero diffs)")

    print("\n=== Friedman across classifiers (same score, same seeds) ===")
    for score in SCORES:
        sub = df[df.score == score]
        wide = sub.pivot(index="seed", columns="classifier", values="hv").dropna()
        if wide.shape[1] < 3 or len(wide) < 2:
            continue
        stat, p = friedmanchisquare(*[wide[c].values for c in wide.columns])
        print(f"  score={score:5s}: n={len(wide)}  friedman p={p:.4f}  "
              f"means: " + ", ".join(f"{c}={wide[c].mean():.4f}" for c in wide.columns))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="compas")
    ap.add_argument("--pop", type=int, default=20)
    ap.add_argument("--gen", type=int, default=15)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--start-seed", type=int, default=1)
    ap.add_argument("--results-dir", default="results")
    a = ap.parse_args()

    seeds = list(range(a.start_seed, a.start_seed + a.seeds))
    df, summary = hv_table(a.dataset, a.pop, a.gen, seeds, results_dir=a.results_dir)
    if df is not None:
        paired_tests(df)
        out = Path(a.results_dir) / f"hv_{a.dataset}_pop{a.pop}_gen{a.gen}.csv"
        df.to_csv(out, index=False)
        print(f"\n[saved] {out}")
