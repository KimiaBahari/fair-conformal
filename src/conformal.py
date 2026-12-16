"""
Split conformal prediction (classification) -- the "judge" of our pipeline.

Implements, following the paper:
  * non-conformity score: hinge / LAC,  Delta(y, h(x)) = 1 - h(x)_y   (Eq. 15)
  * split conformal predictor with the (n+1)(1-alpha) quantile
  * Mondrian (group-conditional) version used only as a baseline

Reference: Garcia-Galindo et al. (2025), Machine Learning 114:27.
"""
from __future__ import annotations

import numpy as np


# ---------------------------------------------------------------------------
# Non-conformity scores
# ---------------------------------------------------------------------------
def hinge_scores(proba: np.ndarray) -> np.ndarray:
    """Hinge / LAC non-conformity score for every label.

    proba: (n, K) predicted class probabilities  ->  scores: (n, K) = 1 - proba
    """
    return 1.0 - proba


def label_scores(scores: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Extract the score of the TRUE label for each sample: scores[i, y[i]]."""
    return scores[np.arange(len(y)), y]


# ---------------------------------------------------------------------------
# Conformal quantile (finite-sample correction)
# ---------------------------------------------------------------------------
def conformal_quantile(cal_scores: np.ndarray, alpha: float) -> float:
    """The split-CP threshold: the ceil((n+1)(1-alpha))-th smallest cal score.

    Equivalent to the p-value rule  p_y = #{s_i > s} / (n+1) > alpha.
    If the index exceeds n, no finite threshold exists -> return +inf,
    which makes the prediction set all of Y (valid but uninformative).
    """
    n = len(cal_scores)
    k = int(np.ceil((n + 1) * (1.0 - alpha)))
    if k > n:
        return np.inf
    k = max(k, 1)
    return float(np.sort(cal_scores)[k - 1])


# ---------------------------------------------------------------------------
# Prediction sets
# ---------------------------------------------------------------------------
def standard_cp(proba_cal: np.ndarray, y_cal: np.ndarray,
                proba_eval: np.ndarray, alpha: float) -> np.ndarray:
    """Standard (marginal) split conformal predictor.

    Returns a boolean matrix (n_eval, K): True where the label is in Gamma(x).
    """
    s_cal = label_scores(hinge_scores(proba_cal), y_cal)
    q = conformal_quantile(s_cal, alpha)
    return hinge_scores(proba_eval) <= q


def mondrian_cp(proba_cal: np.ndarray, y_cal: np.ndarray, a_cal: np.ndarray,
                proba_eval: np.ndarray, a_eval: np.ndarray,
                alpha: float) -> np.ndarray:
    """Mondrian (group-conditional) split conformal predictor.

    One threshold per sensitive group, calibrated only on that group.
    Used as a baseline: the paper does NOT use Mondrian inside NSGA-II.
    """
    s_cal = label_scores(hinge_scores(proba_cal), y_cal)
    S_eval = hinge_scores(proba_eval)
    sets = np.zeros_like(S_eval, dtype=bool)
    for g in np.unique(a_eval):
        mask_cal = a_cal == g
        if mask_cal.sum() == 0:          # group unseen in calibration -> all labels
            sets[a_eval == g] = True
            continue
        q = conformal_quantile(s_cal[mask_cal], alpha)
        sets[a_eval == g] = S_eval[a_eval == g] <= q
    return sets


# ---------------------------------------------------------------------------
# Metrics (coverage / set size / fairness gap)
# ---------------------------------------------------------------------------
def covered(sets: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Boolean per sample: is the true label inside the prediction set?"""
    return sets[np.arange(len(y)), y]


def coverage(sets: np.ndarray, y: np.ndarray) -> float:
    """Empirical (marginal) coverage."""
    return float(covered(sets, y).mean())


def group_coverages(sets: np.ndarray, y: np.ndarray, a: np.ndarray) -> dict:
    """Empirical coverage for every group of the sensitive attribute."""
    c = covered(sets, y)
    return {int(g): float(c[a == g].mean()) for g in np.unique(a)}


def set_size(sets: np.ndarray) -> float:
    """Average prediction-set size  f1  (Eq. 12)."""
    return float(sets.sum(axis=1).mean())


def fairness_gap(sets: np.ndarray, y: np.ndarray, a: np.ndarray,
                 priv: int) -> float:
    """Equalized-coverage gap  f2  (Eq. 13), in percent.

    Mean |coverage(priv) - coverage(unpriv group)| over all unprivileged groups.
    """
    c = covered(sets, y)
    cov_priv = c[a == priv].mean()
    gaps = [abs(cov_priv - c[a == g].mean()) for g in np.unique(a) if g != priv]
    return float(100.0 * np.mean(gaps))


# ---------------------------------------------------------------------------
# APS (Adaptive Prediction Sets) non-conformity score -- our improvement
# ---------------------------------------------------------------------------
def aps_scores(proba: np.ndarray, rng=None) -> np.ndarray:
    """APS score for every label: cumulative probability over the labels
    ranked no less than it.

    If `rng` is given the RANDOMIZED version is used (Romano et al. 2020):
    subtracting U*p_i smooths the ties. Randomization is needed here because
    with K=2 the non-randomized APS degenerates: the cumsum hits 1.0 for the
    second label, so the threshold becomes 1.0 -> always the full set.
    """
    n, K = proba.shape
    order = np.argsort(-proba, axis=1, kind="stable")
    p_sorted = np.take_along_axis(proba, order, axis=1)
    cum = np.cumsum(p_sorted, axis=1)
    if rng is not None:
        u = rng.uniform(size=(n, 1))
        cum = cum - u * p_sorted
    out = np.empty_like(cum)
    np.put_along_axis(out, order, cum, axis=1)
    return out


def aps_cp(proba_cal: np.ndarray, y_cal: np.ndarray,
           proba_eval: np.ndarray, alpha: float, seed: int = 0) -> np.ndarray:
    """Split conformal predictor with the randomized APS score.

    Fixed seeds keep the randomization deterministic across NSGA-II calls,
    so different individuals are always evaluated on the same noise.
    """
    from numpy.random import default_rng
    rng_cal = default_rng(seed)
    rng_eval = default_rng(seed + 1)
    s_cal = label_scores(aps_scores(proba_cal, rng_cal), y_cal)
    q = conformal_quantile(s_cal, alpha)
    return aps_scores(proba_eval, rng_eval) <= q


# ---------------------------------------------------------------------------
# Sanity check: Coverage on a real dataset (paper Table 3 style)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # python src/conformal.py  -> quick self-test
    from pathlib import Path
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    from src.data import load, split_indices, summarize

    ds = load("adult")
    print(summarize(ds))
    sp = split_indices(ds.y, ds.a, seed=42)

    X, y = ds.X.to_numpy(), ds.y
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500))
    model.fit(X[sp["prop"]], y[sp["prop"]])

    proba_cal = model.predict_proba(X[sp["cal"]])
    proba_test = model.predict_proba(X[sp["test"]])

    print("\n alpha |  coverage(test)  | mean set size")
    for alpha in (0.05, 0.10, 0.20):
        sets = standard_cp(proba_cal, y[sp["cal"]], proba_test, alpha)
        print(f" {alpha:4.2f}  |     {coverage(sets, y[sp['test']]):.3f}      |"
              f"    {set_size(sets):.3f}")

    # Mondrian (baseline) on the same split
    sets_m = mondrian_cp(proba_cal, y[sp["cal"]], ds.a[sp["cal"]],
                         proba_test, ds.a[sp["test"]], 0.10)
    print("\n Mondrian alpha=0.10 -> coverage %.3f, set size %.3f" %
          (coverage(sets_m, y[sp["test"]]), set_size(sets_m)))
    print(" group coverages:", group_coverages(sets_m, y[sp["test"]], ds.a[sp["test"]]))
