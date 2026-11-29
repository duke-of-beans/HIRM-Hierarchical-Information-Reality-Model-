# Structure-sensitive proxies for HIRM: surrogate test and audit rerun

Run 2026-11-29 on Sleep-EDF (18 recordings, 9 subjects). Follows the
phase-randomization control in `../Phase_Randomization/`, which found that Phi
(LZC), D_eff (spectral entropy) and R_obs all keep their sleep-stage separation
on surrogates that share only the power spectrum with the real EEG.

## In plain terms

- The earlier result stands. Rerun with the original library code (scipy, mne,
  `Code/Core/consciousness_measure.py`), every number matches the numpy rebuild
  to four decimals.
- Most textbook "complexity" measures read power too. Permutation entropy,
  weighted permutation entropy, multiscale entropy, recurrence determinism and
  plain LZC on the EEG channels all keep 96% to 120% of their stage separation
  on surrogates, and they correlate 0.64 to 0.96 with Phi. Swapping R for
  permutation entropy or recurrence determinism, as the backlog planned, would
  add a second copy of Phi.
- One candidate passes: Granger coupling between the two EEG channels. It
  separates stages (rho -0.52) and loses that separation when the channels'
  timing relation is scrambled (it keeps 16%). It is a measure of how much one
  channel predicts the other. It is linear coupling, not nonlinear structure:
  it keeps all its separation on surrogates that preserve the cross-spectrum.
- It runs the wrong way for an "integration" axis. Coupling is highest in deep
  sleep and lowest in wake, which fits the large, synchronous slow waves of
  N3/N4.
- It is a real second axis. It correlates only -0.52 with Phi, predicts stage
  beyond Phi (partial rho -0.24), and adding it to Phi lifts held-out-subject
  balanced accuracy from 78.2% to 82.1%.
- Multiplicative vs additive is a coin toss. With Granger in place of R, the
  winner flips with the normalisation: additive wins by 2.5 points with the
  audit's min-max scaling and multiplicative wins by 0.7 with rank scaling. The
  original Phi x D x R comparison flips the same way. These data do not
  separate the two forms.
- Genuinely nonlinear structure is there but weak. Time-reversal asymmetry,
  wSMI, symbolic transfer entropy and surrogate-normalised LZC all collapse on
  surrogates as a structure measure should, but none reaches rho 0.30 against
  stage on two EEG channels. Two channels is too few to test integration
  properly; see Datasets below.

## Pass rule

Fixed in `analyze_candidates.py` before the results were read:

1. separates stages on real data: |Spearman rho| >= 0.30 against stage level
   (W5 REM4 N1 3 N2 2 N3 1 N4 0)
2. keeps at most 50% of that rho on `ft_ind` surrogates (each channel
   phase-randomised separately, the test the original proxies failed) AND on
   `iaaft` surrogates (spectrum and amplitude distribution kept)

`ft_mv` surrogates add the same random phases to both channels, so they keep
linear cross-channel coupling. A cross-channel measure that also drops there is
seeing nonlinear coupling.

## Surrogate test

2,108 epochs (up to 20 per stage per recording, seed 100+k: the same epochs as
`../Phase_Randomization/fullres_check/`), full 3,000-sample epochs, one
surrogate of each type per epoch. Single-channel measures average Fpz-Cz and
Pz-Oz (EOG left out); cross-channel measures use that one EEG pair.

| Proxy | What it measures | rho real | kept on ft_ind | kept on IAAFT | kept on ft_mv | r with Phi | Pass |
|---|---|---|---|---|---|---|---|
| Phi (canonical, 3 ch) | LZC | 0.807 | 95% | | | 1 | no |
| D_eff (canonical) | spectral entropy | 0.675 | 100% | | | 0.88 | no |
| R_obs (canonical) | LZC-based self-reference | 0.364 | 140% | | | 0.43 | no |
| LZC_EEG | LZC, EEG channels only | 0.857 | 99% | 99% | 99% | 0.96 | no |
| PE | permutation entropy, m=4 | 0.880 | 96% | 96% | 96% | 0.87 | no |
| WPE | weighted PE, m=4 | 0.851 | 100% | 99% | 100% | 0.87 | no |
| MSE | multiscale entropy, scales 1-5 | 0.574 | 120% | 105% | 120% | 0.64 | no |
| RQA_DET | recurrence determinism, fixed 5% RR | -0.873 | 97% | 97% | 97% | -0.93 | no |
| LZC_norm | LZC / LZC of own surrogates | 0.061 | 30% | 212% | 4% | 0.04 | no |
| TREV | time-reversal asymmetry | 0.287 | -67% | -24% | -68% | 0.27 | no (rho 0.29) |
| wSMI | weighted symbolic MI, tau 30 ms | 0.161 | 1% | -3% | -8% | 0.13 | no |
| STE | symbolic transfer entropy, both ways | -0.284 | -34% | -50% | 108% | -0.20 | no (rho 0.28) |
| GC | Granger causality, both ways, 100 ms | -0.518 | 16% | 22% | 101% | -0.46 | **yes** |

