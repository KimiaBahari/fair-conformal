"""
Data loading and splitting for the Fair Conformal Prediction project.

Reproduction of:
  Garcia-Galindo, Lopez-De-Castro, Armananzas (2025),
  "Fair prediction sets through multi-objective hyperparameter optimization",
  Machine Learning 114:27.  https://doi.org/10.1007/s10994-024-06721-w

The three datasets below (adult, compas, diabetes) are the *already cleaned,
integer-encoded* versions released by the authors at
https://github.com/digital-medicine-research-group-UNAV/fairsets-moho
(data/clean/*.csv).  We use them so our reproduction starts from the same
inputs as the paper.
"""
from __future__ import annotations

import io
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Where things live
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent      # .../fair-conformal
DATA_RAW = ROOT / "data" / "raw"

BASE_URL = ("https://raw.githubusercontent.com/digital-medicine-research-group-UNAV/"
            "fairsets-moho/main/data/clean/")

FILES = {
    "adult": "adult_numenc.csv",
    "compas": "compas.csv",
    "diabetes": "diabetes.csv",
}

# Column holding the target label (paper's `label` in config_file.yaml)
LABEL_COL = {
    "adult": "income",            # 3 classes: <20K / 20-50K / >50K  -> 0/1/2
    "compas": "two_year_recid",   # 2 classes
    "diabetes": "readmitted",     # 3 classes
}

# Column holding the sensitive attribute (paper's `sensitive_attribute`)
SENSITIVE_COL = {
    "adult": "gender",            # 2 groups, privileged = majority value
    "compas": "race",             # binarized: privileged (white) vs rest
    "diabetes": "race",           # 6 groups, privileged = white (majority)
}


# ---------------------------------------------------------------------------
# Download (only once; data/ is in .gitignore so we never commit the CSVs)
# ---------------------------------------------------------------------------
def download(name: str, force: bool = False) -> Path:
    """Download the clean CSV for `name` from the authors' repo if missing."""
    if name not in FILES:
        raise ValueError(f"unknown dataset '{name}', expected one of {list(FILES)}")
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    dest = DATA_RAW / FILES[name]
    if dest.exists() and not force:
        return dest
    url = BASE_URL + FILES[name]
    print(f"[data] downloading {url} -> {dest}")
    with urllib.request.urlopen(url, timeout=120) as r:
        raw = r.read()
    dest.write_bytes(raw)
    return dest


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------
@dataclass
class Dataset:
    """A ready-to-use dataset.

    X      : (n, p) float64 feature matrix (already integer-encoded by authors)
    y      : (n,)   int class labels 0..K-1
    a      : (n,)   int sensitive attribute (binarized to 0=privileged, 1=unprivileged
                    for adult and compas; 0..5 raw codes for diabetes -- see note)
    priv   : the code in `a` that marks the privileged group (always 0 after
             binarization; for diabetes we keep the raw race codes and priv=value
             of the majority class)
    K      : number of label classes
    name   : dataset name
    """
    name: str
    X: pd.DataFrame
    y: np.ndarray
    a: np.ndarray
    priv: int
    K: int


def load(name: str) -> Dataset:
    """Load one of: adult | compas | diabetes.

    Follows the paper's preprocessing as implemented in the authors' repo:
      * privileged group = most frequent value of the sensitive attribute
        (chosen because it is the largest group);
      * COMPAS: all non-privileged races are merged into one unprivileged group
        (i.e. the attribute is binarized) -> "race" has 2 levels in the paper's
        Table 1;
      * Adult and Diabetes: labels are already 0/1/2 (adult, diabetes) or 0/1.
        For adult, gender is kept as two codes; we binarize so privileged=0.

    NOTE on Diabetes: the paper reports |A| = 6 groups (race kept multi-level).
    We keep the 6 race codes and set priv = majority code (white=2 in the
    file; we detect it as the mode, consistent with the authors' code).
    """
    path = download(name)
    df = pd.read_csv(path)

    label_col = LABEL_COL[name]
    sens_col = SENSITIVE_COL[name]

    # --- target: integer classes 0..K-1 ------------------------------------
    y = df[label_col].to_numpy().astype(int)
    classes = np.unique(y)
    y = np.searchsorted(classes, y)            # relabel to 0..K-1 (identity here)
    K = len(classes)

    # --- sensitive attribute ------------------------------------------------
    sens = df[sens_col].to_numpy().astype(int)
    priv_value = np.bincount(sens).argmax()    # majority group = privileged

    if name in ("adult", "compas"):
        # binarize: 0 = privileged, 1 = everybody else  (paper: |A| = 2)
        a = np.where(sens == priv_value, 0, 1)
        priv = 0
    else:
        # diabetes: keep the 6 race groups as-is (paper: |A| = 6)
        a = sens
        priv = int(priv_value)

    # --- features -----------------------------------------------------------
    X = df.drop(columns=[label_col]).astype(float)

    return Dataset(name=name, X=X, y=y, a=a, priv=priv, K=K)


