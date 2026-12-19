"""Unit tests for split-conformal scores, quantiles, and randomized APS."""
import numpy as np

from src.conformal import (
    aps_scores,
    conformal_quantile,
    coverage,
    standard_cp,
)


def test_conformal_quantile_uses_finite_sample_correction():
    # n=4, alpha=.2 -> ceil((4+1)*.8)=4th order statistic.
    assert conformal_quantile(np.array([0.4, 0.1, 0.3, 0.2]), 0.2) == 0.4


def test_conformal_quantile_returns_infinity_when_rank_exceeds_calibration_size():
    # n=4, alpha=.1 -> ceil(5*.9)=5, so the full label set is returned.
    assert np.isinf(conformal_quantile(np.array([0.4, 0.1, 0.3, 0.2]), 0.1))


def test_standard_cp_includes_labels_with_scores_below_threshold():
    p_cal = np.array([[0.9, 0.1], [0.8, 0.2], [0.2, 0.8], [0.1, 0.9]])
    y_cal = np.array([0, 0, 1, 1])
    p_eval = np.array([[0.9, 0.1], [0.8, 0.2]])
    sets = standard_cp(p_cal, y_cal, p_eval, alpha=0.25)
    assert sets.shape == (2, 2)
    assert sets.dtype == bool
    assert sets[0, 0]
    assert sets[1].any()


def test_randomized_aps_has_approximately_nominal_marginal_coverage():
    rng = np.random.default_rng(2026)
    n_cal, n_eval, n_classes = 2500, 5000, 3
    p_cal = rng.dirichlet(np.array([0.8, 1.3, 2.0]), size=n_cal)
    p_eval = rng.dirichlet(np.array([0.8, 1.3, 2.0]), size=n_eval)
    y_cal = np.array([rng.choice(n_classes, p=p) for p in p_cal])
    y_eval = np.array([rng.choice(n_classes, p=p) for p in p_eval])
    alpha = 0.1

    cal_rng = np.random.default_rng(17)
    eval_rng = np.random.default_rng(18)
    s_cal = aps_scores(p_cal, cal_rng)
    true_cal = s_cal[np.arange(n_cal), y_cal]
    q = conformal_quantile(true_cal, alpha)
    sets = aps_scores(p_eval, eval_rng) <= q
    empirical = coverage(sets, y_eval)

    assert abs(empirical - (1 - alpha)) < 0.035, empirical
