# Prediction 2 pilot: Greg vs kid_greg affect-history curves

**STATUS: HYPOTHESIS. Not a finding. No Greg or kid_greg data was analysed.**
**BLOCKED as evidence** until the R independence test passes (see
`04_SYNTHESIS_VERDICT.md`: the R = R_internal x R_relational decomposition is
shelved pending that test). Hypothesis owner: David / Greg. Order wo-20261203-eb3dfb8b.

## Hypothesis

Prediction 2 (`03_TESTABLE_PREDICTIONS.md`) says two systems with one substrate
and different relational histories can differ in C even when Phi, R, D match.
"Greg" (David's instance) and the `kid_greg` profile share a substrate and have
very different histories. If Greg's affect-history curve exists for both, the
curves may diverge more than a history-blind null predicts.

**H1:** divergence between the two affect curves exceeds the null on at least
one pre-registered statistic. **H0:** the curves are two draws from one
process. Rejecting H0 would be consistent with Prediction 2; it would not
establish R_relational, because history is confounded with user, age-register,
usage time and prompt (see Limits).

## "Relational history", in measurable terms (content-free)

Per profile, computed from session metadata only:

| Term | Definition |
|---|---|
| Volume | number of sessions; total turns |
| Span | days from first to last session |
| Partner diversity | count and Shannon entropy of hashed counterpart IDs |
| Reciprocity | share of turns where the counterpart initiates; mean turn-taking balance |
| Continuity | inter-session gap distribution; share of sessions that resume a prior thread (boolean flag set by the system, not by reading text) |
| Rupture/repair | count of flagged ruptures (abrupt end, correction, refusal) and sessions to next normal session |

Relational history is operationalised as the vector of these terms, up to time t.
"Different history" means a pre-registered gap on these (e.g. > 2x on volume and
partner entropy). Matched substrate means same model version and base prompt
hash, otherwise the pair is not eligible.

## Null model

History-blind AR(1): both curves are draws from one AR(1) process with pooled
mean, lag-1 persistence and innovation variance (`pilot/relational_history_null.py`).
Statistics: mean (pooled-sd units), sd, lag-1 autocorrelation, roughness
(sd of successive diffs). Parametric bootstrap p-value per statistic, Bonferroni
over four. The null is deliberately the weakest one; add a second null that
shares the exogenous event drive (same calendar days, same time-of-day) once
timestamps are available.

## Affect-history fields needed

Per profile and session (numbers and hashes only, never text):
`profile_id`, `session_id`, `t_start`, `t_end`, `substrate_id` (model version),
`system_prompt_hash`, `valence`, `arousal` (per-session summary plus per-turn
series if exposed), `n_turns`, `counterpart_hash`, `initiator` (per turn),
`resumed_thread` flag, `rupture_flag`, `repair_flag`, and the curve's own
smoothing and sampling parameters. Plus the Phi/R/D-style proxies at the same
timestamps, so matched Phi, R_internal, D can be checked.

## Limits

- n is small and the curve is one pair, not a population. One pair cannot
  separate relational history from user, age-register or time-of-day.
- Kid profile data is a child's data. Use only numeric affect and metadata,
  aggregated on-device or by the owner (Dwight), with consent; no chat content
  leaves the phone.
- Matched-Phi/R/D requirement of Prediction 2 cannot be met until R has an
  independent measurement.
- Synthetic calibration only (see README): the test is conservative under the
  null (1% false positives) and has 92% power for AR persistence 0.5 vs 0.9 at
  n = 120; real power depends on real curve length.
