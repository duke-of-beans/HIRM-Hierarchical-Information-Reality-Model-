"""Phase-randomization control for the HIRM Phi / D / R proxies.

WHY
---
Phi alone tracks any combination of the other proxies (rho = 0.807), and
Phi-D correlate at 0.822.  A parsimonious explanation is that all three are
reading spectral power rather than something integration-specific.

This script builds phase-randomized surrogates of every Sleep-EDF epoch.  A
surrogate keeps the exact magnitude spectrum (hence the power spectrum and
autocorrelation at lag 0) but randomizes the Fourier phases, so all temporal
structure -- waveforms, cross-channel phase relationships, nonlinear
dependence -- is destroyed.  If a proxy scores the same on real and surrogate
epochs, it is reading power.  If it drops on surrogates, it is reading
structure.

WHAT IT DOES
------------
1. Loads Sleep-EDF epochs exactly like ``sleep_edf_validation.py`` (or uses
   synthetic staged epochs with ``--demo`` for a dependency-free smoke test).
2. Recomputes Phi, D_eff, R_obs (and R_theory, C) on the real epoch.
3. Repeats with ``--n-surrogates`` phase-randomized copies of the epoch.
4. Writes ``phase_randomization_epochs.csv`` (one row per epoch/condition) and
   ``phase_randomization_stage_comparison.csv`` (real vs surrogate means per
   sleep stage).

USAGE
-----
    python phase_randomization.py --demo
    python phase_randomization.py \
        --edf ../../Empirical/Datasets/physionet-sleep-data/SC4001E0-PSG.edf \
        --hypnogram ../../Empirical/Datasets/physionet-sleep-data/SC4001EC-Hypnogram.edf \
        --max-epochs 200 --n-surrogates 5

If scipy/mne are available the canonical ``Code/Core/consciousness_measure.py``
proxies are used.  If not, a numpy-only fallback recomputes the same three
formulas (LZC Phi, spectral-entropy D, LZC R) so the prototype still runs.
"""

import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np


DEFAULT_OUT = Path(__file__).resolve().parents[2] / "Empirical" / "Results" / "Phase_Randomization"
STAGE_ALIASES = {
    "Sleep stage W": "W",
    "Sleep stage R": "REM",
    "Sleep stage 1": "N1",
    "Sleep stage 2": "N2",
    "Sleep stage 3": "N3",
    "Sleep stage 4": "N4",
    "Movement time": "MT",
    "Sleep stage ?": "?",
}


def phase_randomize(epoch, rng=None):
    """Return a phase-randomized copy of ``epoch`` (time on the last axis).

    The magnitude of the rFFT is preserved exactly; only the phases change.
    DC and Nyquist bins are left real so the inverse transform is real.  Input
    may be 1-D (single channel) or 2-D (channels x samples).
    """
    x = np.asarray(epoch, dtype=float)
    if rng is None:
        rng = np.random.default_rng()

    single = x.ndim == 1
    if single:
        x = x[np.newaxis, :]
    if x.ndim != 2:
        raise ValueError("epoch must be 1-D or 2-D (channels x time)")

    out = np.empty_like(x)
    for ch in range(x.shape[0]):
        spectrum = np.fft.rfft(x[ch])
        phases = rng.uniform(0.0, 2.0 * np.pi, spectrum.shape[0])
        phases[0] = 0.0
        if x.shape[1] % 2 == 0:
            phases[-1] = 0.0
        out[ch] = np.fft.irfft(np.abs(spectrum) * np.exp(1j * phases), n=x.shape[1])
    return out[0] if single else out


def _lzc(signal):
    """Kaspar-Schuster Lempel-Ziv complexity, normalized to [0, 1]."""
    signal = np.asarray(signal)
    if signal.size < 2:
        return 0.0
    binary = "".join("1" if v > np.median(signal) else "0" for v in signal)
    n = len(binary)
    i, k, l = 0, 1, 1
    c = 1
    while k + l <= n:
        if binary[i + l - 1] == binary[k + l - 1]:
            l += 1
        else:
            i += 1
            if i == k:
                c += 1
                k += l
                i = 0
                l = 1
            else:
                l = 1
    c += 1
    norm = n / math.log2(n) if n > 1 else 1.0
    return c / norm


