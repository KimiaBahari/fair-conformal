"""
Figures: mean Pareto fronts -- paper Fig. 1-5 style.

For each (dataset, classifier):
  * gray points  : every solution of every seed (validation objectives)
  * colored line : the "mean front" -- for a grid of quantiles q we average
                   quantile_q(f1) and the COMPLEMENTARY quantile_(1-q)(f2)
                   across runs (paper's compute_average_pareto)
  * markers      : the two baselines (standard CP, Mondrian CP), mean over seeds

And one comparison figure overlaying the mean fronts of logit / tree / rf.

Run:
    python -m src.plots --dataset compas --pop 20 --gen 15 --seeds 5
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")                      # save files without a display
import matplotlib.pyplot as plt

from src.moo import load_result

COLORS = {"logit": "#1f77b4", "tree": "#2ca02c", "rf": "#d62728", "gb": "#ff7f0e"}
LABELS = {"logit": "Logit", "tree": "Decision tree", "rf": "Random forest", "gb": "Gradient boosting"}
FIG_DIR = Path("results") / "figs"


def collect(dataset: str, classifier: str, pop: int, gen: int, seeds):
    runs = []
    for s in seeds:
        fn = Path("results") / f"{dataset}_{classifier}_seed{s}_pop{pop}_gen{gen}.pkl"
        if fn.exists():
            runs.append(load_result(fn))
    return runs


def mean_front(runs, n_points: int = 50):
    """Average of quantile curves: q of f1 paired with 1-q of f2."""
    qs = np.linspace(0.0, 1.0, n_points)
    f1 = np.mean([[np.quantile(r.F[:, 0], q) for q in qs] for r in runs], axis=0)
    f2 = np.mean([[np.quantile(r.F[:, 1], 1.0 - q) for q in qs] for r in runs], axis=0)
    return f1, f2


def baseline_points(dataset: str, classifier: str, seeds):
    """Mean (f1, f2) of each baseline over seeds, from results/baselines CSVs."""
    files = [Path("results") / "baselines" / f"{dataset}_{classifier}_seed{s}.csv"
             for s in seeds]
    files = [f for f in files if f.exists()]
    if not files:
        return {}
    b = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    b = b[b.split == "val"]
    out = {}
    for m in ("standard", "mondrian"):
        d = b[b.method == m]
        out[m] = (float(d.f1.mean()), float(d.f2.mean()))
    return out


def plot_classifier(dataset: str, classifier: str, runs, seeds=None, ax=None,
                    legend: bool = True):
    """One panel: gray scatter + colored mean front (+ baseline markers)."""
    if ax is None:
        fig, ax = plt.subplots(figsize=(6.4, 4.4))
    # gray scatter of all solutions
    for r in runs:
        ax.scatter(r.F[:, 0], r.F[:, 1], s=12, color="0.75", alpha=0.6,
                   linewidths=0, zorder=1)
    # mean front
    mf1, mf2 = mean_front(runs)
    ax.plot(mf1, mf2, "-", color=COLORS[classifier], lw=2.2, zorder=3,
            label=f"{LABELS[classifier]} – mean front")
    ax.scatter(mf1[::8], mf2[::8], s=18, color=COLORS[classifier], zorder=4)

    # baselines
    if seeds is not None:
        bp = baseline_points(dataset, classifier, seeds)
        mk = {"standard": ("^", "#555555"), "mondrian": ("s", "#9467bd")}
        for m, (x, y) in bp.items():
            ax.scatter([x], [y], marker=mk[m][0], s=70, color=mk[m][1],
                       zorder=5, label=f"{m} CP (default HP)")

    ax.set_xlabel("f1  –  mean prediction-set size")
    ax.set_ylabel("f2  –  coverage gap (%)")
    ax.set_title(f"{dataset.upper()} – {LABELS[classifier]}  (validation, alpha=0.10)")
    if legend:
        ax.legend(loc="best", fontsize=8, framealpha=0.9)
    return ax


def compare_classifiers(dataset: str, runs_by_clf: dict, seeds=None):
    fig, ax = plt.subplots(figsize=(6.8, 4.6))
    for clf, runs in runs_by_clf.items():
        if not runs:
            continue
        mf1, mf2 = mean_front(runs)
        ax.plot(mf1, mf2, "-o", markersize=3, color=COLORS[clf], lw=2,
                label=LABELS[clf])
    ax.set_xlabel("f1  –  mean prediction-set size")
    ax.set_ylabel("f2  –  coverage gap (%)")
    ax.set_title(f"{dataset.upper()} – mean Pareto fronts (validation, alpha=0.10)")
    ax.legend(loc="best", fontsize=9)
    return fig, ax


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="compas")
    ap.add_argument("--pop", type=int, default=20)
    ap.add_argument("--gen", type=int, default=15)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--start-seed", type=int, default=1)
    a = ap.parse_args()

    seeds = list(range(a.start_seed, a.start_seed + a.seeds))
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    runs_by_clf = {}
    for clf in ("logit", "tree", "rf", "gb"):
        runs = collect(a.dataset, clf, a.pop, a.gen, seeds)
        runs_by_clf[clf] = runs
        if not runs:
            print(f"[skip] no runs for {a.dataset}/{clf}")
            continue
        fig, ax = plt.subplots(figsize=(6.4, 4.4))
        plot_classifier(a.dataset, clf, runs, seeds=seeds, ax=ax)
        fn = FIG_DIR / f"{a.dataset}_{clf}_front.png"
        fig.tight_layout(); fig.savefig(fn, dpi=150); plt.close(fig)
        print(f"[fig] {fn}")

    if sum(bool(r) for r in runs_by_clf.values()) >= 2:
        fig, ax = compare_classifiers(a.dataset, runs_by_clf, seeds=seeds)
        fn = FIG_DIR / f"{a.dataset}_compare_fronts.png"
        fig.tight_layout(); fig.savefig(fn, dpi=150); plt.close(fig)
        print(f"[fig] {fn}")


if __name__ == "__main__":
    main()
