# Fair Prediction Sets through Multi-Objective Hyperparameter Optimization

Reproduction **and extension** of:

> García-Galindo, A., López-De-Castro, M., & Armañanzas, R. (2025).
> *Fair prediction sets through multi-objective hyperparameter optimization.*
> Machine Learning, 114(27). https://doi.org/10.1007/s10994-024-06721-w

Official code by the authors:
<https://github.com/digital-medicine-research-group-UNAV/fairsets-moho>

---

## What this project does

The paper combines **split conformal prediction** with **NSGA-II** (a
multi-objective evolutionary algorithm) to optimize the hyperparameters of a
classifier so that the resulting **prediction sets** balance two goals:

| objective | meaning | direction |
|---|---|---|
| `f1` | mean prediction-set size (efficiency) | minimize |
| `f2` | average coverage gap between the privileged and the other group(s), % (fairness) | minimize |

One NSGA-II "individual" is a vector of genes in `[0, 1]^d`; `decode()` maps
it to real hyperparameters (paper Table 2). One evaluation =
`decode → fit on proper-train → calibrate on calibration (standard split CP)
→ evaluate sets on validation`. The algorithm returns a **Pareto front** of
conformal predictors (a repertoire of efficiency–fairness trade-offs).

### Our extensions (beyond the paper)

1. **APS score** — the paper mentions Adaptive Prediction Sets as future work.
   We added the (randomized) APS non-conformity score alongside the hinge/LAC
   score and re-ran NSGA-II with it.
2. **Gradient boosting** — a fourth classifier (`HistGradientBoostingClassifier`)
   with its own 6-gene search space, on top of the paper's logit / tree / RF.
3. **2×3 experiment** `{hinge, APS} × {logit, tree, gb}` compared using
   validation **hypervolume**. Tests from the earlier, incorrect split are not used. Corrected-split tests are reported below as exploratory because seed counts are small.

---

## Repository layout

```
fair-conformal/
├── README.md
├── requirements.txt
├── .gitignore              # data/ and results/ are ignored (regenerated)
├── src/
│   ├── data.py             # load 3 clean datasets + paper-inspired 40/10/25/25 split, stratified
│   ├── conformal.py        # hinge scores, standard CP, Mondrian CP, APS score, metrics
│   ├── models.py           # gene space (Table 2), decode, tree caps, logit/tree/rf/gb
│   ├── moo.py              # pymoo Problem + NSGA-II runner (+ patience stopping)
│   ├── baselines.py        # default-HP standard & Mondrian CP (paper Sec. 4.2)
│   ├── analysis.py         # Table 3, Tables 4-7 (percentiles), Friedman/Nemenyi
│   ├── plots.py            # mean Pareto fronts (paper Fig. 1-5 style)
│   ├── case_study.py       # Table 8 (fairest tree on Adult, per group)
│   ├── hypervolume.py      # HV comparison (2x3) + Wilcoxon / Friedman
│   └── summary.py          # everything into results/summary_final.txt + HV barplots
├── experiments/
│   ├── run_compas.py       # multi-seed NSGA-II driver (resumable, joblib-parallel)
│   ├── evaluate_adult_gb_aps_test.py # validation-selected Adult/GB/APS points on test
│   ├── run_missing_baselines.py      # generate missing corrected-split baselines
│   └── summarize_baselines.py        # aggregate corrected-split baseline CSVs
├── tests/
│   ├── test_split.py       # split proportions, group shares, disjointness, coverage
│   └── test_conformal.py   # conformal quantile and randomized APS sanity checks
├── report/                 # Persian report source + DOCX/PDF deliverables
├── slides/                 # slide builder + PPTX (personal cheatsheet is not committed)
├── results_splitfix/       # corrected summary + HV CSVs; pickle files are ignored
└── results/                # regenerated outputs (git-ignored), including figures
```

---

## How to run

