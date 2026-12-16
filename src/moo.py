"""
Multi-objective optimization with NSGA-II (pymoo) -- the "coach".

Problem (paper Sec. 3.1):
    minimise  F(x) = (f1(x), f2(x))
        f1 = mean prediction-set size on the validation set          (Eq. 12)
        f2 = 100 * mean |cov_priv - cov_group|, %                    (Eq. 13)
    subject to   f1 < K - 1e-3   (discard "full-set" predictors:
                 they give perfect equalized coverage and are useless)

One evaluation = decode genes -> fit model on proper-train -> calibrate on
cal (STANDARD split CP, not Mondrian) -> evaluate sets on validation.

NSGA-II settings (paper Sec. 4.2): pop_size=50, SBX pc=0.9 (eta = pymoo
default 15, not reported in paper), polynomial mutation eta=5,
max 200 generations, stop early if neither objective improved for 10 gens.
"""
from __future__ import annotations

import pickle
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.callback import Callback
from pymoo.core.problem import ElementwiseProblem
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.optimize import minimize
from pymoo.termination.max_gen import MaximumGenerationTermination

from src.conformal import (standard_cp, aps_cp, set_size, fairness_gap, coverage)
from src.data import load, split_indices
from src.models import (decode, fit_model, make_model, n_genes, space_spec,
                        tree_caps)


# ---------------------------------------------------------------------------
# Problem definition
# ---------------------------------------------------------------------------
class FairCPProblem(ElementwiseProblem):
    def __init__(self, classifier: str, data: dict, caps: dict, alpha: float = 0.10,
                 score: str = "hinge"):
        self.classifier = classifier
        self.d = data                       # dict with X_prop, y_prop, X_cal, ...
        self.caps = caps
        self.alpha = alpha
        self.score = score                  # "hinge" (paper) or "aps" (our extension)
        self.K = int(len(np.unique(data["y_prop"])))
        self.n_train = len(data["y_prop"])
        super().__init__(n_var=n_genes(classifier), n_obj=2, n_ieq_constr=1,
                         xl=0.0, xu=1.0)
        self.evaluations = 0                # bookkeeping

    def _evaluate(self, x, out, *args, **kwargs):
        d = self.d
        self.evaluations += 1
        hp = decode(self.classifier, x, self.n_train, self.caps)
        model = fit_model(make_model(self.classifier, hp), d["X_prop"], d["y_prop"])

        proba_cal = model.predict_proba(d["X_cal"])
        proba_val = model.predict_proba(d["X_val"])
        if self.score == "aps":
            sets = aps_cp(proba_cal, d["y_cal"], proba_val, self.alpha, seed=7)
        else:
            sets = standard_cp(proba_cal, d["y_cal"], proba_val, self.alpha)

        f1 = set_size(sets)
        f2 = fairness_gap(sets, d["y_val"], d["a_val"], d["priv"])
        out["F"] = [f1, f2]
        out["G"] = [f1 - (self.K - 1e-3)]   # infeasible if the set is always full
        # stash for post-hoc analysis
        out["hyperparameters"] = hp
        out["cov_val"] = coverage(sets, d["y_val"])


# ---------------------------------------------------------------------------
# Early stopping: stop when neither objective improved (on average) for
# `patience` generations -- the paper's criterion (Sec. 4.2).
# ---------------------------------------------------------------------------
class PatienceStopping(Callback):
    def __init__(self, patience: int = 10):
        super().__init__()
        self.patience = patience
        self.best_f1 = np.inf
        self.best_f2 = np.inf
        self.counter = 0

    def notify(self, algorithm):
        F = algorithm.pop.get("F")
        if F is None or len(F) == 0:
            return
        f1 = float(np.nanmin(F[:, 0]))
        f2 = float(np.nanmin(F[:, 1]))
        improved = (f1 < self.best_f1 - 1e-6) or (f2 < self.best_f2 - 1e-6)
        if improved:
            self.best_f1, self.best_f2 = min(f1, self.best_f1), min(f2, self.best_f2)
            self.counter = 0
        else:
            self.counter += 1
        if self.counter >= self.patience:
            algorithm.termination.force_termination = True


# ---------------------------------------------------------------------------
# Data preparation (what the problem needs)
# ---------------------------------------------------------------------------
def prepare(dataset: str, seed: int = 42) -> tuple[dict, dict]:
    ds = load(dataset)
    sp = split_indices(ds.y, ds.a, seed=seed)
    X = ds.X.to_numpy()
    data = dict(
        X_prop=X[sp["prop"]], y_prop=ds.y[sp["prop"]],
        X_cal=X[sp["cal"]], y_cal=ds.y[sp["cal"]],
        X_val=X[sp["val"]], y_val=ds.y[sp["val"]], a_val=ds.a[sp["val"]],
        X_test=X[sp["test"]], y_test=ds.y[sp["test"]], a_test=ds.a[sp["test"]],
        priv=ds.priv,
    )
    caps = tree_caps(data["X_prop"], data["y_prop"], seed=seed)
    return data, caps


