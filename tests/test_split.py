"""Tests for the corrected 40/10/25/25 data split."""
from __future__ import annotations

import numpy as np
import pytest

from src.data import load, split_indices


@pytest.mark.parametrize("name", ["compas", "adult", "diabetes"])
def test_split_dataset(name: str) -> None:
    ds = load(name)
    n = len(ds.y)

    splits = split_indices(ds.y, ds.a, seed=1)
    sizes = {key: len(indices) for key, indices in splits.items()}
    fractions = {key: size / n for key, size in sizes.items()}

    # Allow small rounding differences from train_test_split.
    assert abs(fractions["prop"] - 0.40) <= 0.01, fractions
    assert abs(fractions["cal"] - 0.10) <= 0.01, fractions
    assert abs(fractions["val"] - 0.25) <= 0.01, fractions
    assert abs(fractions["test"] - 0.25) <= 0.01, fractions

    # The partitions must be disjoint and cover every row exactly once.
    all_indices = np.concatenate(
        [splits[key] for key in ("prop", "cal", "val", "test")]
    )
    assert len(all_indices) == n
    assert len(np.unique(all_indices)) == n

    # Check that sensitive-group proportions remain reasonably close.
    overall = np.bincount(ds.a, minlength=int(ds.a.max()) + 1) / n
    relevant_groups = overall > 0.02

    for key, indices in splits.items():
        split_share = (
            np.bincount(ds.a[indices], minlength=len(overall)) / len(indices)
        )
        assert np.max(np.abs(split_share[relevant_groups] -
                             overall[relevant_groups])) < 0.02, (
            name, key, split_share, overall
        )


