# HIRM — BACKLOG
**Last Updated:** 2026-07-07
**Canonical. Single source of truth.**

---

## P0 — R Dimension Resolution (Critical Path)
- [x] Run MC Paper 4 additive audit on Sleep-EDF data — 2026-07-07
- [x] Identify hidden zero epochs (additive says conscious, mult says not) — 2,023 found (2.1%) — 2026-07-07
- [x] R independence analysis: R has Cohen's d = -0.020, optimal exponent = 0 — 2026-07-07
- [x] Fit exponents empirically: best Φ^2 × R^0 × D^0.2 (ρ=0.804 vs unit ρ=0.778) — 2026-07-07
- [ ] Replace R proxy with permutation entropy or recurrence determinism (see RECALIBRATION_ROUND3_HANDOFF.md)
- [ ] Re-run additive audit with new R proxy — if R shows d > 0.5 and low Φ correlation, keep 3D; else accept 2D
- [ ] Investigate Φ–D correlation (r=0.822): proxy entanglement or genuine 1D manifold?

## P0 — Manuscript: Cite MC Papers 1-4 as Foundation
- [ ] Update HIRM main paper: reframe multiplicative form as proven law (cite MC Paper 1 uniqueness proof)
- [ ] Add MC Paper 2 (information geometry) as theoretical basis for HIRM v2 axis discovery
- [ ] Add MC Paper 4 audit results as empirical validation of the form
- [ ] Revise R-dependent sections based on audit findings

## P1 — HIRM v2 Architecture
- [ ] RC-03: Information geometry axis discovery — Fisher metric on EEG data
- [ ] RC-04: Reinterpret C_critical as geometric property of manifold
- [ ] RC-05: Reframe 22 predictions — which survive without R?
- [ ] Cambridge 91-channel dataset: download and validate (richer manifold)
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
