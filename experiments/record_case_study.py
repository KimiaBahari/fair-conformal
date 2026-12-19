"""Run and save both corrected-split Adult/tree case-study variants."""
from __future__ import annotations

import argparse
import contextlib
import io
from pathlib import Path

from src.case_study import table8


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results-dir", type=Path, default=Path("results_splitfix"))
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    output = args.output or args.results_dir / "case_study_adult_tree.txt"
    output.parent.mkdir(parents=True, exist_ok=True)

    parts = [
        "Adult decision-tree case study (corrected split)",
        "Selection: minimum validation f2 per seed; test is used only for final evaluation.",
        "Standard-budget selection is constrained by the standard baseline's validation f1.",
        "No-budget selection imposes no f1 constraint.",
        "Reported group summaries are means across the five available seeds.",
    ]
    for budget in ("standard", "none"):
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            means, per_seed = table8(
                dataset="adult", classifier="tree", pop=20, gen=15,
                seeds=range(1, 6), alpha=0.10, budget=budget,
                results_dir=args.results_dir, return_seeds=True,
            )
        parts.extend([
            "",
            f"{'=' * 78}",
            f"BUDGET: {budget}",
            f"{'=' * 78}",
            "Per-seed selected solution diagnostics:",
            per_seed.to_string(index=False, float_format=lambda value: f"{value:.6f}"),
            "",
            "Per-group metrics (mean across seeds; validation and test):",
            means.round(6).to_string(),
        ])
    output.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"Saved both variants to {output}")


if __name__ == "__main__":
    main()
