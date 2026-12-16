"""
Analysis: turn saved NSGA-II runs + baselines into the paper's tables.

  * Table 3 : empirical (marginal) coverage on test for alpha in {0.05, 0.10, 0.20}
  * Tables 4-7 : percentile summary of the Pareto front (mean (std) over seeds)
                 NOTE the paper's convention: for a given percentile q of f1 the
                 paired f2 value is the COMPLEMENTARY percentile (1 - q), because
                 the front is sorted by efficiency (low f1 <-> high f2).
  * Friedman + Nemenyi (5%) : is a percentile row significantly different from
                 both baselines (standard CP, Mondrian CP)?

Run:
    python -m src.analysis --dataset compas --classifier logit --pop 20 --gen 15 --seeds 5
"""
from __future__ import annotations

import argparse
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from src.conformal import (standard_cp, mondrian_cp, aps_cp, label_scores,
                           hinge_scores, conformal_quantile, set_size,
                           fairness_gap, coverage)
from src.data import load, split_indices
from src.moo import load_result
from src.models import decode, make_model, fit_model, tree_caps

PERCS = [("min", 0.0), ("Q1", 0.25), ("Q2", 0.5), ("Q3", 0.75), ("max", 1.0)]


# ---------------------------------------------------------------------------
# Re-evaluate one Pareto solution on test (refit with the same seed)
# ---------------------------------------------------------------------------
def _solution_test_metrics(gene, classifier, data, caps, n_train, alpha,
                           score="hinge"):
    hp = decode(classifier, gene, n_train, caps)
    model = fit_model(make_model(classifier, hp), data["X_prop"], data["y_prop"])
    proba_cal = model.predict_proba(data["X_cal"])
    proba_test = model.predict_proba(data["X_test"])
    if score == "aps":
        sets = aps_cp(proba_cal, data["y_cal"], proba_test, alpha, seed=7)
    else:
        sets = standard_cp(proba_cal, data["y_cal"], proba_test, alpha)
    return (set_size(sets),
            fairness_gap(sets, data["y_test"], data["a_test"], data["priv"]),
            coverage(sets, data["y_test"]))


def run_front_test(dataset: str, rr, alpha: float = 0.10, score: str = "hinge"):
    """Return (f1_test, f2_test, coverage_test) arrays for one NSGA-II run."""
    ds = load(dataset)
    sp = split_indices(ds.y, ds.a, seed=rr.seed)
    X, y = ds.X.to_numpy(), ds.y
    data = dict(X_prop=X[sp["prop"]], y_prop=y[sp["prop"]],
                X_cal=X[sp["cal"]], y_cal=y[sp["cal"]],
                X_test=X[sp["test"]], y_test=y[sp["test"]], a_test=ds.a[sp["test"]],
                priv=ds.priv)
    caps = tree_caps(data["X_prop"], data["y_prop"], seed=rr.seed)
    n_train = len(data["y_prop"])
    f1, f2, cov = [], [], []
    for g in rr.X:
        a_, b_, c_ = _solution_test_metrics(g, rr.classifier, data, caps, n_train, alpha, score)
        f1.append(a_); f2.append(b_); cov.append(c_)
    return np.array(f1), np.array(f2), np.array(cov)


# ---------------------------------------------------------------------------
# Percentile summary of a front (paper's complementary-percentile rule)
# ---------------------------------------------------------------------------
def front_percentiles(f1: np.ndarray, f2: np.ndarray) -> dict:
    """For each percentile q of f1 take the (1-q) percentile of f2."""
    order = np.argsort(f1)
    f1s, f2s = f1[order], f2[order]
    out = {}
    for name, q in PERCS:
        out[name] = (float(np.quantile(f1s, q)), float(np.quantile(f2s, 1.0 - q)))
    return out


# ---------------------------------------------------------------------------
# Collect runs
# ---------------------------------------------------------------------------
def load_runs(dataset: str, classifier: str, pop: int, gen: int, seeds,
              score: str = "hinge"):
    runs = []
    tag = "" if score == "hinge" else f"_{score}"
    for s in seeds:
        fn = Path("results") / f"{dataset}_{classifier}{tag}_seed{s}_pop{pop}_gen{gen}.pkl"
        if fn.exists():
            runs.append(load_result(fn))
        else:
            print(f"[warn] missing run: {fn}")
    return runs


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------
def percentile_table(dataset, classifier, runs, alpha=0.10, score="hinge"):
    """Rows: percentile; columns: f1/f2 for val + test. Values: mean (std) over seeds."""
    rows = []
    for rr in runs:
        pv = front_percentiles(rr.F[:, 0], rr.F[:, 1])
        f1t, f2t, _ = run_front_test(dataset, rr, alpha, score)
        pt = front_percentiles(f1t, f2t)
        for name, _ in PERCS:
            rows.append(dict(seed=rr.seed, row=name,
                             f1_val=pv[name][0], f2_val=pv[name][1],
                             f1_test=pt[name][0], f2_test=pt[name][1]))
    df = pd.DataFrame(rows)
    agg = (df.groupby("row", sort=False)[["f1_val", "f2_val", "f1_test", "f2_test"]]
             .agg(["mean", "std"]).round(4))
    return df, agg