def _lzc_fast(binary):
    """Fast Lempel-Ziv complexity used by the canonical R_obs proxy."""
    n = len(binary)
    if n <= 1:
        return n
    s = "".join(str(int(b)) for b in binary)
    complexity = 1
    l = 1
    while l < n:
        k = 1
        while l + k <= n:
            if s[l:l + k] in s[0:l + k - 1]:
                k += 1
            else:
                break
        complexity += 1
        l += max(k, 1)
    return complexity


class NumpyMeasure:
    """Dependency-free stand-in for ``Code/Core/consciousness_measure.py``.

    Mirrors the three proxies used by the canonical class when scipy is
    unavailable: LZC-based Phi, spectral-entropy D_eff and LZC-based R_obs.
    """

    def __init__(self, sfreq=100.0, Phi_scale=10.0):
        self.sfreq = float(sfreq)
        self.Phi_scale = float(Phi_scale)

    def _phi_lzc(self, activity):
        if activity.shape[1] < 20:
            return 0.5 * self.Phi_scale
        return float(np.mean([_lzc(activity[ch]) for ch in range(activity.shape[0])])) * self.Phi_scale

    def _d_spectral_entropy(self, activity):
        if activity.shape[1] < 8:
            return 0.5
        values = []
        for ch in range(activity.shape[0]):
            power = np.abs(np.fft.rfft(activity[ch])) ** 2
            power = power[1:]
            if power.sum() < 1e-20:
                values.append(0.0)
                continue
            p = power / power.sum()
            p = p[p > 0]
            values.append(float(-np.sum(p * np.log(p)) / np.log(len(power))))
        return float(np.clip(np.mean(values), 0.0, 1.0)) if values else 0.5

    def _r_obs(self, history):
        if history.ndim == 1 or history.shape[1] < 30:
            return 0.0
        step = max(1, history.shape[1] // 300)
        values = []
        for ch in range(history.shape[0]):
            sig = history[ch, ::step]
            binary = (sig > np.median(sig)).astype(np.int8)
            lzc = _lzc_fast(binary)
            n = len(binary)
            values.append(lzc * np.log2(n) / n if n > 1 else 0.0)
        return float(np.clip(np.mean(values), 0.0, 1.0))

    def calculate_C(self, activity, connectivity=None, history=None):
        activity = np.asarray(activity, dtype=float)
        if activity.ndim == 1:
            activity = activity[:, np.newaxis]
        history = activity if history is None else np.asarray(history, dtype=float)
        Phi = self._phi_lzc(activity)
        D_eff = self._d_spectral_entropy(activity)
        R_obs = self._r_obs(history)
        R_theory = 1.0 + 2.0 * R_obs
        return {
            "C": Phi * R_theory * D_eff,
            "Phi": Phi,
            "R_obs": R_obs,
            "R_theory": R_theory,
            "D_eff": D_eff,
        }


def build_measure(sfreq=100.0, allow_canonical=True):
    """Return ``(measure, backend_name)``.

    Prefers the canonical class so the numbers are directly comparable to the
    existing Sleep-EDF validation results.  Falls back to ``NumpyMeasure`` when
    scipy is not installed.
    """
    if allow_canonical:
        core = Path(__file__).resolve().parents[2] / "Code" / "Core"
        if str(core) not in sys.path:
            sys.path.insert(0, str(core))
        try:
            from consciousness_measure import ConsciousnessMeasure

            measure = ConsciousnessMeasure(
                Phi_method="LZC",
                temporal_window=int(30 * sfreq),
                D_max=1.5,
                Phi_scale=10.0,
                sfreq=sfreq,
            )
            return measure, "canonical"
        except Exception:
            pass
    return NumpyMeasure(sfreq=sfreq), "numpy-fallback"


def _connectivity(activity):
    activity = np.asarray(activity, dtype=float)
    if activity.shape[0] < 2:
        return np.ones((1, 1))
    W = np.abs(np.corrcoef(activity))
    W = np.nan_to_num(W, nan=0.0)
    np.fill_diagonal(W, 1.0)
    return W + 0.1 * np.eye(activity.shape[0])


def compute_proxies(epoch, measure, max_samples=None):
    """Compute Phi, D_eff, R_obs, R_theory and C for one epoch.

    ``max_samples`` decimates long epochs before the proxies are evaluated.
    The LZC proxies are O(n^2) on periodic stretches, so 30 s at 100 Hz (3000
    samples) x surrogates is prohibitively slow; 600 samples keeps the
    real-vs-surrogate comparison while making the prototype interactive.
    """
    activity = np.asarray(epoch, dtype=float)
    if activity.ndim == 1:
        activity = activity[np.newaxis, :]
    if max_samples and activity.shape[1] > max_samples:
        step = int(np.ceil(activity.shape[1] / max_samples))
        activity = activity[:, ::step]
    result = measure.calculate_C(
        activity=activity,
        connectivity=_connectivity(activity),
        history=activity,
    )
    return {
        "Phi": float(result["Phi"]),
        "D_eff": float(result["D_eff"]),
        "R_obs": float(result["R_obs"]),
        "R_theory": float(result["R_theory"]),
        "C": float(result["C"]),
    }


def stage_short(stage):
    return STAGE_ALIASES.get(stage, stage)


def build_records(epochs, times, stages, measure, n_surrogates=5, seed=0, max_samples=None):
    """Return per-epoch rows for the real epoch and its surrogates."""
    rng = np.random.default_rng(seed)
    records = []
    for idx, (epoch, t, stage) in enumerate(zip(epochs, times, stages)):
        real = compute_proxies(epoch, measure, max_samples=max_samples)
        records.append(
            {
                "epoch": idx,
                "time_s": float(t),
                "stage": stage,
                "stage_short": stage_short(stage),
                "kind": "real",
                "surrogate": -1,
                **real,
            }
        )
        for s in range(n_surrogates):
            surrogate = compute_proxies(
                phase_randomize(epoch, rng=rng), measure, max_samples=max_samples
            )
            records.append(
                {
                    "epoch": idx,
                    "time_s": float(t),
                    "stage": stage,
                    "stage_short": stage_short(stage),
                    "kind": "surrogate",
                    "surrogate": s,
                    **surrogate,
                }
            )
    return records


METRICS = ("Phi", "D_eff", "R_obs", "R_theory", "C")


def aggregate_stage_comparison(records):
    """Mean real vs surrogate proxy values for each sleep stage."""
    by_stage = {}
    for row in records:
        entry = by_stage.setdefault(row["stage"], {"real": [], "surrogate": []})
        entry[row["kind"]].append(row)

    comparison = []
    for stage in sorted(by_stage):
        group = by_stage[stage]
        if not group["real"] or not group["surrogate"]:
            continue
        out = {
            "stage": stage,
            "stage_short": stage_short(stage),
            "n_real_epochs": len(group["real"]),
            "n_surrogate_epochs": len(group["surrogate"]),
        }
        for metric in METRICS:
            real_mean = float(np.mean([r[metric] for r in group["real"]]))
            sur_mean = float(np.mean([r[metric] for r in group["surrogate"]]))
            out[f"{metric}_real"] = real_mean
            out[f"{metric}_surrogate"] = sur_mean
            out[f"{metric}_delta"] = sur_mean - real_mean
            out[f"{metric}_pct_change"] = (
                100.0 * (sur_mean - real_mean) / real_mean if real_mean else float("nan")
            )
        comparison.append(out)
    return comparison


def write_csvs(records, comparison, out_dir):
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    epoch_file = out_path / "phase_randomization_epochs.csv"
    epoch_fields = [
        "epoch", "time_s", "stage", "stage_short", "kind", "surrogate",
        "Phi", "D_eff", "R_obs", "R_theory", "C",
    ]
    with epoch_file.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=epoch_fields)
        writer.writeheader()
        writer.writerows(records)

    comparison_file = out_path / "phase_randomization_stage_comparison.csv"
    comparison_fields = ["stage", "stage_short", "n_real_epochs", "n_surrogate_epochs"]
    for metric in METRICS:
        comparison_fields += [
            f"{metric}_real",
            f"{metric}_surrogate",
            f"{metric}_delta",
            f"{metric}_pct_change",
        ]
    with comparison_file.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=comparison_fields)
        writer.writeheader()
        writer.writerows(comparison)

    return epoch_file, comparison_file


