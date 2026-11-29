# Phase-randomization control on real Sleep-EDF data

Run 2026-11-29. Question: do the HIRM proxies Phi, D_eff and R_obs measure
temporal structure in the EEG, or only its power spectrum?

Method: `Empirical/Analysis/phase_randomization.py` (merged 2026-11-28) builds
surrogates of each 30 s epoch that keep the exact magnitude spectrum but
randomise every Fourier phase, destroying waveform shape, cross-channel phase
relations and nonlinear structure. A proxy that still separates sleep stages on
surrogates is reading power; one that loses separation is reading structure.

## Verdict

All three proxies read power. None of them needs the EEG's temporal structure
to separate sleep stages.

| Proxy | Stage rho, real | Stage rho, surrogate | W vs N3/N4 d, real | surrogate | Real vs surrogate per-epoch r |
|---|---|---|---|---|---|
| Phi | 0.807 | 0.763 | 4.15 | 3.89 | 0.961 |
| D_eff | 0.675 | 0.676 | 3.17 | 3.18 | 0.998 |
| R_obs | 0.364 | 0.511 | 0.68 | 1.10 | 0.733 |

(Full-resolution check: 2,108 epochs, 3,000 samples per epoch, 3 surrogates
each. Stage rho is Spearman against W5 REM4 N1 3 N2 2 N3 1 N4 0.)

- **Phi** keeps about 95% of its stage separation on surrogates (rho 0.807 to
  0.763). A small slice, roughly 5%, depends on structure the spectrum does not
  carry.
- **D_eff** is unchanged. It is spectral entropy of the Welch PSD, so it is a
  function of the power spectrum by construction.
- **R_obs** separates stages *better* on surrogates. Whatever real-EEG
  structure it sees adds noise, not signal. It also sits at its 1.0 clip in 70%
  of batch epochs (see the MC repo's recompute report).

Per-stage means, real -> surrogate (full resolution):

| Stage | n | Phi | D_eff | R_obs |
|---|---|---|---|---|
| W | 360 | 23.14 -> 22.20 (-4.1%) | 0.657 -> 0.658 | 0.990 -> 0.997 |
| REM | 360 | 15.51 -> 14.62 (-5.7%) | 0.616 -> 0.617 | 0.998 -> 0.996 |
| N1 | 360 | 17.81 -> 18.24 (+2.4%) | 0.646 -> 0.647 | 0.993 -> 0.991 |
| N2 | 360 | 14.39 -> 14.11 (-1.9%) | 0.616 -> 0.617 | 0.999 -> 0.997 |
| N3 | 360 | 9.40 -> 9.20 (-2.1%) | 0.508 -> 0.509 | 0.982 -> 0.978 |
| N4 | 308 | 7.24 -> 7.27 (+0.4%) | 0.460 -> 0.462 | 0.950 -> 0.954 |

The larger run with the script's default 600-sample decimation (18,174 epochs,
5 surrogates each, all 18 recordings) reaches the same verdict: per-stage means
move by 4% or less, and every proxy separates W from N3/N4 at least as well on
surrogates (Phi d 1.72 real vs 2.20 on a single surrogate). Decimating 100 Hz to
20 Hz without an anti-alias filter weakens Phi's real-data separation (rho
0.44), so the full-resolution numbers above are the ones to cite.

## Runs

| Folder | Recordings | Epochs | Surrogates | Samples per epoch | Sampling |
|---|---|---|---|---|---|
| `main_600_samples/` | 18 (9 subjects) | 18,174 | 5 | 600 (script default) | up to 200 per stage per recording, seed 0+k |
| `fullres_check/` | 18 (9 subjects) | 2,108 | 3 | 3,000 | up to 20 per stage per recording, seed 100+k |

Each folder has `stage_comparison.csv` (real vs surrogate means per stage) and
`summary.json` (stage rho, Cohen's d, real-vs-surrogate correlation). Per-epoch
rows are not committed (about 110k rows); rerun to regenerate them.

## Backend and pipeline check

scipy and mne were not installed on the machine that ran this, so the run uses
`Empirical/Analysis/phase_randomization_numpy_backend/`: a numpy EDF/EDF+
reader, a zero-phase Butterworth 0.5-45 Hz band-pass (|H|^2 of
`butter(4, ...)`, i.e. filtfilt's steady state), and the canonical
`ConsciousnessMeasure(Phi_method='LZC')` formulas with a numpy Welch PSD. The
surrogates and per-epoch loop are `phase_randomization.py`'s own
`phase_randomize` and `build_records`.

`check_against_batch.py` recomputes SC4001 from raw EEG and compares with the
canonical batch output `Results/Sleep_EDF_Batch/S000_R1.csv`: same 5,299
epochs, Phi r = 0.999994 (max diff 0.10, first epoch, filter edge), D_eff max
diff 0.0002, R_obs identical.

Reproduce from the repo root:

    python Empirical/Analysis/phase_randomization_numpy_backend/run_phase_rand.py --per-stage 20 --n-surrogates 3 --max-samples 0 --seed 100 --out /tmp/pr_fullres
    python Empirical/Analysis/phase_randomization_numpy_backend/analyze_pr.py --input /tmp/pr_fullres --out /tmp/pr_fullres_summary