def baselines_for(dataset, classifier, seeds, alpha=0.10):
    """Baseline rows (mean (std) over seeds) for comparison with the front."""
    from src.baselines import evaluate_baselines
    frames = []
    for s in seeds:
        fn = Path("results") / "baselines" / f"{dataset}_{classifier}_seed{s}.csv"
        if fn.exists():
            frames.append(pd.read_csv(fn))
        else:
            frames.append(evaluate_baselines(dataset, classifier, seed=s,
                                             alpha=alpha, save_dir="results"))
    df = pd.concat(frames, ignore_index=True)
    out = {}
    for method in ("standard", "mondrian"):
        d = df[df["method"] == method]
        out[method] = {
            "f1_val": (d[d.split == "val"].f1.mean(), d[d.split == "val"].f1.std()),
            "f2_val": (d[d.split == "val"].f2.mean(), d[d.split == "val"].f2.std()),
            "f1_test": (d[d.split == "test"].f1.mean(), d[d.split == "test"].f1.std()),
            "f2_test": (d[d.split == "test"].f2.mean(), d[d.split == "test"].f2.std()),
        }
    return df, out


def significancance_table(dataset, classifier, runs, base_df, alpha=0.10):
    """Friedman + Nemenyi: percentile row vs standard & Mondrian, per column."""
    from scipy.stats import friedmanchisquare
    import scikit_posthocs as sp

    # per-seed values: percentile rows
    recs = []
    for rr in runs:
        pv = front_percentiles(rr.F[:, 0], rr.F[:, 1])
        f1t, f2t, _ = run_front_test(dataset, rr, alpha)
        pt = front_percentiles(f1t, f2t)
        for name, _ in PERCS:
            recs.append(dict(seed=rr.seed, row=name,
                             f1_val=pv[name][0], f2_val=pv[name][1],
                             f1_test=pt[name][0], f2_test=pt[name][1]))
    pf = pd.DataFrame(recs)

    # per-seed baseline values
    b = base_df.copy()
    for method in ("standard", "mondrian"):
        pass
    b_std_v = b[(b.method == "standard") & (b.split == "val")].set_index("seed")
    b_std_t = b[(b.method == "standard") & (b.split == "test")].set_index("seed")
    b_mon_v = b[(b.method == "mondrian") & (b.split == "val")].set_index("seed")
    b_mon_t = b[(b.method == "mondrian") & (b.split == "test")].set_index("seed")

    def per_seed(col):
        """Return DataFrame seed x [percentile, standard, mondrian] for `col`."""
        out = pd.DataFrame(index=sorted(pf.seed.unique()))
        for name, _ in PERCS:
            out[name] = pf[pf.row == name].set_index("seed")[col]
        if col == "f1_val":
            out["standard"] = b_std_v["f1"]; out["mondrian"] = b_mon_v["f1"]
        elif col == "f2_val":
            out["standard"] = b_std_v["f2"]; out["mondrian"] = b_mon_v["f2"]
        elif col == "f1_test":
            out["standard"] = b_std_t["f1"]; out["mondrian"] = b_mon_t["f1"]
        elif col == "f2_test":
            out["standard"] = b_std_t["f2"]; out["mondrian"] = b_mon_t["f2"]
        return out.dropna()

    results = {}
    for col in ("f1_val", "f2_val", "f1_test", "f2_test"):
        m = per_seed(col)
        for name, _ in PERCS:
            data3 = m[[name, "standard", "mondrian"]]
            try:
                stat, p = friedmanchisquare(*[data3[c].values for c in data3.columns])
                nemenyi = sp.posthoc_nemenyi_friedman(data3.values)
                # columns: [0]=percentile row, [1]=standard, [2]=mondrian
                p_std = float(nemenyi.iloc[0, 1]); p_mon = float(nemenyi.iloc[0, 2])
                sig = (p_std < 0.05) and (p_mon < 0.05)
            except Exception:
                stat, p, p_std, p_mon, sig = np.nan, np.nan, np.nan, np.nan, False
            results[(col, name)] = dict(friedman_p=p, nemenyi_vs_std=p_std,
                                        nemenyi_vs_mondrian=p_mon, significant=sig)
    return pd.DataFrame([dict(col=k[0], row=k[1], **v) for k, v in results.items()])