```bash
# 1) environment
python -m venv .venv
# Windows: .venv\Scripts\activate.bat   |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 2) data (downloads the 3 CSVs used in the paper's repo into data/raw/)
python -m src.data

# 3) NSGA-II runs (development settings used in this study: pop=20, gen=15)
python -m experiments.run_compas compas tree  --pop 20 --gen 15 --seeds 10
python -m experiments.run_compas compas logit --pop 20 --gen 15 --seeds 10
python -m experiments.run_compas adult  tree  --pop 20 --gen 15 --seeds 10
python -m experiments.run_compas adult  logit --pop 20 --gen 15 --seeds 10
# extensions
python -m experiments.run_compas compas gb    --pop 20 --gen 15 --seeds 5
python -m experiments.run_compas compas tree  --pop 20 --gen 15 --seeds 5  --score aps
python -m experiments.run_compas compas logit --pop 20 --gen 15 --seeds 5  --score aps
python -m experiments.run_compas compas gb    --pop 20 --gen 15 --seeds 5  --score aps
python -m experiments.run_compas adult  gb    --pop 20 --gen 15 --seeds 3
python -m experiments.run_compas adult  tree  --pop 20 --gen 15 --seeds 5  --score aps
python -m experiments.run_compas adult  logit --pop 20 --gen 15 --seeds 3  --score aps
python -m experiments.run_compas adult  gb    --pop 20 --gen 15 --seeds 3  --score aps

# 4) analysis for freshly generated runs in results/
python -m src.analysis --dataset compas --classifier logit --pop 20 --gen 15 --seeds 10
python -m src.plots    --dataset compas --pop 20 --gen 15 --seeds 10
pytest -q                         # split and conformal tests
python -m src.case_study --dataset adult --classifier tree --pop 20 --gen 15 --seeds 5 --budget standard --results-dir results_splitfix
python -m src.hypervolume --dataset compas --pop 20 --gen 15 --seeds 10 --results-dir results_splitfix
python -m src.hypervolume --dataset adult  --pop 20 --gen 15 --seeds 10 --results-dir results_splitfix
python -m src.summary --pop 20 --gen 15        # for freshly generated files in results/
```

Runs are pickled to `results/` and skipped if already present (resumable).

**Before rerunning on a machine that has older outputs:** rename the old `results/` folder to
`results_old_split_bug/` first—otherwise the resumable runner may skip old-split pickle files.
Do not delete them; keep them for audit. The corrected summary is `results_splitfix/summary_final.txt`.
Pickles are intentionally excluded from Git; the small text summary and HV CSVs are the shareable
record of the corrected run.


---

## Results and reproducibility notes (fixed split; pop=20, gen=15; α=0.10)

**Important split correction.** In the earlier version, after reserving 25% of the full dataset for test, validation was mistakenly taken as 25% of the remaining 75%—that is, 18.75% of the full dataset—instead of 25% of the full dataset. This left 56.25% for train+calibration; splitting that block 80/20 produced effective proportions of 45/11.25/18.75/25 (proper-train/calibration/validation/test). The corrected proportions are 40/10/25/25. The fix is in `src/data.py::split_indices`; `pytest -q` runs the split and conformal unit tests; the split tests check proportions, sensitive-group shares, disjointness, and full coverage. The earlier files in `results/` were generated with the wrong split, so they are not used as final results. The corrected summary and HV CSVs are in `results_splitfix/`.

**Data provenance and scope.** The cleaned CSVs in `data/raw/` are the dataset files supplied
by the paper authors' repository; data preparation was not independently reconstructed from
raw sources. Adult and COMPAS were run. Diabetes and Nursery, and random-forest experiments,
were not run. The restricted 2×3 matrix uses 10 seeds for hinge logit/tree on both datasets; for hinge GB it uses 5 seeds on COMPAS and 3 on Adult. For APS it uses 5 seeds for every COMPAS classifier, 5 seeds for Adult/logit and Adult/tree, and 3 seeds for Adult/GB. Thus the available restricted cells are covered, but this is not an exact reproduction of the paper’s 10-run protocol.

**Coverage (test set, corrected split):** at α=0.10, means include COMPAS/logit hinge 0.891,
COMPAS/tree hinge 0.895, Adult/logit hinge 0.899, and Adult/tree hinge 0.901. For COMPAS/logit,
the calibration set contains 722 observations; with only five seeds, the 0.891 estimate should
be interpreted cautiously. These corrected-split estimates are descriptive, not evidence of
exact or conditional coverage.

**Hypervolume (corrected split, validation; mean across available seeds):**