# ---------------------------------------------------------------------------
# Run one NSGA-II and save the Pareto front
# ---------------------------------------------------------------------------
@dataclass
class RunResult:
    classifier: str
    dataset: str
    seed: int
    X: np.ndarray          # (m, d) genes of the final Pareto set
    F: np.ndarray          # (m, 2) objectives (f1, f2)
    hp: list               # list of dicts, decoded hyperparameters
    n_gen: int
    n_eval: int
    wall_time: float


def run_nsga2(classifier: str, dataset: str, seed: int = 42,
              pop_size: int = 50, max_gen: int = 200, patience: int = 10,
              alpha: float = 0.10, save_dir: str | Path = "results",
              verbose: bool = True, score: str = "hinge") -> RunResult:
    data, caps = prepare(dataset, seed=seed)
    problem = FairCPProblem(classifier, data, caps, alpha=alpha, score=score)

    algorithm = NSGA2(pop_size=pop_size,
                      crossover=SBX(prob=0.9, eta=15),
                      mutation=PM(eta=5))

    t0 = time.time()
    res = minimize(problem, algorithm,
                   termination=MaximumGenerationTermination(max_gen),
                   callback=PatienceStopping(patience=patience),
                   seed=seed, verbose=verbose)
    dt = time.time() - t0

    # non-dominated solutions that satisfy the feasibility constraint
    F, Xp = res.F, res.X
    feas = res.G[:, 0] <= 0 if res.G is not None else np.ones(len(F), bool)
    F, Xp = F[feas], Xp[feas]
    order = np.argsort(F[:, 0])
    F, Xp = F[order], Xp[order]

    hp = [decode(classifier, x, problem.n_train, caps) for x in Xp]
    rr = RunResult(classifier=classifier, dataset=dataset, seed=seed,
                   X=np.asarray(Xp), F=np.asarray(F), hp=hp,
                   n_gen=int(res.algorithm.n_gen), n_eval=problem.evaluations,
                   wall_time=dt)

    # persist so nothing is lost if the session dies
    save_dir = Path(save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    tag = "" if score == "hinge" else f"_{score}"      # hinge keeps old file names
    fn = save_dir / f"{dataset}_{classifier}{tag}_seed{seed}_pop{pop_size}_gen{max_gen}.pkl"
    with open(fn, "wb") as fh:
        pickle.dump(rr, fh)
    if verbose:
        print(f"[saved] {fn}")
    return rr


# ---------------------------------------------------------------------------
# Loading saved runs robustly
# ---------------------------------------------------------------------------
def load_result(path) -> RunResult:
    """Load a pickled RunResult, even if it was created by `python -m src.moo`.

    When moo.py is executed as __main__, the class is stored as
    `__main__.RunResult` in the pickle; a later script running as its own
    __main__ then cannot find it.  This unpickler redirects that name to
    `src.moo.RunResult`.
    """
    import io
    import pickle

    class _Unpickler(pickle.Unpickler):
        def find_class(self, module, name):
            if module == "__main__" and name == "RunResult":
                return RunResult
            return super().find_class(module, name)

    with open(path, "rb") as fh:
        return _Unpickler(io.BytesIO(fh.read())).load()


# ---------------------------------------------------------------------------
# CLI:  python -m src.moo compas logit --pop 20 --gen 20 --seed 1
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=["adult", "compas", "diabetes"])
    ap.add_argument("classifier", choices=["logit", "tree", "rf", "gb"])
    ap.add_argument("--pop", type=int, default=20)
    ap.add_argument("--gen", type=int, default=20)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--patience", type=int, default=10)
    ap.add_argument("--alpha", type=float, default=0.10)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--score", choices=["hinge", "aps"], default="hinge")
    a = ap.parse_args()

    rr = run_nsga2(a.classifier, a.dataset, seed=a.seed, pop_size=a.pop,
                   max_gen=a.gen, patience=a.patience, alpha=a.alpha,
                   verbose=not a.quiet, score=a.score)

    print("\n=== Pareto front (validation) ===")
    print("   f1 (set size)   f2 (gap %)")
    for f1, f2 in rr.F:
        print(f"   {f1:10.4f}     {f2:8.3f}")
    print(f"\ngenerations={rr.n_gen}  evaluations={rr.n_eval}  time={rr.wall_time:.1f}s")
    print("best efficiency point:", np.round(rr.F[0], 4), "->", rr.hp[0])
    print("fairest point:       ", np.round(rr.F[-1], 4), "->", rr.hp[-1])
