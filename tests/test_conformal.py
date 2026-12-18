import numpy as np

from src.conformal import aps_cp, aps_scores, conformal_quantile, coverage


def test_conformal_quantile_uses_finite_sample_correction():
    scores = np.array([0.4, 0.1, 0.3])

    # ceil((n + 1) * (1 - alpha)) = ceil(4 * 0.75) = 3
    assert conformal_quantile(scores, alpha=0.25) == 0.4


def test_conformal_quantile_returns_infinity_when_no_finite_threshold_exists():
    scores = np.array([0.1, 0.2, 0.3])

    # ceil((n + 1) * (1 - alpha)) > n
    assert np.isinf(conformal_quantile(scores, alpha=0.1))


def test_aps_scores_follow_probability_ranking():
    proba = np.array([
        [0.7, 0.2, 0.1],
        [0.1, 0.6, 0.3],
    ])

    scores = aps_scores(proba)

    # For each row, APS scores increase along the probability ranking.
    assert scores[0, 0] < scores[0, 1] < scores[0, 2]
    assert scores[1, 1] < scores[1, 2] < scores[1, 0]


def test_randomized_aps_has_approximately_nominal_marginal_coverage():
    rng = np.random.default_rng(2026)
    n_cal, n_eval = 4000, 5000

    # A fixed, correctly specified class-probability distribution.
    proba_cal = np.tile([0.65, 0.35], (n_cal, 1))
    proba_eval = np.tile([0.65, 0.35], (n_eval, 1))
    y_cal = rng.choice(2, size=n_cal, p=[0.65, 0.35])
    y_eval = rng.choice(2, size=n_eval, p=[0.65, 0.35])

    pred_sets = aps_cp(
        proba_cal, y_cal, proba_eval, alpha=0.10, seed=17
    )
    empirical_coverage = coverage(pred_sets, y_eval)

    # Sampling variation is expected; this is a broad sanity-check tolerance.
    assert abs(empirical_coverage - 0.90) < 0.03
    