"""Tests for the phase-randomization prototype (numpy only, no mne/scipy)."""

import csv
from pathlib import Path

import numpy as np

import phase_randomization as pr


def test_phase_randomize_preserves_power_spectrum():
    rng = np.random.default_rng(1)
    x = np.cumsum(rng.normal(size=512))
    surrogate = pr.phase_randomize(x, rng=np.random.default_rng(2))

    np.testing.assert_allclose(
        np.abs(np.fft.rfft(surrogate)), np.abs(np.fft.rfft(x)), rtol=1e-10, atol=1e-10
    )


def test_phase_randomize_destroys_cross_channel_phase_coupling():
    rng = np.random.default_rng(3)
    x = rng.normal(size=2048)
    epoch = np.vstack([x, x])  # two perfectly coupled channels
    surrogate = pr.phase_randomize(epoch, rng=np.random.default_rng(4))

    assert np.isclose(np.corrcoef(epoch)[0, 1], 1.0)
    # Independent phases per channel destroy the cross-channel relationship,
    # while each channel keeps its own power spectrum.
    assert abs(np.corrcoef(surrogate)[0, 1]) < 0.2
    np.testing.assert_allclose(
        np.abs(np.fft.rfft(surrogate, axis=1)),
        np.abs(np.fft.rfft(epoch, axis=1)),
        rtol=1e-10,
        atol=1e-10,
    )


def test_phase_randomize_2d_is_per_channel_and_deterministic():
    rng = np.random.default_rng(4)
    x = rng.normal(size=(3, 400))
    a = pr.phase_randomize(x, rng=np.random.default_rng(5))
    b = pr.phase_randomize(x, rng=np.random.default_rng(5))
    assert a.shape == x.shape
    np.testing.assert_allclose(a, b)
    np.testing.assert_allclose(
        np.abs(np.fft.rfft(a, axis=1)), np.abs(np.fft.rfft(x, axis=1)), rtol=1e-10
    )
    assert not np.allclose(a[0], a[1])


def test_compute_proxies_returns_finite_metrics():
    rng = np.random.default_rng(6)
    epoch = rng.normal(size=(3, 300))
    measure = pr.NumpyMeasure(sfreq=100.0)
    values = pr.compute_proxies(epoch, measure)
    assert set(values) == {"Phi", "D_eff", "R_obs", "R_theory", "C"}
    for value in values.values():
        assert np.isfinite(value)
    assert 0.0 <= values["D_eff"] <= 1.0
    assert 1.0 <= values["R_theory"] <= 3.0


def test_build_records_and_stage_comparison(tmp_path):
    epochs, times, stages, sfreq = pr.synthetic_epochs(epoch_duration=4.0, per_stage=3, seed=7)
    measure = pr.NumpyMeasure(sfreq=sfreq)
    records = pr.build_records(epochs[:6], times[:6], stages[:6], measure, n_surrogates=2)
    assert len(records) == 6 * 3
    assert sum(r["kind"] == "real" for r in records) == 6
    assert sum(r["kind"] == "surrogate" for r in records) == 12

    comparison = pr.aggregate_stage_comparison(records)
    assert {row["stage"] for row in comparison} == set(stages[:6])
    for row in comparison:
        assert row["n_real_epochs"] == 3
        assert row["n_surrogate_epochs"] == 6
        assert "Phi_pct_change" in row


def test_write_csvs(tmp_path):
    epochs, times, stages, sfreq = pr.synthetic_epochs(epoch_duration=4.0, per_stage=2, seed=8)
    measure = pr.NumpyMeasure(sfreq=sfreq)
    records = pr.build_records(epochs[:4], times[:4], stages[:4], measure, n_surrogates=1)
    comparison = pr.aggregate_stage_comparison(records)
    epoch_file, comparison_file = pr.write_csvs(records, comparison, tmp_path)

    assert Path(epoch_file).exists()
    assert Path(comparison_file).exists()
    with open(epoch_file, newline="") as fh:
        header = next(csv.reader(fh))
    assert header[:6] == ["epoch", "time_s", "stage", "stage_short", "kind", "surrogate"]
    assert "Phi" in header and "D_eff" in header and "R_obs" in header

    with open(comparison_file, newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert rows
    assert "Phi_real" in rows[0] and "Phi_surrogate" in rows[0]


def test_demo_pipeline_end_to_end(tmp_path):
    epochs, times, stages, sfreq = pr.synthetic_epochs(epoch_duration=4.0, per_stage=2, seed=9)
    records, comparison = pr.run(
        epochs, times, stages, sfreq, out_dir=tmp_path, n_surrogates=2, seed=10
    )
    assert records and comparison
    assert (Path(tmp_path) / "phase_randomization_epochs.csv").exists()
    assert (Path(tmp_path) / "phase_randomization_stage_comparison.csv").exists()
