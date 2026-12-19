"""
Stage-1 experiment driver: NSGA-II on one dataset, several seeds.

Development settings (fast):
    python -m experiments.run_compas compas tree   --pop 20 --gen 15 --seeds 5
Full paper settings (slow — plan a long run):
    python -m experiments.run_compas compas logit  --pop 50 --gen 200 --seeds 10

Every finished run is pickled to results/ (see src.moo.run_nsga2); runs whose
pickle already exists are skipped, so the driver is resumable.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd
from joblib import Parallel, delayed

from src.moo import run_nsga2

RESULTS = Path("results")


def _fname(dataset, classifier, seed, pop, gen, score, results_dir=RESULTS):
    tag = "" if score == "hinge" else f"_{score}"
    return Path(results_dir) / f"{dataset}_{classifier}{tag}_seed{seed}_pop{pop}_gen{gen}.pkl"


def _one(classifier, dataset, seed, pop, gen, alpha, score="hinge", results_dir=RESULTS):
    fn = _fname(dataset, classifier, seed, pop, gen, score, results_dir)
    if fn.exists():
        return dict(seed=seed, status="skipped", n_gen=None, time=0.0,
                    n_front=None)
    rr = run_nsga2(classifier, dataset, seed=seed, pop_size=pop, max_gen=gen,
                   alpha=alpha, save_dir=results_dir, verbose=False, score=score)
    return dict(seed=seed, status="done", n_gen=rr.n_gen, time=rr.wall_time,
                n_front=len(rr.F))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=["adult", "compas", "diabetes"])
    ap.add_argument("classifier", choices=["logit", "tree", "rf", "gb"])
    ap.add_argument("--pop", type=int, default=20)
    ap.add_argument("--gen", type=int, default=15)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--start-seed", type=int, default=1)
    ap.add_argument("--alpha", type=float, default=0.10)
    ap.add_argument("--n-jobs", type=int, default=-1)
    ap.add_argument("--sequential", action="store_true")
    ap.add_argument("--score", choices=["hinge", "aps"], default="hinge")
    ap.add_argument("--results-dir", type=Path, default=RESULTS)
    a = ap.parse_args()

    seeds = list(range(a.start_seed, a.start_seed + a.seeds))
    t0 = time.time()
    print(f"NSGA-II | dataset={a.dataset} classifier={a.classifier} "
          f"pop={a.pop} gen={a.gen} seeds={seeds} score={a.score}")

    if a.sequential or a.n_jobs == 1:
        out = [_one(a.classifier, a.dataset, s, a.pop, a.gen, a.alpha, a.score, a.results_dir)
               for s in seeds]
    else:
        out = Parallel(n_jobs=a.n_jobs)(
            delayed(_one)(a.classifier, a.dataset, s, a.pop, a.gen, a.alpha, a.score, a.results_dir)
            for s in seeds)

    df = pd.DataFrame(out)
    print(df.to_string(index=False))
    print(f"\nTOTAL: {time.time() - t0:.1f}s")

    # a peek at the fronts
    print("\n--- Pareto fronts (validation) ---")
    for s in seeds:
        fn = _fname(a.dataset, a.classifier, s, a.pop, a.gen, a.score, a.results_dir)
        if not fn.exists():
            continue
        from src.moo import load_result          # robust to __main__-pickles
        rr = load_result(fn)
        print(f"seed {s}: {len(rr.F)} solutions | "
              f"f1 in [{rr.F[:,0].min():.3f}, {rr.F[:,0].max():.3f}] | "
              f"f2 in [{rr.F[:,1].min():.2f}, {rr.F[:,1].max():.2f}]")


if __name__ == "__main__":
    main()
