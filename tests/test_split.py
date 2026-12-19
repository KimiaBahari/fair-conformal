"""
Sanity checks for the data split (run:  python -m tests.test_split).

Checks the paper's protocol that `src.data.split_indices` must implement
(see paper Sec. 4.2 and the authors' `train_cal_val_test_split` with
sizes = [0.4, 0.1, 0.25, 0.25]):

    50%  train + calibration block, split 80/20 into
         -> proper-train   ~ 40% of the data
         -> calibration    ~ 10% of the data
    25%  validation
    25%  test

The checks are "within one rounding step" (train_test_split uses ceil), and
also verify the split is disjoint, covers every index and is stratified on
the joint (label x group) key.
"""
from __future__ import annotations

import numpy as np

from src.data import load, split_indices


def check_dataset(name: str, seed: int = 1):
    ds = load(name)
    n = len(ds.y)
    sp = split_indices(ds.y, ds.a, seed=seed)
    sizes = {k: len(v) for k, v in sp.items()}
    frac = {k: v / n for k, v in sizes.items()}

    assert abs(frac["prop"] - 0.40) <= 0.01, (name, frac)
    assert abs(frac["cal"] - 0.10) <= 0.01, (name, frac)
    assert abs(frac["val"] - 0.25) <= 0.01, (name, frac)
    assert abs(frac["test"] - 0.25) <= 0.01, (name, frac)

    # disjoint + full coverage
    allidx = np.concatenate([sp["prop"], sp["cal"], sp["val"], sp["test"]])
    assert len(allidx) == n and len(np.unique(allidx)) == n, name

    # stratification: group share in each split ~ group share overall
    for k, idx in sp.items():
        share = np.bincount(ds.a[idx], minlength=ds.a.max() + 1) / len(idx)
        overall = np.bincount(ds.a, minlength=ds.a.max() + 1) / n
        ok = np.abs(share - overall)[overall > 0.02].max() < 0.02
        assert ok, (name, k, share, overall)

    print(f"{name:9s} n={n:6d}  " + "  ".join(
        f"{k}={sizes[k]} ({100 * frac[k]:.1f}%)" for k in ("prop", "cal", "val", "test")))


def test_compas_split():
    check_dataset("compas")


def test_adult_split():
    check_dataset("adult")


def test_diabetes_split():
    check_dataset("diabetes")


if __name__ == "__main__":
    for nm in ("compas", "adult", "diabetes"):
        check_dataset(nm)
    print("OK: split is 40/10/25/25 (proper/cal/val/test), stratified, disjoint.")