def summarize(ds: Dataset) -> str:
    """One-line human-readable description (useful for sanity checks)."""
    y_counts = np.bincount(ds.y) / len(ds.y)
    a_counts = np.bincount(ds.a) / len(ds.a)
    return (f"{ds.name:9s} n={len(ds.y):6d} p={ds.X.shape[1]:2d} K={ds.K} "
            f"y_prop={np.round(y_counts, 3).tolist()} |A|={len(a_counts)} "
            f"a_prop={np.round(a_counts, 3).tolist()} priv={ds.priv}")


# ---------------------------------------------------------------------------
# Splitting -- the paper's protocol
# ---------------------------------------------------------------------------
def _strat_key(y: np.ndarray, a: np.ndarray) -> np.ndarray:
    """Joint (label x sensitive group) key used to stratify every split."""
    return np.char.add(np.char.add(y.astype(str), "_"), a.astype(str))


def split_indices(y: np.ndarray, a: np.ndarray, seed: int,
                  cal_frac: float = 0.20, make_split: bool = True):
    """Return integer index arrays (prop, cal, val, test).

    Protocol (paper Sec. 4.2 + authors' `train_cal_val_test_split`):
      1. hold-out 50 / 25 / 25 into (train+cal) / validation / test
      2. split the 50% block into 80% proper-train + 20% calibration
         (i.e. 40% / 10% of the whole dataset)
    Every split is stratified jointly on (label, sensitive attribute).

    NOTE (fixed in review round): the validation split takes ONE THIRD of
    `idx_dev`, because idx_dev is already 75% of the data: removing 1/3 of it
    leaves 2/3 = 50% of the whole dataset, the remaining 1/3 = 25% is `val`.
    Before this fix the code removed 25% OF idx_dev (= 18.75% of the data),
    which silently produced a 56.25 / 18.75 / 25 split instead of 50/25/25.

    `make_split=False` stratifies on the label only when the joint
    (label x group) key has cells with <2 members (rare groups in a dataset).
    """
    from sklearn.model_selection import train_test_split

    key = _strat_key(y, a) if make_split else y.astype(str)
    idx = np.arange(len(y))

    idx_dev, idx_test = train_test_split(idx, test_size=0.25, stratify=key,
                                         random_state=seed)
    # idx_dev is 75% of the data; cutting 1/3 of it leaves 50% (train+cal)
    # and gives 25% (val) -- exactly the paper's 50/25/25 protocol.
    idx_trcal, idx_val = train_test_split(idx_dev, test_size=1.0 / 3.0,
                                          stratify=key[idx_dev], random_state=seed)

    idx_prop, idx_cal = train_test_split(idx_trcal, test_size=cal_frac,
                                         stratify=key[idx_trcal], random_state=seed)
    return dict(prop=idx_prop, cal=idx_cal, val=idx_val, test=idx_test)


if __name__ == "__main__":
    # quick manual check: python src/data.py
    for nm in ["adult", "compas", "diabetes"]:
        ds = load(nm)
        print(summarize(ds))
        sp = split_indices(ds.y, ds.a, seed=42)
        print("   sizes:", {k: len(v) for k, v in sp.items()})
