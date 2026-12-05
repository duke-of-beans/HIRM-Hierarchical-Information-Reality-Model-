"""Tests for single_subject_proxy_check.py (synthetic data + repo fixtures only;
no mne/numba needed since these only exercise the pure-numpy helpers)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import single_subject_proxy_check as S  # noqa: E402


def test_pearson_perfect_and_anti_correlation():
    x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    assert abs(S.pearson(x, 2 * x + 1) - 1.0) < 1e-9
    assert abs(S.pearson(x, -x) - (-1.0)) < 1e-9


def test_spearman_monotonic_nonlinear():
    x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    y = x ** 3  # monotonic but nonlinear: Spearman 1.0, Pearson < 1.0
    assert abs(S.spearman(x, y) - 1.0) < 1e-9
    assert S.pearson(x, y) < 1.0


def test_batch_csv_path_matches_subject_night_naming():
    # SC4001 -> subject 00, night 1; SC4002 -> subject 00, night 2;
    # SC4011 -> subject 01, night 1 (see run_candidates.py:batch_values).
    assert S.batch_csv_path('SC4001').name == 'S000_R1.csv'
    assert S.batch_csv_path('SC4002').name == 'S000_R2.csv'
    assert S.batch_csv_path('SC4011').name == 'S001_R1.csv'


def test_canonical_batch_loads_committed_fixture():
    # S000_R1.csv is a committed canonical batch result for SC4001.
    bv = S.canonical_batch('SC4001')
    assert len(bv) > 0
    phi, d_eff = bv[0.0]
    assert np.isfinite(phi) and np.isfinite(d_eff)


def test_stratified_sample_caps_per_stage_and_covers_all_stages():
    labels = ['A'] * 10 + ['B'] * 3
    rng = np.random.default_rng(0)
    pick, counts = S.stratified_sample(labels, per_stage=5, rng=rng)
    assert counts == {'A': 10, 'B': 3}
    picked_labels = [labels[i] for i in pick]
    assert picked_labels.count('A') == 5  # capped
    assert picked_labels.count('B') == 3  # under the cap, kept whole
    assert pick == sorted(pick)
