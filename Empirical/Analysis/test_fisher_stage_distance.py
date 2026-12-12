"""Tests for the Fisher-metric stage-distance prototype (numpy/scipy only)."""

import csv
import math

import numpy as np

import fisher_stage_distance as fsd


def test_kl_gaussian_1d_zero_for_identical_distributions():
    assert fsd.kl_gaussian_1d(1.0, 2.0, 1.0, 2.0) == 0.0


def test_kl_gaussian_1d_matches_closed_form():
    # KL(N(0,1) || N(1,1)) = 0.5 for unit-variance normals one apart.
    assert math.isclose(fsd.kl_gaussian_1d(0.0, 1.0, 1.0, 1.0), 0.5, rel_tol=1e-9)


def test_kl_gaussian_nd_zero_for_identical_distributions():
    mu = np.array([1.0, -2.0])
    cov = np.array([[2.0, 0.3], [0.3, 1.5]])
    assert math.isclose(fsd.kl_gaussian_nd(mu, cov, mu, cov), 0.0, abs_tol=1e-9)


def test_kl_gaussian_nd_matches_1d_on_diagonal_degenerate_case():
    # A 1-D Gaussian embedded with an extra, identical-everywhere dimension
    # should give the same KL as the 1-D formula on the varying dimension
    # plus zero contribution from the fixed dimension.
    mu1 = np.array([0.0, 5.0])
    mu2 = np.array([1.0, 5.0])
    cov1 = np.diag([1.0, 1.0])
    cov2 = np.diag([1.0, 1.0])
    kl_nd = fsd.kl_gaussian_nd(mu1, cov1, mu2, cov2)
    kl_1d = fsd.kl_gaussian_1d(0.0, 1.0, 1.0, 1.0)
    assert math.isclose(kl_nd, kl_1d, rel_tol=1e-9)


def test_fisher_rao_1d_normal_symmetric_and_zero_at_identity():
    assert fsd.fisher_rao_1d_normal(0.0, 1.0, 0.0, 1.0) == 0.0
    a = fsd.fisher_rao_1d_normal(0.0, 1.0, 2.0, 1.5)
    b = fsd.fisher_rao_1d_normal(2.0, 1.5, 0.0, 1.0)
    assert math.isclose(a, b, rel_tol=1e-9)
    assert a > 0.0


def test_gaussian_nd_recovers_known_mean_and_covariance():
    rng = np.random.default_rng(0)
    true_mu = np.array([3.0, -1.0])
    true_cov = np.array([[2.0, 0.5], [0.5, 1.0]])
    sample = rng.multivariate_normal(true_mu, true_cov, size=200_000)
    mu, cov = fsd.gaussian_nd(sample)
    np.testing.assert_allclose(mu, true_mu, atol=0.02)
    np.testing.assert_allclose(cov, true_cov, atol=0.03)


def test_pairwise_distances_assigns_correct_chain_distance():
    stats = {s: (float(i), 1.0) for i, s in enumerate(fsd.STAGE_ORDER)}
    pairs = fsd.pairwise_distances(stats, fsd.kl_gaussian_1d, dim=1)
    assert pairs[("W", "REM")]["chain_dist"] == 4
    assert pairs[("W", "N1")]["chain_dist"] == 1
    assert pairs[("N2", "REM")]["chain_dist"] == 2
    assert len(pairs) == 10  # C(5, 2)


def test_pairwise_distances_respects_custom_order():
    stats = {s: (float(i), 1.0) for i, s in enumerate(fsd.STAGE_ORDER)}
    pairs = fsd.pairwise_distances(
        stats, fsd.kl_gaussian_1d, dim=1, order=["W", "REM", "N1", "N2", "N3"]
    )
    assert pairs[("W", "REM")]["chain_dist"] == 1
    assert pairs[("W", "N3")]["chain_dist"] == 4
    assert pairs[("N1", "REM")]["chain_dist"] == 1


def test_load_epochs_maps_stages_and_drops_unscored(tmp_path):
    path = tmp_path / "S000_R1.csv"
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["time", "C", "Phi", "R_obs", "R_theory", "D_eff", "sigma", "stage"])
        writer.writerow([0, 1, 10.0, 1, 1, 0.5, 0.1, "Sleep stage W"])
        writer.writerow([15, 1, 4.0, 1, 1, 0.2, 0.1, "Sleep stage 3"])
        writer.writerow([30, 1, 3.0, 1, 1, 0.2, 0.1, "Sleep stage 4"])
        writer.writerow([45, 1, 99.0, 1, 1, 0.9, 0.1, "Movement time"])
        writer.writerow([60, 1, 99.0, 1, 1, 0.9, 0.1, "Sleep stage ?"])

    epochs = fsd.load_epochs(str(tmp_path / "*.csv"))

    assert epochs["W"]["n"] == 1
    assert epochs["W"]["Phi"][0] == 10.0
    # Stages 3 and 4 both consolidate into N3.
    assert epochs["N3"]["n"] == 2
    assert sorted(epochs["N3"]["Phi"].tolist()) == [3.0, 4.0]
    assert epochs["N1"]["n"] == 0
    assert epochs["N2"]["n"] == 0
    assert epochs["REM"]["n"] == 0


def test_run_end_to_end_on_synthetic_stages(tmp_path):
    rng = np.random.default_rng(42)
    path = tmp_path / "S000_R1.csv"
    # Monotonically decreasing means along the chain order (W..REM) so the
    # joint-space distance has a clean, non-flaky expected relationship to
    # chain order; this checks the pipeline is wired correctly, not which of
    # Phi-alone vs Phi+D wins on real data (that is the empirical finding).
    stage_means = {"W": (20.0, 0.8), "N1": (16.0, 0.6), "N2": (12.0, 0.4),
                    "N3": (8.0, 0.2), "REM": (4.0, 0.05)}
    raw_names = {"W": "Sleep stage W", "N1": "Sleep stage 1", "N2": "Sleep stage 2",
                 "N3": "Sleep stage 3", "REM": "Sleep stage R"}
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["time", "C", "Phi", "R_obs", "R_theory", "D_eff", "sigma", "stage"])
        for stage, (phi_mu, d_mu) in stage_means.items():
            phis = rng.normal(phi_mu, 1.0, size=50)
            ds = rng.normal(d_mu, 0.05, size=50)
            for phi, d in zip(phis, ds):
                writer.writerow([0, 1, phi, 1, 1, d, 0.1, raw_names[stage]])

    result = fsd.run(str(tmp_path / "*.csv"))

    assert result["n_epochs_total"] == 250
    assert set(result["n_epochs_by_stage"]) == set(fsd.STAGE_ORDER)
    rho = result["spearman_rho_distance_vs_chain_order"]
    assert set(rho) == {"phi_only_sqrt_jeffreys", "phi_only_exact_fisher_rao", "phi_d_sqrt_jeffreys"}
    for value in rho.values():
        assert -1.0 <= value <= 1.0
    # Monotonically separated synthetic means along the chain order should
    # make distance track chain order strongly (pipeline sanity check, not a
    # claim about which of Phi-alone vs Phi+D wins on real data).
    assert rho["phi_d_sqrt_jeffreys"] > 0.9