def synthetic_epochs(sfreq=100.0, epoch_duration=30.0, per_stage=8, seed=0):
    """Dependency-free staged EEG-like data for ``--demo`` smoke tests."""
    rng = np.random.default_rng(seed)
    n = int(epoch_duration * sfreq)
    t = np.arange(n) / sfreq
    specs = [
        ("Sleep stage W", "wake", 12.0),
        ("Sleep stage 2", "n2", 3.0),
        ("Sleep stage 3", "n3", 0.8),
        ("Sleep stage R", "rem", 6.0),
    ]
    epochs, times, stages = [], [], []
    for label, kind, freq in specs:
        for _ in range(per_stage):
            base = rng.normal(0.0, 1.0, n)
            slow = np.sin(2.0 * np.pi * freq * t + rng.uniform(0, 2 * np.pi))
            if kind == "wake":
                sig = 0.8 * base + 0.3 * slow
            elif kind == "n2":
                sig = 0.5 * base + 0.8 * slow + 0.3 * np.sin(2 * np.pi * 14 * t)
            elif kind == "n3":
                sig = 0.2 * base + 1.2 * slow
            else:
                sig = 0.6 * base + 0.6 * slow
            eeg = np.vstack([sig + 0.2 * rng.normal(0, 1, n) for _ in range(3)])
            epochs.append(eeg)
            times.append(len(times) * epoch_duration)
            stages.append(label)
    return np.asarray(epochs), np.asarray(times), stages, sfreq


