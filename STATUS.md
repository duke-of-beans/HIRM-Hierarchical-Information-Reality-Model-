
---

## ARCHITECTURAL RECKONING — Added 2026-05-31, UPDATED 2026-07-07

**Source:** Multiplicative Composition research (axiomatic proof, 8-domain validation, information geometry derivation)
**Update source:** MC Paper 4 Additive Audit applied to Sleep-EDF data (94,182 epochs, 9 subjects)

**Status:** P0 — audit results now in hand. R dimension resolution is the critical path.

### The Problem

The multiplicative composition results validate HIRM's form but challenge its specific architecture. The equation is right. The axes and exponents need updating.

### Required Changes — STATUS AFTER AUDIT

**RC-01: Fit exponents empirically. ✅ DONE (2026-07-07)**
Best fit: Φ^2.0 × R^0.0 × D^0.2 (ρ = 0.804). Unit exponents Φ¹ × R¹ × D¹ score ρ = 0.778 — 2.6 points worse. Previous estimate of Φ^0.8 × R^0.05 × D^0.4 was from smaller analysis; full audit confirms R exponent ≈ 0.

**RC-02: Evaluate R's independence. ✅ DONE (2026-07-07)**
**Result: R is INERT with current proxy.**
- Cohen's d = −0.020 (zero) between conscious and unconscious states
- R_obs mean: conscious = 0.9903, unconscious = 0.9908 (identical)
- Optimal exponent = 0.0 across all model types
- R ↔ Φ correlation: r = 0.30 (moderate, not independent)
- NOTE: Previous STATUS.md stated "Cohen's d = 1.29" — this was from a smaller analysis. The full 94K-epoch batch shows d ≈ 0. The previous value may have been from a single subject or from R_theory (which has an artificial 2× multiplier inflating apparent variance).

**RC-03: Invert the construction method. ⏳ PENDING**
Still needed. Paper 2's information geometry approach: discover axes from Fisher metric on EEG data.

**RC-04: Reinterpret C_critical. ⏳ PENDING**
C_raw ranges 10–46 across stages. The predicted C_critical = 8.3 bits falls below even N4 (C_raw ≈ 10.4). Calibration mismatch remains.

**RC-05: Reframe the 22 predictions. ⏳ PARTIALLY DONE**
Form-dependent predictions (zero-collapse, phase transitions, cliff degradation): STRENGTHENED by audit.
R-dependent predictions: NEED REVISION (R as measured does nothing).
Multiplicative beats additive in binary classification: 82.9% vs 80.1%.

### Additional Finding: Φ–D Correlation

Φ ↔ D correlation = 0.822. This means the two "useful" dimensions are themselves measuring nearly the same thing. With current proxies, the consciousness manifold is approximately 1-dimensional (Φ alone achieves ρ = 0.807, matching any combination).

Three interpretations:
1. Consciousness really is 1D (integration is all that matters)
2. The proxies are entangled (LZC for Φ and spectral entropy for D measure overlapping signal properties)
3. Sleep-EDF data lacks the state diversity to reveal independent axes (need anesthesia, psychedelic, or pathological data)

### What HIRM v2 Looks Like

"The multiplicative form is the unique composition function for emergence (proven axiomatically, derived from information geometry, validated across 8 domains). Consciousness is one instance. The dimensions are empirical coordinates on the consciousness manifold, identified by maximizing the Fisher information structure of neural data. The exponents are fitted, not assumed. The critical threshold is a geometric property of the manifold."

### Full Audit Results

See: `Empirical/Results/MC_Additive_Audit/ADDITIVE_AUDIT_REPORT.md`

### Dependencies
- Multiplicative composition Paper 1 on arXiv (establishes the general result HIRM cites)
- Better R measure (permutation entropy, recurrence determinism, or transfer entropy) OR decision to drop R
- Φ–D decorrelation: need to determine if these are genuinely different constructs or proxy artifacts
- Deep sedation EEG data (propofol with actual LOC) for cliff-vs-slope test
- Cambridge 91-channel high-density dataset for richer manifold estimation

### Papers Affected
- HIRM main paper: major revision (reframe as MC application, cite Papers 1-4, update exponents)
- Simulation paper: exponent update + R removal or replacement
- Empirical predictions paper: R-specific predictions revisited
