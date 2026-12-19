"""Summarize newly added corrected-split experiments without touching results/."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from pymoo.indicators.hv import HV

from src.conformal import coverage, fairness_gap, set_size, standard_cp
from src.data import load, split_indices
from src.models import decode, fit_model, make_model, tree_caps
from src.moo import load_result


RESULTS = Path("results_splitfix")


def _front_path(dataset, classifier, seed, pop, gen):
    return RESULTS / f"{dataset}_{classifier}_seed{seed}_pop{pop}_gen{gen}.pkl"


def _front_comparison(classifier: str) -> str:
    small = load_result(_front_path("compas", classifier, 1, 20, 15))
    full = load_result(_front_path("compas", classifier, 1, 50, 200))
    fronts = [small.F, full.F]
    lo1 = min(float(f[:, 0].min()) for f in fronts)
    hi1 = 2.0
    hi2 = max(float(f[:, 1].max()) for f in fronts) * 1.05 + 1e-9
    metric = HV(ref_point=np.array([1.05, 1.05]))
    out = [f"COMPAS / {classifier} / seed 1; validation-front comparison"]
    for label, rr in (("reduced budget (pop=20, gen=15)", small),
                      ("paper population/generation cap (pop=50, gen=200)", full)):
        norm = np.column_stack(((rr.F[:, 0] - lo1) / (hi1 - lo1),
                                rr.F[:, 1] / hi2))
        out.append(
            f"  {label}: actual_generations={rr.n_gen}, front_size={len(rr.F)}, "
            f"f1_range=[{rr.F[:,0].min():.4f}, {rr.F[:,0].max():.4f}], "
            f"f2_range=[{rr.F[:,1].min():.4f}, {rr.F[:,1].max():.4f}], "
            f"HV_shared_bounds={float(metric(norm)):.6f}"
        )
    return "\n".join(out)


def _diabetes_tree() -> str:
    ds = load("diabetes")
    X, y, a = ds.X.to_numpy(), ds.y, ds.a
    lines = ["Diabetes / tree / hinge; corrected split; pop=20, gen=15; validation-selected min-f2 point"]
    rows = []
    for seed in range(1, 4):
        rr = load_result(_front_path("diabetes", "tree", seed, 20, 15))
        i = int(np.argmin(rr.F[:, 1]))
        split = split_indices(y, a, seed=seed)
        caps = tree_caps(X[split["prop"]], y[split["prop"]], seed=seed)
        hp = decode("tree", rr.X[i], len(split["prop"]), caps)
        model = fit_model(make_model("tree", hp), X[split["prop"]], y[split["prop"]])
        p_cal = model.predict_proba(X[split["cal"]])
        p_test = model.predict_proba(X[split["test"]])
        sets = standard_cp(p_cal, y[split["cal"]], p_test, alpha=0.10)
        rows.append((seed, rr.n_gen, len(rr.F), rr.F[i, 0], rr.F[i, 1],
                     coverage(sets, y[split["test"]]), set_size(sets),
                     fairness_gap(sets, y[split["test"]], a[split["test"]], ds.priv)))
    lines.append("seed | actual_gen | front_n | f1_val | f2_val_pct | coverage_test | set_size_test | f2_test_pct")
    lines.extend(" | ".join([str(r[0]), str(r[1]), str(r[2]), *(f"{x:.6f}" for x in r[3:])]) for r in rows)
    arr = np.asarray([r[3:] for r in rows], dtype=float)
    means = arr.mean(axis=0)
    sds = arr.std(axis=0, ddof=1)
    lines.append("mean (sample SD): " + " | ".join(f"{m:.6f} ({sd:.6f})" for m, sd in zip(means, sds)))
    return "\n".join(lines)


def main() -> None:
    sections = [
        "Extended corrected-split experiment summary",
        "These are additional runs; prior results in results/ are not read.",
        _front_comparison("tree"),
        _front_comparison("logit"),
        _diabetes_tree(),
    ]
    out = RESULTS / "extended_runs_summary.txt"
    out.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    print(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
