import numpy as np
import pytest

from relational_history_null import (calibrate, curve_stats, divergence,
                                     fit_ar1, null_test, simulate_ar1)


def test_stats_shape_and_validation():
    s = curve_stats([1, 2, 3, 4, 5.0])
    assert s.shape == (4,) and s[0] == 3.0
    with pytest.raises(ValueError):
        curve_stats([1, 2])
    with pytest.raises(ValueError):
        curve_stats([1, 2, np.nan, 4, 5])


def test_ar1_recovery():
    x = simulate_ar1(5000, 1.0, 0.7, 0.5, np.random.default_rng(0))
    mu, phi, sig = fit_ar1(x)
    assert abs(mu - 1.0) < 0.1 and abs(phi - 0.7) < 0.05 and abs(sig - 0.5) < 0.05


def test_divergence_zero_for_identical():
    x = np.random.default_rng(1).normal(size=50)
    assert np.allclose(divergence(x, x), 0)


def test_null_pair_not_flagged_and_different_pair_flagged():
    rng = np.random.default_rng(2)
    a = simulate_ar1(200, 0, 0.3, 1, rng)
    same = simulate_ar1(200, 0, 0.3, 1, rng)
    sticky = simulate_ar1(200, 2.0, 0.95, 1, rng)
    assert null_test(a, same, 200)["p_min_bonferroni"] > 0.05
    assert null_test(a, sticky, 200)["p_min_bonferroni"] < 0.05


def test_deterministic_with_seed():
    rng = np.random.default_rng(3)
    a, b = rng.normal(size=40), rng.normal(size=40)
    assert null_test(a, b, 50, seed=7) == null_test(a, b, 50, seed=7)


def test_calibrate_small():
    # n_boot must exceed 4/0.05 or the Bonferroni p-value floor blocks any hit
    r = calibrate(n=80, reps=15, n_boot=200)
    assert 0 <= r["false_positive_rate"] <= 0.25
    assert r["power_phi_0.5_vs_0.9"] > r["false_positive_rate"]
