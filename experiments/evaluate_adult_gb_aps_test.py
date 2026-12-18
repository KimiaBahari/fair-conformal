from pathlib import Path

import numpy as np

from src.analysis import run_front_test
from src.moo import load_result


RESULTS = Path("results_splitfix")
SEEDS = (1, 2, 3)

rows = []

for seed in SEEDS:
    path = RESULTS / f"adult_gb_aps_seed{seed}_pop20_gen15.pkl"
    if not path.exists():
        raise FileNotFoundError(path)

    run = load_result(path)

    # Select using validation fairness only; do not select by test results.
    idx = int(np.argmin(run.F[:, 1]))
    test_f1, test_f2, test_coverage = run_front_test(
        "adult", run, alpha=0.10, score="aps"
    )

    row = {
        "seed": seed,
        "f1_val": float(run.F[idx, 0]),
        "f2_val": float(run.F[idx, 1]),
        "f1_test": float(test_f1[idx]),
        "f2_test": float(test_f2[idx]),
        "coverage_test": float(test_coverage[idx]),
    }
    rows.append(row)
    print(
        f"seed={seed}: "
        f"f1_val={row['f1_val']:.4f}, f2_val={row['f2_val']:.4f}%, "
        f"f1_test={row['f1_test']:.4f}, f2_test={row['f2_test']:.4f}%, "
        f"coverage_test={row['coverage_test']:.4f}"
    )

print("\nMean (std) across seeds:")
for key in ("f1_val", "f2_val", "f1_test", "f2_test", "coverage_test"):
    values = np.array([row[key] for row in rows], dtype=float)
    print(f"{key}: {values.mean():.4f} ({values.std(ddof=1):.4f})")
    