"""
Underlying models + the hyperparameter search space (paper Table 2).

One "individual" of NSGA-II is a vector of genes in [0, 1]^d.  `decode()`
turns it into real scikit-learn hyperparameters; `make_model()` builds the
estimator; `tree_caps()` computes the data-dependent upper bounds of
max_depth / max_leaf_nodes (paper Sec. 4.2).

Three classifiers: logit (elastic-net logistic regression), tree, rf.
Random forest caps come from an unlimited ensemble of 300 trees (Sec. 4.2).
"""
from __future__ import annotations

import warnings

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

# ---------------------------------------------------------------------------
# Gene specification: the search space of Table 2, all encoded in [0, 1]^d
#   kind = "lin"    -> lo + x * (hi - lo)
#          "log"    -> 10 ** (log10(lo) + x * (log10(hi) - log10(lo)))
#          "int"    -> round of "lin", clipped
#          "choice" -> 0 if x < 0.5 else 1
# ---------------------------------------------------------------------------
def space_spec(classifier: str, n_train: int, caps: dict):
    """Return an ordered list of (name, kind, lo, hi) describing the genes."""
    if classifier == "logit":
        return [
            ("max_iter", "int", 20, 200),                 # notes: paper [20, 200]
            ("tol", "log", 1e-3, 0.1),                    # paper [1e-3, 0.1]
            ("C", "log", 1e-2, 1e5),                      # paper [1e-2, 1e5] (log-scaled: our choice)
            ("l1_ratio", "lin", 0.0, 1.0),                # paper [0, 1]
        ]
    if classifier == "tree":
        return [
            ("criterion", "choice", 0, 1),                # 0 -> gini, 1 -> entropy
            ("max_depth", "int", 2, max(2, caps["depth"])),
            ("min_samples_split", "int", 2, max(2, int(0.1 * n_train))),
            ("max_leaf_nodes", "int", 2, max(2, caps["leaves"])),
        ]
    if classifier == "gb":
        # our extension: gradient boosting (histogram-based, fast on big data)
        return [
            ("learning_rate", "log", 0.01, 0.5),
            ("max_iter", "int", 20, 300),
            ("max_leaf_nodes", "int", 4, 64),
            ("max_depth", "int", 2, 12),
            ("min_samples_leaf", "int", 10, 200),
            ("l2_regularization", "lin", 0.0, 10.0),
        ]
    if classifier == "rf":
        return [
            ("n_estimators", "int", 10, 300),
            ("max_features", "lin", 0.1, 1.0),
            ("max_samples", "lin", 0.1, 1.0),
            ("criterion", "choice", 0, 1),
            ("max_depth", "int", 2, max(2, caps["rf_depth"])),
            ("min_samples_split", "int", 2, max(2, int(0.1 * n_train))),
            ("max_leaf_nodes", "int", 2, max(2, caps["rf_leaves"])),
        ]
    raise ValueError(f"unknown classifier '{classifier}'")


def n_genes(classifier: str) -> int:
    return {"logit": 4, "tree": 4, "rf": 7, "gb": 6}[classifier]


# ---------------------------------------------------------------------------
# Caps for the tree-based models (paper Sec. 4.2)
# ---------------------------------------------------------------------------
def tree_caps(X_prop: np.ndarray, y_prop: np.ndarray, seed: int = 42) -> dict:
    """Upper bounds of (max_depth, max_leaf_nodes) for tree and rf.

    1) fit an unlimited single tree  -> its actual depth / leaves
    2) fit an unlimited forest of 300 trees -> average depth / leaves
    """
    t = DecisionTreeClassifier(random_state=seed).fit(X_prop, y_prop)
    caps = {"depth": int(t.get_depth()), "leaves": int(t.get_n_leaves())}

    rf = RandomForestClassifier(n_estimators=300, random_state=seed,
                                n_jobs=-1).fit(X_prop, y_prop)
    depths = [est.get_depth() for est in rf.estimators_]
    leaves = [est.get_n_leaves() for est in rf.estimators_]
    caps["rf_depth"] = int(round(float(np.mean(depths))))
    caps["rf_leaves"] = int(round(float(np.mean(leaves))))
    return caps


# ---------------------------------------------------------------------------
# Decoding genes -> real hyperparameters
# ---------------------------------------------------------------------------
def _decode_one(kind: str, lo: float, hi: float, x: float):
    x = float(np.clip(x, 0.0, 1.0))
    if kind == "choice":
        return int(x >= 0.5)
    if kind == "log":
        return float(10.0 ** (np.log10(lo) + x * (np.log10(hi) - np.log10(lo))))
    val = lo + x * (hi - lo)
    if kind == "int":
        return int(np.clip(round(val), lo, hi))
    return float(val)


