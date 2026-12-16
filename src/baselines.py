"""
Baseline conformal predictors with scikit-learn's DEFAULT hyperparameters.

Paper Sec. 4.2: "hyperparameter configurations were left as default values as
implemented in scikit-learn, except for the maximum depth of the tree-based
classifiers, which was set to 10."

For every (dataset, classifier, seed) we build two baselines:
  * standard split CP   -> marginal coverage
  * Mondrian split CP   -> one threshold per sensitive group ("equalized coverage")
and evaluate both on the validation and test splits (f1, f2, marginal coverage).

Run:  python -m src.baselines compas logit --seed 1
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

from src.conformal import (standard_cp, mondrian_cp, set_size, fairness_gap,
                           coverage)
from src.data import load, split_indices
from src.models import fit_model


def default_model(classifier: str, seed: int = 42):
    """scikit-learn defaults; tree-based models get max_depth=10 (paper)."""
    if classifier == "logit":
        return LogisticRegression()
    if classifier == "tree":
        return DecisionTreeClassifier(max_depth=10, random_state=seed)
    if classifier == "rf":
        return RandomForestClassifier(max_depth=10, random_state=seed, n_jobs=-1)
    if classifier == "gb":
        from sklearn.ensemble import HistGradientBoostingClassifier
        return HistGradientBoostingClassifier(random_state=seed)
    raise ValueError(classifier)


def evaluate_baselines(dataset: str, classifier: str, seed: int = 42,
                       alpha: float = 0.10, save_dir: str | Path = "results") -> pd.DataFrame:
    ds = load(dataset)
    sp = split_indices(ds.y, ds.a, seed=seed)
    X, y, a = ds.X.to_numpy(), ds.y, ds.a

    model = fit_model(default_model(classifier, seed), X[sp["prop"]], y[sp["prop"]])
    proba_cal = model.predict_proba(X[sp["cal"]])

    rows = []
    for method in ("standard", "mondrian"):
        for split in ("val", "test"):
            proba = model.predict_proba(X[sp[split]])
            if method == "standard":
                sets = standard_cp(proba_cal, y[sp["cal"]], proba, alpha)
            else:
                sets = mondrian_cp(proba_cal, y[sp["cal"]], a[sp["cal"]],
                                   proba, a[sp[split]], alpha)
            rows.append(dict(
                dataset=dataset, classifier=classifier, seed=seed, alpha=alpha,
                method=method, split=split,
                f1=set_size(sets),
                f2=fairness_gap(sets, y[sp[split]], a[sp[split]], ds.priv),
                coverage=coverage(sets, y[sp[split]]),
            ))
    df = pd.DataFrame(rows)

    out_dir = Path(save_dir) / "baselines"
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / f"{dataset}_{classifier}_seed{seed}.csv", index=False)
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=["adult", "compas", "diabetes"])
    ap.add_argument("classifier", choices=["logit", "tree", "rf", "gb"])
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--alpha", type=float, default=0.10)
    a = ap.parse_args()

    df = evaluate_baselines(a.dataset, a.classifier, seed=a.seed, alpha=a.alpha)
    print(df.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
