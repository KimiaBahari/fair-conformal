"""Refresh baseline sections in results_splitfix/summary_final.txt from corrected CSVs.

Never reads or writes the legacy results/ directory.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results_splitfix"


def main() -> None:
    summary_path = RESULTS / "summary_final.txt"
    baseline_path = RESULTS / "baseline_summary.csv"
    text = summary_path.read_text(encoding="utf-8")
    baseline = pd.read_csv(baseline_path)

    for dataset in ("compas", "adult"):
        section_start = text.index(f"# DATASET: {dataset.upper()}")
        block_start = text.index("--- baselines (default hyperparameters) ---", section_start)
        if dataset == "compas":
            block_end = text.index("# DATASET: ADULT", block_start)
        else:
            block_end = text.index("HYPERVOLUME (", block_start)
        subset = baseline[baseline.dataset == dataset]
        lines = ["--- baselines (default hyperparameters; mean (SD) over seeds) ---"]
        for classifier in ("logit", "tree", "gb"):
            for method in ("standard", "mondrian"):
                vals = subset[(subset.classifier == classifier) &
                              (subset.method == method) &
                              (subset.split == "test")]
                if vals.empty:
                    continue
                row = vals.iloc[0]
                lines.append(
                    f"  {classifier:6s} {method:9s} "
                    f"f1_test={row.f1_mean:.4f} ({row.f1_sd:.4f}) "
                    f"f2_test={row.f2_mean:.3f} ({row.f2_sd:.3f}) "
                    f"coverage_test={row.coverage_mean:.4f} ({row.coverage_sd:.4f}) "
                    f"n={int(row.n_seeds)}"
                )
        text = text[:block_start] + "\n".join(lines) + "\n\n" + text[block_end:]

    text = text.replace("HYPERVOLUME (2x4: hinge/APS x logit/tree/gb)",
                        "HYPERVOLUME (2x3: hinge/APS x logit/tree/gb)")
    summary_path.write_text(text, encoding="utf-8")
    print(f"Updated corrected-split baseline sections in {summary_path}")


if __name__ == "__main__":
    main()