def load_sleep_edf_epochs(edf_path, hypnogram_path, epoch_duration=30.0, overlap=15.0):
    """Load Sleep-EDF epochs via the existing validation module (needs mne)."""
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    import sleep_edf_validation as sev

    data, stages, sfreq, _channels = sev.load_sleep_edf_file(edf_path, hypnogram_path)
    filtered = sev.preprocess_eeg(data, sfreq, sev.CONFIG["bandpass"])
    epochs, times = sev.create_epochs(filtered, sfreq, epoch_duration, overlap)

    labels = []
    for t in times:
        stage_idx = (stages["onset"] <= t).sum() - 1
        labels.append(
            stages.iloc[stage_idx]["stage"] if 0 <= stage_idx < len(stages) else "Unknown"
        )
    return epochs, times, labels, sfreq


def run(epochs, times, stages, sfreq, out_dir, n_surrogates=5, seed=0, max_epochs=None,
        max_samples=600):
    if max_epochs is not None:
        epochs = epochs[:max_epochs]
        times = times[:max_epochs]
        stages = stages[:max_epochs]

    measure, backend = build_measure(sfreq=sfreq)
    print(f"[OK] proxy backend: {backend}")
    print(f"[WIP] {len(epochs)} epochs x (1 real + {n_surrogates} surrogate) conditions...")

    records = build_records(
        epochs, times, stages, measure, n_surrogates=n_surrogates, seed=seed,
        max_samples=max_samples,
    )
    comparison = aggregate_stage_comparison(records)
    epoch_file, comparison_file = write_csvs(records, comparison, out_dir)

    print(f"[OK] wrote {epoch_file}")
    print(f"[OK] wrote {comparison_file}")
    print("\nReal vs phase-randomized surrogates by sleep stage (means):")
    print(f"{'stage':18s} {'n':>4s} {'Phi real':>9s} {'Phi surr':>9s} "
          f"{'D real':>8s} {'D surr':>8s} {'R real':>8s} {'R surr':>8s}")
    for row in comparison:
        print(
            f"{row['stage']:18s} {row['n_real_epochs']:4d} "
            f"{row['Phi_real']:9.3f} {row['Phi_surrogate']:9.3f} "
            f"{row['D_eff_real']:8.3f} {row['D_eff_surrogate']:8.3f} "
            f"{row['R_obs_real']:8.3f} {row['R_obs_surrogate']:8.3f}"
        )
    return records, comparison


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--edf", help="Sleep-EDF .edf recording")
    parser.add_argument("--hypnogram", help="matching Hypnogram .edf")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--n-surrogates", type=int, default=5)
    parser.add_argument("--epoch-duration", type=float, default=30.0)
    parser.add_argument("--overlap", type=float, default=15.0)
    parser.add_argument("--max-epochs", type=int, default=None)
    parser.add_argument("--max-samples", type=int, default=600,
                        help="decimate each epoch to at most this many samples")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--demo",
        action="store_true",
        help="use synthetic staged epochs (no mne/dataset required)",
    )
    args = parser.parse_args(argv)

    if args.demo:
        epochs, times, stages, sfreq = synthetic_epochs()
    elif args.edf and args.hypnogram:
        epochs, times, stages, sfreq = load_sleep_edf_epochs(
            args.edf, args.hypnogram, args.epoch_duration, args.overlap
        )
    else:
        parser.error("provide --edf and --hypnogram, or --demo")

    run(
        epochs,
        times,
        stages,
        sfreq,
        out_dir=args.out,
        n_surrogates=args.n_surrogates,
        seed=args.seed,
        max_epochs=args.max_epochs,
        max_samples=args.max_samples,
    )


if __name__ == "__main__":
    main()