# ---------------------------------------------------------------------------
# Table 3: marginal validity at several alphas
# ---------------------------------------------------------------------------
def validity_table(dataset, classifier, runs, alphas=(0.05, 0.10, 0.20), score="hinge"):
    from src.conformal import standard_cp
    ds = load(dataset)
    rows = []
    for rr in runs:
        sp = split_indices(ds.y, ds.a, seed=rr.seed)
        X, y = ds.X.to_numpy(), ds.y
        data = dict(X_prop=X[sp["prop"]], y_prop=y[sp["prop"]],
                    X_cal=X[sp["cal"]], y_cal=y[sp["cal"]],
                    X_test=X[sp["test"]], y_test=y[sp["test"]], priv=ds.priv)
        caps = tree_caps(data["X_prop"], data["y_prop"], seed=rr.seed)
        n_train = len(data["y_prop"])
        for g in rr.X:
            hp = decode(classifier, g, n_train, caps)
            model = fit_model(make_model(classifier, hp), data["X_prop"], data["y_prop"])
            pc, pt = model.predict_proba(data["X_cal"]), model.predict_proba(data["X_test"])
            for alpha in alphas:
                if score == "aps":
                    sets = aps_cp(pc, data["y_cal"], pt, alpha, seed=7)
                else:
                    sets = standard_cp(pc, data["y_cal"], pt, alpha)
                rows.append(dict(seed=rr.seed, alpha=alpha,
                                 coverage=coverage(sets, data["y_test"])))
    df = pd.DataFrame(rows)
    agg = df.groupby("alpha")["coverage"].agg(["mean", "std"]).round(4)
    return df, agg


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="compas")
    ap.add_argument("--classifier", default="logit")
    ap.add_argument("--pop", type=int, default=20)
    ap.add_argument("--gen", type=int, default=15)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--start-seed", type=int, default=1)
    ap.add_argument("--alpha", type=float, default=0.10)
    ap.add_argument("--score", choices=["hinge", "aps"], default="hinge")
    a = ap.parse_args()

    seeds = list(range(a.start_seed, a.start_seed + a.seeds))
    runs = load_runs(a.dataset, a.classifier, a.pop, a.gen, seeds, a.score)
    print(f"loaded {len(runs)} runs for {a.dataset}/{a.classifier}")
    if not runs:
        print(f"\nNo runs found for {a.dataset}/{a.classifier} (score={a.score}). First run:\n"
              f"  python -m experiments.run_compas {a.dataset} {a.classifier} "
              f"--pop {a.pop} --gen {a.gen} --seeds {a.seeds} --score {a.score}")
        raise SystemExit(1)

    print("\n========== TABLE 3 : marginal validity on test ==========")
    _, vt = validity_table(a.dataset, a.classifier, runs, score=a.score)
    print(vt.to_string())

    print("\n========== TABLES 4-7 : percentile summary (mean (std) over seeds) ==========")
    dfp, agg = percentile_table(a.dataset, a.classifier, runs, alpha=a.alpha, score=a.score)
    print(agg.to_string())

    print("\n--- per-seed records ---")
    print(dfp.round(4).to_string(index=False))

    base_df, bsum = baselines_for(a.dataset, a.classifier, seeds, alpha=a.alpha)
    print("\n--- baselines (mean (std) over seeds) ---")
    for m, d in bsum.items():
        print(f"{m:9s} f1_val={d['f1_val'][0]:.4f} ({d['f1_val'][1]:.4f}) "
              f"f2_val={d['f2_val'][0]:.3f} ({d['f2_val'][1]:.3f}) "
              f"f1_test={d['f1_test'][0]:.4f} ({d['f1_test'][1]:.4f}) "
              f"f2_test={d['f2_test'][0]:.3f} ({d['f2_test'][1]:.3f})")

    sig = significancance_table(a.dataset, a.classifier, runs, base_df, alpha=a.alpha)
    print("\n--- Friedman + Nemenyi (p < 0.05 vs BOTH baselines -> significant) ---")
    print(sig.round(4).to_string(index=False))
