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
3. **2×4 experiment** `{hinge, APS} × {logit, tree, gb}` compared using
   validation **hypervolume**. Statistical tests reported for the earlier, incorrect split
   are not used as evidence for the corrected results; corrected-split findings are descriptive.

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
│   ├── hypervolume.py      # HV comparison (2x4) + Wilcoxon / Friedman
│   └── summary.py          # everything into results/summary_final.txt + HV barplots
├── experiments/
│   └── run_compas.py       # multi-seed NSGA-II driver (resumable, joblib-parallel)
├── tests/
│   └── test_split.py       # proportions, stratification, disjointness, coverage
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

# 4) analysis
python -m src.analysis --dataset compas --classifier logit --pop 20 --gen 15 --seeds 10
python -m src.plots    --dataset compas --pop 20 --gen 15 --seeds 10
python -m src.case_study --dataset adult --classifier tree --pop 20 --gen 15 --seeds 5 --budget standard
python -m src.hypervolume --dataset compas --pop 20 --gen 15 --seeds 5
python -m src.summary --pop 20 --gen 15        # -> results/summary_final.txt
```

Runs are pickled to `results/` and skipped if already present (resumable).

**Before rerunning on a machine that has older outputs:** rename the old `results/` folder to
`results_old_split_bug/` first—otherwise the resumable runner may skip old-split pickle files.
Do not delete them; keep them for audit. The corrected summary is `results_splitfix/summary_final.txt`.
Pickles are intentionally excluded from Git; the small text summary and HV CSVs are the shareable
record of the corrected run.


---

## Results and reproducibility notes (fixed split; pop=20, gen=15; α=0.10)

**Important split correction.** An earlier version accidentally used 50% of the development
partition for calibration, producing effective proportions of approximately 45/11.25/18.75/25
(proper-train/calibration/validation/test), rather than the intended 40/10/25/25. The code is
now corrected in `src/data.py::split_indices`; `python -m tests.test_split` checks proportions,
stratification, disjointness, and full coverage. All previously generated files in `results/`
were produced with the old split and must not be treated as final results. The corrected
verification subset is in `results_splitfix/` and is the source for the updated claims below. The corrected 2×4 experiment is now complete for the project scope described here.

**Data provenance and scope.** The cleaned CSVs in `data/raw/` are the dataset files supplied
by the paper authors' repository; data preparation was not independently reconstructed from
raw sources. Adult and COMPAS were run. Diabetes and Nursery, and random-forest experiments,
were not run. The corrected 2×4 experiment uses 10 seeds for hinge logit/tree on COMPAS and Adult, 5 seeds for APS cells, 5 seeds for COMPAS/GB, and 3 seeds for Adult/GB. Thus this completes the restricted project matrix, not every paper experiment, and is not an exact reproduction of the paper’s 10-run protocol.

**Coverage (test set, corrected split):** at α=0.10, means include COMPAS/logit hinge 0.891,
COMPAS/tree hinge 0.895, Adult/logit hinge 0.899, and Adult/tree hinge 0.901. These are close
to the nominal 0.90; the corrected sample estimates differ from the earlier split and are
reported here as descriptive results.

**Hypervolume (corrected split, validation; mean across available seeds):**

| dataset | logit hinge | logit APS | tree hinge | tree APS | gb hinge | gb APS |
|---|---:|---:|---:|---:|---:|---:|
| COMPAS | 0.840 (10) | 0.711 (5) | 0.924 (10) | 0.801 (5) | 0.995 (5) | 0.820 (5) |
| Adult | 0.687 (10) | 0.590 (5) | 0.942 (10) | 0.926 (5) | 0.614 (3) | 1.003 (3) |

Counts in parentheses are seeds. On COMPAS, the mean HV ordering is logit < tree < gradient boosting for both scores. On Adult, tree leads with hinge and GB leads with APS. Given the small seed counts in APS/GB cells, treat these as descriptive, not strong statistical evidence. Earlier statistical tests based on the incorrect split are not carried forward as corrected-split conclusions.

**Case study (Adult decision tree; corrected split):** select, independently for each of five
seeds, the fairest validation-front model whose mean set-size objective remains within the
standard-baseline efficiency budget, then average the per-seed test results. The standard-budget
variant gives test coverage / mean set size: Male 0.899 / 1.709, Female 0.909 / 1.534,
Overall 0.902 / 1.651. The no-budget variant gives 0.903 / 1.739, 0.908 / 1.561, and
0.905 / 1.681, respectively. Paper Table 8 reports 0.903 / 1.733, 0.907 / 1.544,
and 0.904 / 1.670. The no-budget figures are close to the paper, but the five-seed sample
and reduced NSGA-II budget mean this is a qualitative comparison, not exact replication.

## Differences and limitations

- NSGA-II uses pop=20, gen=15 (paper: 50/200); several cells have fewer than 10 seeds.
- Pymoo's NSGA-II is used instead of the authors' custom implementation.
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