Canonical rows are from `canonical_rerun/` (surrogates are `ft_ind`); r with
Phi is Pearson against the batch Phi on the same epochs (1,988 matched).
Negative "kept" means the surrogate separates stages in the opposite direction.
Full numbers, including Cohen's d and the stage rho of the structure-only part
(real minus surrogate), are in `surrogate_test/candidate_table.csv`.

## Audit rerun

13,582 real epochs (up to 150 per stage per recording, seed 500+k, 9 subjects),
candidates computed fresh and Phi, D_eff, R_obs taken from the canonical batch
CSVs for the same epochs. Definitions follow the original audit (min-max
components, product vs mean, conscious {W, REM} vs unconscious {N2, N3, N4},
best single threshold); each component is first oriented so higher means more
conscious. Because the sample is stratified, the majority baseline is 55.0%,
not the 78% of the full night.

| Model | Mult acc | Add acc | Mult acc, rank-norm | Add acc, rank-norm |
|---|---|---|---|---|
| Phi alone | 79.0 | | | |
| Phi x D x R (original) | 75.9 | 74.2 | 72.1 | 73.5 |
| Phi x GC | 81.5 | 84.0 | 84.5 | 83.9 |
| Phi x D x GC (R replaced) | 78.2 | 79.1 | 82.3 | 81.1 |

Leave-one-subject-out logistic regression, balanced accuracy on held-out
subjects: Phi 78.2%, Phi + D + R 81.2%, Phi + GC 82.1%, Phi + D + GC 83.4%.

Axes: Spearman correlation matrix eigenvalues for Phi, D, R, GC are 2.52, 0.94,
0.46, 0.09. The first component carries 63%. Phi and D are still one axis
(Spearman 0.89 on this sample); GC is most of the second.

`audit/audit_GC.json` has everything; `audit/audit_exploratory_nearmisses.json`
adds STE, TREV and wSMI (labelled exploratory: they did not pass). Their
held-out gain over Phi is 0.1 to 2.2 points.

## What this means for HIRM

- With these proxies HIRM is two-dimensional, not three: a power/complexity
  axis (Phi and D) and a coupling axis (GC). R as built adds nothing.
- The coupling axis rises as consciousness falls. If HIRM's "integration" is
  meant to rise with consciousness, spontaneous two-channel coupling is not it.
  The likelier reading is the integration vs differentiation balance: deep
  sleep is highly synchronous but undifferentiated.
- The multiplicative form is not tested by this data. Its edge over additive
  depends on how components are scaled, so the 82.9% vs 80.1% headline should
  carry that caveat.

## Datasets that would strengthen this (heads-up, nothing downloaded)

- **Cambridge propofol sedation, Chennu et al. 2016** (91 channels, 20
  participants, free, CC BY; access notes already in
  `Empirical/Datasets/Cambridge_Access_Instructions.md`). Enough channels for
  wSMI, transfer entropy and Granger across regions. It is sedation, not full
  loss of consciousness.
- **Sleep-EDF Expanded, full Sleep Cassette set** (PhysioNet, free, same
  format). This repo has 18 of its recordings. More subjects would tighten the
  held-out numbers; it is still two EEG channels.
- **Propofol with true loss of responsiveness and high-density EEG** (Purdon
  and Massimini lab studies listed in `High_Density_Search_Results.md`). Needed
  for the cliff vs slope prediction; access has to be requested.

## Reproduce

From the repo root (needs numpy, scipy, mne, pandas, numba):

    python Empirical/Analysis/structure_proxies/canonical_rerun.py --out /tmp/canon
    python Empirical/Analysis/phase_randomization_numpy_backend/analyze_pr.py --input /tmp/canon --out /tmp/canon_summary
    python Empirical/Analysis/structure_proxies/run_candidates.py --mode surrogate --per-stage 20 --seed 100 --out /tmp/cand_sur
    python Empirical/Analysis/structure_proxies/analyze_candidates.py --input /tmp/cand_sur --out /tmp/cand_summary
    python Empirical/Analysis/structure_proxies/run_candidates.py --mode audit --per-stage 150 --seed 500 --out /tmp/cand_audit
    python Empirical/Analysis/structure_proxies/audit_with_candidates.py --input /tmp/cand_audit --candidates GC --json-out /tmp/audit_GC.json
    python -m pytest Empirical/Analysis/structure_proxies/test_candidates.py

Per-epoch CSVs are not committed (about 23,000 rows); the commands above
regenerate them. Run time on 4 cores: about 50 minutes each for the canonical
rerun and the surrogate test, 45 for the audit sample.
