"""Fill missing corrected-split default-HP baseline CSVs without touching old results.

Default scope completes the 6-cell dataset x classifier baseline matrix for
Adult/COMPAS and logit/tree/GB. Existing seed CSVs are skipped.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from src.baselines import evaluate_baselines

DEFAULT_CELLS = [(d, c) for d in ("adult", "compas") for c in ("logit", "tree", "gb")]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-dir", type=Path, default=Path("results_splitfix"))
    parser.add_argument("--seeds", type=int, default=5)
    args = parser.parse_args()
    baseline_dir = args.results_dir / "baselines"
    baseline_dir.mkdir(parents=True, exist_ok=True)

    for dataset, classifier in DEFAULT_CELLS:
        for seed in range(1, args.seeds + 1):
            output = baseline_dir / f"{dataset}_{classifier}_seed{seed}.csv"
            if output.exists():
                print(f"skip {output}")
                continue
            evaluate_baselines(dataset, classifier, seed=seed, alpha=0.10,
                               save_dir=args.results_dir)
            print(f"wrote {output}")


if __name__ == "__main__":
    main()