| dataset | logit hinge | logit APS | tree hinge | tree APS | gb hinge | gb APS |
|---|---:|---:|---:|---:|---:|---:|
| COMPAS | 0.840 (10) | 0.711 (5) | 0.924 (10) | 0.801 (5) | 0.995 (5) | 0.820 (5) |
| Adult | 0.687 (10) | 0.590 (5) | 0.942 (10) | 0.926 (5) | 0.614 (3) | 1.003 (3) |

Default-hyperparameter baseline metrics (standard and Mondrian conformal prediction, validation and test) are summarized by dataset, classifier, and seed count in `results_splitfix/baseline_summary.csv`. The underlying per-seed CSVs are in `results_splitfix/baselines/`; seed counts vary by experiment.

Counts in parentheses are seeds. On COMPAS, the mean HV ordering is logit < tree < gradient boosting for both scores. On Adult, tree leads with hinge and GB leads with APS by validation HV.
 For Adult/GB/APS, selecting the minimum-validation-f2 point separately in each of the three seeds gave mean validation f2=0.0029 percentage points (SD 0.0049) and mean test f2=0.4202 percentage points (SD 0.2153); mean test coverage was 0.9019 and mean test set size was 1.6532. The per-seed test evaluation is reproducible with `python -m experiments.evaluate_adult_gb_aps_test`; its output is saved in `results_splitfix/adult_gb_aps_front_test.txt`. This is a three-seed descriptive check, not evidence that the near-zero validation gap generalizes exactly to test. Given the small seed counts in APS/GB cells, treat these as descriptive, not strong statistical evidence. 
 Exploratory tests on the corrected split (unadjusted for multiple comparisons) gave Wilcoxon p-values of 0.0625 for all three COMPAS hinge-vs-APS comparisons (n=5 each), and 0.0625, 0.625, and 0.25 for Adult logit, tree, and GB respectively (n=5, 5, and 3). Friedman tests across classifiers gave p=0.0743 (COMPAS hinge, n=5), p=0.0224 (COMPAS APS, n=5), p=0.2636 (Adult hinge, n=3), and p=0.0498 (Adult APS, n=3). These small-sample, unadjusted tests are exploratory and do not establish confirmatory evidence of superiority.

**Case study (Adult decision tree; corrected split):** select, independently for each of five
seeds, the fairest validation-front model whose mean set-size objective remains within the
standard-baseline efficiency budget, then average the per-seed test results. The standard-budget
variant gives test coverage / mean set size: Male 0.899 / 1.709, Female 0.909 / 1.534,
Overall 0.902 / 1.651. The no-budget variant gives 0.903 / 1.739, 0.908 / 1.561, and
0.905 / 1.681, respectively. Paper Table 8 reports 0.903 / 1.733, 0.907 / 1.544,
and 0.904 / 1.670. The no-budget figures are close to the paper, but the five-seed sample
and reduced NSGA-II budget mean this is a qualitative comparison, not exact replication.
The per-seed selections and corrected-split case-study output are saved in `results_splitfix/case_study_adult_tree.txt`.

## Differences and limitations

- NSGA-II uses pop=20, gen=15 (paper: 50/200); several cells have fewer than 10 seeds.
- Pymoo's NSGA-II is used instead of the authors' custom implementation.
- The bundled Vazirmatn fonts used in the slides are licensed under SIL Open Font License 1.1; see `slides/fonts/OFL.txt`.
- The split bug affected all earlier outputs in `results/`; those are retained for audit but
  must not be mixed with corrected outputs in `results_splitfix/`.
- The paper's cleaned CSVs are reused; preprocessing was not independently repeated from raw data.
- Logistic regression uses no feature scaler, matching the authors' actual model code.
- Diabetes, Nursery, and random-forest experiments were not run.
- APS uses a fixed random seed. With two classes, the non-randomized APS variant may saturate
  to the full label set; the randomized variant is used here.
- Results are based on small/reduced runs and are descriptive. Avoid broad claims of statistical
  superiority; uncertainty is high with 3–5 seeds.

## References

- García-Galindo et al. (2025), *Machine Learning* 114:27.
- Romano, Sesia & Candès (2020) — Classification with valid and adaptive
  coverage (APS).
- Vovk, Gammerman & Shafer (2005) — Algorithmic Learning in a Random World.
- Deb et al. (2002) — NSGA-II.
