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
3. **2×4 experiment** `{hinge, APS} × {logit, tree, gb}` compared with
   **hypervolume** + paired statistical tests (Wilcoxon, Friedman).

---

## Repository layout

```
fair-conformal/
├── README.md
├── requirements.txt
├── .gitignore              # data/ and results/ are ignored (regenerated)
├── src/
│   ├── data.py             # load 3 clean datasets + paper's 50/25/25 split, stratified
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
└── results/                # generated (git-ignored): *.pkl, report_*.txt, figs/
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
python -m src.case_study --dataset adult --classifier tree --pop 20 --gen 15 --seeds 10
python -m src.hypervolume --dataset compas --pop 20 --gen 15 --seeds 5
python -m src.summary --pop 20 --gen 15        # -> results/summary_final.txt
```

Runs are pickled to `results/` and skipped if already present (resumable).

---

## Main results (pop=20, gen=15, α=0.10; 10 seeds where full, see counts)

**Marginal validity (paper Table 3 style, test set):**

| dataset / model | α=0.05 | α=0.10 | α=0.20 |
|---|---|---|---|
| Adult / logit (hinge) | 0.949 | 0.898 | 0.797 |
| COMPAS / logit (hinge) | 0.953 | 0.901 | 0.805 |
| COMPAS / tree (APS) | 0.960 | 0.903 | 0.800 |

Empirical coverage matches `1 − α` on all datasets, as in the paper.

**Efficiency–fairness trade-off (validation, mean over seeds):**
e.g. Adult/logit (10 seeds): `f1` 1.864 → 1.882 while `f2` drops
0.88% → 0.57% along the front; on test, all five `f1` percentile rows are
significantly different from **both** baselines (Friedman + Nemenyi, p<0.05,
same pattern as the bold cells of the paper's Table 4).

**Hypervolume (2×4 experiment, validation, mean over seeds):**

| dataset | logit hinge | logit APS | tree hinge | tree APS | gb hinge | gb APS |
|---|---|---|---|---|---|---|
| COMPAS | 0.739 | 0.696 | 0.925 | 0.763 | **1.026** | 0.857 |
| Adult | 0.733 | 0.657 | 0.993 | 0.934 | 0.859 | **0.998** |

Seed counts per cell: hinge logit/tree = 10 (COMPAS, Adult); gb hinge = 5 (COMPAS) / 3 (Adult);
APS = 5 (COMPAS) / 3–5 (Adult). Higher HV = better front.

- Friedman across classifiers: COMPAS (hinge) p ≈ 0.015 → **gradient boosting
  best**; Adult (APS) p ≈ 0.05 → gb best.
- APS vs hinge (Wilcoxon, paired on seed): no significant difference;
  in most cells hinge has higher HV (APS produces slightly larger sets,
  as expected from an adaptive score).
  On COMPAS/tree, APS did improve test-time coverage gap (1.39% vs 3.33%).

**Case study (paper Table 8, fairest tree solution on Adult):**

| group | coverage (test) | set size (test) |
|---|---|---|
| Male | 0.959 | 2.37 |
| Female | 0.949 | 2.11 |
| Overall | 0.955 | 2.28 |

Equalized coverage holds (gap ≈ 1 pt) while set sizes differ per group —
the same qualitative finding as the paper.

All tables/figures: `results/summary_final.txt`, `results/figs/`.

---

## Differences vs. the paper (implementation notes)

1. **NSGA-II settings reduced** to `pop=20, gen=15` (paper: 50/200) because
   of compute limits (one Adult/logit seed ≈ 5–8 min). The patience stopping
   (10 generations) is implemented as in the paper.
2. **pymoo**'s NSGA-II is used (SBX `prob=0.9, eta=15` — eta is pymoo's
   default, not reported in the paper; polynomial mutation `eta=5`).
   The authors used a custom NSGA-II implementation.
3. **Full-set constraint**: implemented as an inequality constraint
   `f1 − (K − 1e-3) ≤ 0` (the authors instead set `f2 = 100` when the set
   covers all labels).
4. **Log-scaled genes** for `C`, `tol`, `learning_rate` (implementation
   choice, the paper does not specify the sampling scale).
5. **APS is the randomized variant** (Romano et al. 2020) with a fixed seed:
   the plain APS degenerates with K=2 (cumsum saturates at 1.0 → always the
   full set).
6. **Diabetes and Nursery were not run** (only Adult and COMPAS were
   optimized, due to resource limits — Diabetes has 101,766 rows).
7. **gb = HistGradientBoostingClassifier** (histogram-based; much faster than
   `GradientBoostingClassifier` on large tabular data).

## Limitations

- Reduced population/generations and fewer seeds for some cells (3–5).
- Statistical power is low with n=3–5 seeds (Wilcoxon `p ≥ 0.06` everywhere).
- Diabetes / Nursery datasets, random forest runs, and the full 50/200
  setting remain for future compute budget.

## References

- García-Galindo et al. (2025), *Machine Learning* 114:27.
- Romano, Sesia & Candès (2020) — Classification with valid and adaptive
  coverage (APS).
- Vovk, Gammerman & Shafer (2005) — Algorithmic Learning in a Random World.
- Deb et al. (2002) — NSGA-II.
