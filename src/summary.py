"""
Final summary: collect every table into ONE text file  (results/summary_final.txt)
and draw HV barplots (results/figs/hv_barplot_<dataset>.png).

Run:  python -m src.summary --pop 20 --gen 15
"""
from __future__ import annotations

import argparse
import contextlib
import io
import re
from pathlib import Path

import numpy as np
import pandas as pd

from src.analysis import load_runs, validity_table, percentile_table, baselines_for
from src.hypervolume import hv_table

DATASETS = ("compas", "adult")
CLASSIFIERS = ("logit", "tree", "gb")
SCORES = ("hinge", "aps")


def seeds_available(dataset, classifier, score, pop, gen):
    tag = "" if score == "hinge" else f"_{score}"
    pat = f"{dataset}_{classifier}{tag}_seed*_pop{pop}_gen{gen}.pkl"
    out = []
    for f in Path("results").glob(pat):
        m = re.search(r"_seed(\d+)_", f.name)
        if m:
            out.append(int(m.group(1)))
    return sorted(out)


def hv_barplot(dataset: str):
    """Bar chart of mean HV (+/- std) per (classifier, score)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    files = sorted(Path("results").glob(f"hv_{dataset}_pop*.csv"))
    if not files:
        print(f"[hv_barplot] no hv csv for {dataset}")
        return
    df = pd.read_csv(files[-1])
    piv = df.pivot_table(index="classifier", columns="score", values="hv",
                         aggfunc=["mean", "std"])
    clfs = [c for c in CLASSIFIERS if c in piv.index]
    x = np.arange(len(clfs))
    w = 0.35
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    for k, score in enumerate(("hinge", "aps")):
        mean = [piv.loc[c, ("mean", score)] if ("mean", score) in piv.columns else np.nan
                for c in clfs]
        std = [piv.loc[c, ("std", score)] if ("std", score) in piv.columns else np.nan
               for c in clfs]
        ax.bar(x + (k - 0.5) * w, mean, w, yerr=std, capsize=3,
               label=score, alpha=0.85,
               color="#1f77b4" if score == "hinge" else "#ff7f0e")
    ax.set_xticks(x)
    ax.set_xticklabels(clfs)
    ax.set_ylabel("Hypervolume (higher is better)")
    ax.set_title(f"{dataset.upper()} — hypervolume of Pareto fronts (validation)")
    ax.legend()
    fig.tight_layout()
    out = Path("results") / "figs" / f"hv_barplot_{dataset}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print(f"[fig] {out}")


def main(pop: int, gen: int):
    lines: list[str] = []

    def P(s: str = ""):
        print(s)
        lines.append(s)

    P("=" * 78)
    P("FINAL SUMMARY -- Fair conformal prediction (reproduction + APS/GB extension)")
    P(f"settings: pop={pop} gen={gen} alpha=0.10; objectives on validation")
    P("=" * 78)

    for dataset in DATASETS:
        P("\n" + "#" * 78)
        P(f"# DATASET: {dataset.upper()}")
        P("#" * 78)
        for clf in CLASSIFIERS:
            for score in SCORES:
                seeds = seeds_available(dataset, clf, score, pop, gen)
                if not seeds:
                    continue
                runs = load_runs(dataset, clf, pop, gen, seeds, score)
                P(f"\n--- {clf} / {score}  (seeds={seeds}) ---")
                _, vt = validity_table(dataset, clf, runs, score=score)
                P("\n[Table 3] marginal coverage on test:")
                P(vt.to_string())
                _, agg = percentile_table(dataset, clf, runs, alpha=0.10, score=score)
                P("\n[Tables 4-7] percentile summary (mean (std) over seeds):")
                P(agg.to_string())

        P("\n--- baselines (default hyperparameters) ---")
        bdir = Path("results") / "baselines"
        for clf in CLASSIFIERS:
            files = sorted(bdir.glob(f"{dataset}_{clf}_seed*.csv"))
            if not files:
                continue
            seeds = sorted({int(re.search(r"_seed(\d+)", f.name).group(1))
                            for f in files})
            try:
                _, bsum = baselines_for(dataset, clf, seeds, alpha=0.10)
            except Exception as e:          # pragma: no cover
                P(f"  {clf}: {e}")
                continue
            for m, d in bsum.items():
                P(f"  {clf:6s} {m:9s} f1_val={d['f1_val'][0]:.4f} ({d['f1_val'][1]:.4f}) "
                  f"f2_val={d['f2_val'][0]:.3f} ({d['f2_val'][1]:.3f}) "
                  f"f1_test={d['f1_test'][0]:.4f} ({d['f1_test'][1]:.4f}) "
                  f"f2_test={d['f2_test'][0]:.3f} ({d['f2_test'][1]:.3f})")

    P("\n" + "=" * 78)
    P("HYPERVOLUME (2x3: hinge/APS x logit/tree/gb)")
    P("=" * 78)
    for dataset in DATASETS:
        P(f"\n--- {dataset} ---")
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                df, _ = hv_table(dataset, pop, gen, list(range(1, 11)))
            P(buf.getvalue().rstrip())
            if df is not None:
                out_csv = Path("results") / f"hv_{dataset}_pop{pop}_gen{gen}.csv"
                df.to_csv(out_csv, index=False)
        except Exception as e:              # pragma: no cover
            P(f"  HV failed: {e}")
        hv_barplot(dataset)

    out = Path("results") / "summary_final.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[saved] {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pop", type=int, default=20)
    ap.add_argument("--gen", type=int, default=15)
    a = ap.parse_args()
    main(a.pop, a.gen)
