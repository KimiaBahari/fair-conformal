# Fair Prediction Sets through Multi-Objective Hyperparameter Optimization

**Project type:** limited reproduction and extensions of García-Galindo, López-De-Castro, and Armañanzas (2025), *Machine Learning*, 114, Article 27. [Article DOI](https://doi.org/10.1007/s10994-024-06721-w) · [Authors’ code](https://github.com/digital-medicine-research-group-UNAV/fairsets-moho)

## Project overview

The project combines split conformal prediction with NSGA-II to search for classifiers balancing two objectives:

| Objective | Definition | Direction |
|---|---|---|
| `f1` | Mean prediction-set size | Minimize |
| `f2` | Mean coverage gap between the privileged group and other group(s), in percentage points | Minimize |

The output is a Pareto front: a set of non-dominated efficiency–fairness trade-offs. Standard conformal coverage is marginal; minimizing `f2` does not itself guarantee conditional coverage or exact group parity.

**Extensions:** randomized Adaptive Prediction Sets (APS) and `HistGradientBoostingClassifier` (GB). The full restricted `2×3` matrix `{hinge, APS} × {logit, tree, GB}` was run on Adult and COMPAS. Diabetes was additionally run for one cell only: tree/hinge, 3 seeds.

## Results at a glance

All primary results below use the corrected `40/10/25/25` split (proper-train / calibration / validation / test), `α=0.10`. Results from the earlier incorrect split in `results/` are retained only for audit and are not combined with `results_splitfix/`.

### Validation hypervolume

Mean HV across available seeds; seed counts are in parentheses. Higher HV describes more dominated objective space under the chosen normalization; it is not by itself evidence that one front dominates another.

| Dataset | Logit hinge | Logit APS | Tree hinge | Tree APS | GB hinge | GB APS |
|---|---:|---:|---:|---:|---:|---:|
| COMPAS | 0.8395 (10) | 0.7108 (5) | 0.9242 (10) | 0.8012 (5) | 0.9948 (5) | 0.8196 (5) |
| Adult | 0.6871 (10) | 0.5902 (5) | 0.9423 (10) | 0.9259 (5) | 0.6141 (3) | 1.0026 (3) |

### Standard conformal baselines on test

Mean metrics over 5 seeds; `f2` is in percentage points. Full standard and Mondrian summaries for validation and test are in [`results_splitfix/baseline_summary.csv`](results_splitfix/baseline_summary.csv).

| Dataset / classifier | Mean set size (`f1`) | Coverage | Coverage gap (`f2`, %) |
|---|---:|---:|---:|
| Adult / logit | 1.9845 | 0.8981 | 2.8141 |
| Adult / tree | 1.6549 | 0.9019 | 1.5167 |
| Adult / GB | 1.5079 | 0.9008 | 2.2186 |
| COMPAS / logit | 1.5422 | 0.8984 | 3.1580 |
| COMPAS / tree | 1.9401 | 0.9783 | 0.3377 |
| COMPAS / GB | 1.5861 | 0.9012 | 1.6894 |

The COMPAS/tree baseline has mean set size `1.9401` out of 2 possible labels: its high coverage (`0.9783`) is obtained with an almost-full prediction set and should not be read as evidence of a more useful predictor.

### Additional evaluation

- **Adult/GB/APS, 3 matched seeds:** choosing the minimum-validation-`f2` point per seed gave test `f2=0.4202` (SD `0.2153`), coverage `0.9019` (SD `0.0015`), and set size `1.6532` (SD `0.0107`). The matched standard GB baseline had `f2=2.1877`, coverage `0.8972`, and set size `1.4982`. Thus the observed gap was lower with about a `10.3%` increase in set size. Validation `f2` was near zero (`0.0029` mean) while test `f2` was `0.4202`; this is a warning about validation-selected performance, not proof of overfitting. Details: [`adult_gb_aps_front_test.txt`](results_splitfix/adult_gb_aps_front_test.txt).
- **Adult/tree case study:** the standard-budget and no-budget variants are both reported and saved, with per-seed selection details, in [`case_study_adult_tree.txt`](results_splitfix/case_study_adult_tree.txt). The standard-budget test results (Male/Female/Overall) are coverage/set size `0.899/1.709`, `0.909/1.534`, and `0.902/1.651`. The no-budget results are `0.903/1.739`, `0.908/1.561`, and `0.905/1.681`.
- **Diabetes/tree/hinge, 3 seeds:** selecting the minimum-validation-`f2` point per seed gave mean test coverage `0.9041` (SD `0.0063`), mean set size `2.0980` (SD `0.0253`), and test `f2=1.1730` percentage points (SD `0.2924`). This is one additional cell, not a full Diabetes matrix.
- **COMPAS, larger NSGA-II cap, seed 1:** tree and logit were run with `pop=50`, `gen=200` as the maximum cap. The patience rule stopped them at generations 15 and 25, respectively. Under shared within-classifier normalization, validation HV changed from `1.0619` to `1.0942` for tree and from `0.5675` to `0.6217` for logit, compared with `pop=20`, `gen=15`. These single-seed comparisons are exploratory. See [`extended_runs_summary.txt`](results_splitfix/extended_runs_summary.txt).

### Exploratory statistical tests

Tests are unadjusted for multiple comparisons and are not confirmatory. Exact two-sided Wilcoxon with 5 nonzero paired differences has minimum attainable `p=0.0625`; therefore the COMPAS values at `0.0625` are at the resolution limit of that small sample. Friedman `p=0.0498` for Adult/APS is fragile with only 3 complete seeds.

| Test | Comparison | Shared seeds | p-value(s) |
|---|---|---:|---:|
| Wilcoxon | COMPAS logit/tree/GB: hinge vs APS | 5 each | 0.0625 each |
| Wilcoxon | Adult logit/tree/GB: hinge vs APS | 5 / 5 / 3 | 0.0625 / 0.625 / 0.25 |
| Friedman | COMPAS hinge / APS across classifiers | 5 / 5 | 0.0743 / 0.0224 |
| Friedman | Adult hinge / APS across classifiers | 3 / 3 | 0.2636 / 0.0498 |

## Reproducibility and tests

The cleaned author-provided CSVs are in `data/raw/`. `python -m src.data` loads them and downloads a missing CSV if necessary. No additional data download is needed when these files are present. Preprocessing from the original raw sources was not independently reconstructed.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate.bat | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pytest -q                         # 7 tests: split protocol + conformal/APS checks
```

To reproduce or regenerate the saved corrected-split summaries without using the legacy `results/` folder:

```bash
python -m experiments.run_missing_baselines --results-dir results_splitfix --seeds 5
python -m experiments.summarize_baselines --results-dir results_splitfix
python -m experiments.record_case_study --results-dir results_splitfix
python -m experiments.evaluate_adult_gb_aps_test --results-dir results_splitfix
python -m src.hypervolume --dataset compas --pop 20 --gen 15 --seeds 10 --results-dir results_splitfix
python -m src.hypervolume --dataset adult  --pop 20 --gen 15 --seeds 10 --results-dir results_splitfix
python -m experiments.summarize_extended_runs
python -m experiments.refresh_corrected_summary
```

NSGA-II runs are resumable. For any new corrected-split run, pass `--results-dir results_splitfix`; do not mix these outputs with old `results/` files. The two additional COMPAS runs and the Diabetes cell can be run as follows:

```bash
python -m experiments.run_compas compas tree  --pop 50 --gen 200 --seeds 1 --results-dir results_splitfix
python -m experiments.run_compas compas logit --pop 50 --gen 200 --seeds 1 --results-dir results_splitfix
python -m experiments.run_compas diabetes tree --pop 20 --gen 15  --seeds 3 --results-dir results_splitfix
```

Rebuild the public-facing deliverables only after results are finalized:

```bash
python report/build_report.py
python slides/build_slides.py
```

## Repository layout

- `src/` — data, conformal prediction, models, NSGA-II, analysis and summary code.
- `experiments/` — experiment drivers and corrected-split output generators.
- `tests/` — split, conformal-quantile and randomized-APS tests.
- `report/` — Persian report source and DOCX deliverable.
- `slides/` — public presentation source and PPTX; the personal cheatsheet is excluded from the project package.
- `results_splitfix/` — corrected-split CSV/TXT summaries, figures and run pickles. Pickles are not intended for GitHub.
- `results/` — legacy outputs retained locally for audit; do not mix with `results_splitfix/`.

## Limitations

- The full `2×3` matrix is available only for Adult and COMPAS. Diabetes has only tree/hinge with 3 seeds; Nursery and Random Forest were not run.
- Most runs use `pop=20`, `gen=15`, below the paper's `50/200` setting. The two COMPAS runs used that larger cap but stopped early and are single-seed.
- Seed counts vary from 3 to 10; the statistical tests are small-sample, exploratory, and unadjusted.
- `pymoo` is used instead of the authors' custom NSGA-II implementation.
- The project implementation does not scale features for logistic regression. Whether this exactly matches the authors' pipeline has not been verified.
- Marginal conformal coverage does not establish conditional coverage or group parity; HV alone does not establish dominance.

## License

The project's original code and documentation are under the MIT License (`LICENSE`). Third-party materials retain their own terms; the bundled Vazirmatn font is under SIL OFL (`slides/fonts/OFL.txt`), and the cleaned datasets remain subject to the paper authors' terms.

## References

1. García-Galindo, A., López-De-Castro, M., & Armañanzas, R. (2025). *Fair prediction sets through multi-objective hyperparameter optimization*. Machine Learning, 114, Article 27. [https://doi.org/10.1007/s10994-024-06721-w](https://doi.org/10.1007/s10994-024-06721-w)
2. Romano, Y., Sesia, M., & Candès, E. J. (2020). *Classification with valid and adaptive coverage*. NeurIPS.
3. Vovk, V., Gammerman, A., & Shafer, G. (2005). *Algorithmic Learning in a Random World*. Springer.
4. Deb, K., Pratap, A., Agarwal, S., & Meyarivan, T. (2002). A fast and elitist multiobjective genetic algorithm: NSGA-II. *IEEE Transactions on Evolutionary Computation*, 6(2), 182–197.
