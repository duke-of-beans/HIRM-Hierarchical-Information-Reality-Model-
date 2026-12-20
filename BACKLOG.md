# HIRM — BACKLOG
**Last Updated:** 2026-11-30
**Canonical. Single source of truth.**

---

## P0 — R Dimension Resolution (Critical Path)
- [x] Run MC Paper 4 additive audit on Sleep-EDF data — 2026-07-07
- [x] Identify hidden zero epochs (additive says conscious, mult says not) — 2,023 found (2.1%) — 2026-07-07
- [x] R independence analysis: R has Cohen's d = -0.020, optimal exponent = 0 — 2026-07-07
- [x] Fit exponents empirically: best Φ^2 × R^0 × D^0.2 (ρ=0.804 vs unit ρ=0.778) — 2026-07-07
- [x] ~~Replace R proxy with permutation entropy or recurrence determinism~~ — ruled out 2026-11-29: both read power (keep 96–97% of stage separation on phase-randomised surrogates, r 0.87 / −0.93 with Φ). See Empirical/Results/Structure_Proxies/README.md
- [x] Surrogate-test 9 structure-sensitive candidates (PE, WPE, MSE, RQA DET, LZC_norm, TREV, wSMI, STE, Granger) — only Granger coupling passes — 2026-11-29
- [x] Re-run additive audit with the passing candidate (Granger) — 2-D manifold (power + coupling); mult vs add flips with normalisation — 2026-11-29
- [x] Investigate Φ–D correlation: both read the power spectrum (phase randomization, PR #5) — proxy entanglement, not evidence of a 1-D manifold — 2026-11-29
- [x] Exponent stability across subjects (per-subject fit + leave-one-subject-out, Sleep-EDF): best fit is Phi alone in 9 of 9 subjects; R and D exponents 0 everywhere (D^0.2 was a grid-edge artifact). See docs/next-steps/2026-12-01-hirm.md — 2026-12-01
- [x] Formal R independence test (94,182 epochs, 9 subjects): partial rho(R, stage | Phi) = −0.332 [−0.416, −0.224], negative in 9 of 9 subjects; R adds 0.0003 log loss beyond Phi + D (p = 0.94); (Phi, R, D) supports 1 axis. Not 3D. See docs/next-steps/2026-12-20-hirm.md — 2026-12-20
- [x] Reduced-law audit (94,182 epochs, 9 subjects): with R dropped, every positive D exponent is worse than Phi alone on held-out subjects (beta = 0.5 costs 0.04 log loss, beta = 1 costs 0.10; 1 of 9 subjects improves at 0.5, 0 of 9 at 1). Product beats additive in all 8 matched cells but only one is nominally significant. Alpha is not identifiable by rank (all alpha > 0 give the same order when beta = 0). See docs/next-steps/2026-12-20-hirm.md — 2026-12-20
- [ ] Decide R: drop it, or rebuild it as a cross-channel measure once ≥ 20-channel data is in hand (reduced-law audit now points to drop; NEEDS DAVID question in docs/next-steps/2026-12-20-hirm.md)
- [ ] Decide what Granger's direction means for HIRM (coupling rises in deep sleep): reframe the integration axis as integration–differentiation balance, or treat coupling as its own axis
- [ ] Add normalisation sensitivity (min-max vs rank flips mult/add) to the MC Paper 4 audit report in the multiplicative-composition repo

## P0 — Manuscript: Cite MC Papers 1-4 as Foundation
- [ ] Update HIRM main paper: reframe multiplicative form as proven law (cite MC Paper 1 uniqueness proof)
- [ ] Add MC Paper 2 (information geometry) as theoretical basis for HIRM v2 axis discovery
- [ ] Add MC Paper 4 audit results as empirical validation of the form
- [ ] Revise R-dependent sections based on audit findings

## P1 — HIRM v2 Architecture
- [ ] RC-03: Information geometry axis discovery — Fisher metric on EEG data
- [ ] RC-04: Reinterpret C_critical as geometric property of manifold
- [ ] RC-05: Reframe 22 predictions — which survive without R?
- [x] Cambridge 91-channel dataset: surrogate test and audit run 2026-11-30 on all 80 recordings (Empirical/Results/Structure_Proxies/propofol/README.md). No measure passes; regional Granger is the nearest miss and rises with sedation; wSMI and spatiotemporal LZ read spectrum
- [ ] Test the non-responder signature (spatiotemporal LZ drop that vanishes on surrogates, 7 of 20 propofol participants) on a dataset with true loss of consciousness; prespecify the split and the 0.30 bar
- [ ] Integration axis: stimulus-evoked measures (PCI-style perturbational complexity) instead of resting-state coupling, since resting wSMI / Granger do not give a consciousness-rising axis on sleep or sedation
- [ ] Deep sedation EEG data (propofol) for cliff-vs-slope test

## P1 — Adversarial Prior Art
- [ ] Deep-read: Tononi IIT 2004/2008 — compare Φ operationalization
- [ ] Deep-read: Dehaene GNW 2011 — compare workspace theory
- [ ] Deep-read: Friston FEP 2010 — compare free energy approach
- [ ] Connect HIRM to MC framework explicitly in paper

## P2 — Pipeline & Code
- [ ] Execute Sleep-EDF validation pipeline with new R proxy
- [ ] Integrate R(t) temporal history into pipeline
- [ ] Fix absolute calibration (C values 10-46 vs predicted 8.3)
- [ ] Generate publication-quality figures from audit data

## P2 — Website
- [ ] Update davidkirsch.me/research#hirm-framework if any structural changes

## P2 — Equations Rework
- [ ] IQF: reframe as MC domain application
- [ ] CCS: resolve additive contradiction or justify substitutability

## DONE
- [x] Canonical (scipy/mne) rerun of phase-randomization control matches numpy rebuild to 4 decimals — 2026-11-29
- [x] Structure-proxy candidate search + audit rerun — Empirical/Results/Structure_Proxies/ — 2026-11-29
- [x] MC Paper 4 Additive Audit on Sleep-EDF — 94,182 epochs, 9 subjects, 17 recordings — 2026-07-07
- [x] Audit report written: Empirical/Results/MC_Additive_Audit/ADDITIVE_AUDIT_REPORT.md — 2026-07-07
- [x] Exponent fitting: grid search over multiplicative, additive, 2D, and single-variable models — 2026-07-07
- [x] STATUS.md updated with audit results and RC-01/RC-02 marked done — 2026-07-07
- [x] HIRM implications analysis (from MC session): papers/handoffs/HIRM_IMPLICATIONS_FROM_PAPER4.md — 2026-07-07
- [x] Sleep-EDF batch run: 9 subjects × 2 recordings — 2026-05-17/19
- [x] Phi bug fixes (consciousness_measure.py v2.0) — Session 36
- [x] Sleep-EDF validation pipeline (401 lines) — Session 37
- [x] Simulation validation (Kuramoto) — Session 38
- [x] CDAO convergence documented — 2026-07-05