def decode(classifier: str, genes, n_train: int, caps: dict) -> dict:
    """Map a gene vector (len d, values in [0,1]) to real hyperparameters."""
    spec = space_spec(classifier, n_train, caps)
    if len(genes) != len(spec):
        raise ValueError(f"{classifier} expects {len(spec)} genes, got {len(genes)}")
    hp = {}
    for (name, kind, lo, hi), x in zip(spec, genes):
        hp[name] = _decode_one(kind, lo, hi, x)
    if "criterion" in hp:
        hp["criterion"] = "gini" if hp["criterion"] == 0 else "entropy"
    return hp


# ---------------------------------------------------------------------------
# Building the estimator
# ---------------------------------------------------------------------------
def make_model(classifier: str, hp: dict, seed: int = 42):
    """Build an (unfitted) scikit-learn estimator from decoded hyperparameters."""
    if classifier == "logit":
        kw = dict(C=hp["C"], tol=hp["tol"], max_iter=int(hp["max_iter"]),
                  l1_ratio=hp["l1_ratio"], solver="saga", random_state=seed)
        try:                                    # scikit-learn <= 1.6 style
            return LogisticRegression(penalty="elasticnet", **kw)
        except (TypeError, ValueError):         # newer sk-learn: l1_ratio alone
            return LogisticRegression(**kw)

    if classifier == "tree":
        return DecisionTreeClassifier(
            criterion=hp["criterion"], max_depth=hp["max_depth"],
            min_samples_split=hp["min_samples_split"],
            max_leaf_nodes=hp["max_leaf_nodes"], random_state=seed)

    if classifier == "gb":
        from sklearn.ensemble import HistGradientBoostingClassifier
        return HistGradientBoostingClassifier(
            learning_rate=hp["learning_rate"], max_iter=int(hp["max_iter"]),
            max_leaf_nodes=int(hp["max_leaf_nodes"]), max_depth=int(hp["max_depth"]),
            min_samples_leaf=int(hp["min_samples_leaf"]),
            l2_regularization=hp["l2_regularization"], random_state=seed)

    if classifier == "rf":
        return RandomForestClassifier(
            n_estimators=int(hp["n_estimators"]),
            max_features=hp["max_features"], max_samples=hp["max_samples"],
            criterion=hp["criterion"], max_depth=hp["max_depth"],
            min_samples_split=hp["min_samples_split"],
            max_leaf_nodes=hp["max_leaf_nodes"],
            random_state=seed, n_jobs=-1)

    raise ValueError(f"unknown classifier '{classifier}'")


def fit_model(model, X: np.ndarray, y: np.ndarray):
    """Fit, silencing LogisticRegression's saga convergence chatter."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model.fit(X, y)
    return model


# ---------------------------------------------------------------------------
# Quick self-test:  python src/models.py
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    import time
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

    from src.data import load, split_indices
    from src.conformal import standard_cp, coverage, set_size, fairness_gap

    ds = load("compas")
    sp = split_indices(ds.y, ds.a, seed=42)
    X, y = ds.X.to_numpy(), ds.y

    Xp, yp = X[sp["prop"]], y[sp["prop"]]
    caps = tree_caps(Xp, yp, seed=42)
    print("tree caps (compas):", caps)

    rng = np.random.default_rng(0)
    for clf in ("logit", "tree", "rf", "gb"):
        d = n_genes(clf)
        print(f"\n=== {clf} ({d} genes) — space on compas (n_train={len(yp)}) ===")
        for (nm, kind, lo, hi) in space_spec(clf, len(yp), caps):
            print(f"   {nm:18s} {kind:6s} [{lo}, {hi}]")

        for trial in range(2):
            genes = rng.random(d)
            hp = decode(clf, genes, len(yp), caps)
            t0 = time.time()
            model = fit_model(make_model(clf, hp), Xp, yp)
            dt = time.time() - t0
            pc, pv = model.predict_proba(X[sp["cal"]]), model.predict_proba(X[sp["val"]])
            sets = standard_cp(pc, y[sp["cal"]], pv, alpha=0.10)
            print(f"   trial {trial}: fit {dt:5.2f}s  f1={set_size(sets):.3f} "
                  f"f2={fairness_gap(sets, y[sp['val']], ds.a[sp['val']], ds.priv):.2f}%  "
                  f"cov={coverage(sets, y[sp['val']]):.3f}")
            print("      hp:", {k: (round(v, 4) if isinstance(v, float) else v)
                                for k, v in hp.items()})
