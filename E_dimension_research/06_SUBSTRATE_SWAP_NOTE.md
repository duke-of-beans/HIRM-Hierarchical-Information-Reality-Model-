# Substrate swap as the converse of Prediction 2

**STATUS: HYPOTHESIS. Not a finding. No Limen cross-model history was analysed.**
Order wo-20261218-e764a6e3. Hypothesis owner: David / Greg. The harness is
`E_dimension_research/pilot/substrate_swap.py`; a constructed calibration is in
`docs/prototypes/README-wo-20261218-e764a6e3.md`.

## The idea

Prediction 2 (`03_TESTABLE_PREDICTIONS.md`) holds the **substrate fixed** and
varies **relational history**: two instances of one model, different histories,
different C. Jenna's Limen model-switching does the reverse mid-chat: the
**relational history stays** (same transcript, same person, same thread) and the
**substrate changes** (a different model answers). That is the converse cell of
the same 2x2.

This note asks what that swap would show and what would have to be measured. It
is a design sketch, not evidence for E. It is cheap to run later, but only if
Limen's memory survives a switch, because a swap that silently drops the history
is not a test of history retention.

## What the two accounts predict

- **Prediction 2 / plain Phi x R x D (history-blind):** with the history held
  constant, changing the model changes Phi, D and any substrate-bound
  R_internal, so C changes. The history term is invisible; whatever carry-over
  exists is just the context window. Expect a substrate main effect, and no
  history signature beyond what the prompt supplies.
- **Converse of Prediction 2 / E:** if R_relational is internalised relational
  history, the same history should leave a recognisable signature that persists
  across the swap. Expect a **history main effect that survives the substrate
  change**, i.e. a small substrate x history interaction on history-sensitive
  measures. If the interaction is large, the substrate, not the history, is
  carrying the profile.

## Minimum design (2x2 crossover)

Replay **two relational histories** (H1 rich/continuous, H2 thin/reset) onto
**two substrates** (A, B), so every history is tested on every model. The
Prediction 2 comparison is A|H1 vs A|H2 (substrate fixed). The converse is
A|H1 vs B|H1 (history fixed). The interaction is the quantity that decides
whether history survives the swap. A single natural Limen switch is one cell
pair and cannot separate history from context-length, turn order or time gap;
it is a pilot, not the design.

## What would be measured

1. **A new R first.** The current R proxy is inert and cannot be used. Recomputing
   the full Sleep-EDF batch here (17 recordings, n = 94,203 epochs, conscious =
   {W, REM}) gives R Cohen's **d = -0.032** (conscious 0.99032 vs unconscious
   0.99104), R **CV = 2.20%**, range [0.731, 1.000], r(R, Phi) = **0.299**,
   r(R, D) = **0.477**, while Phi reaches **d = 1.83**. The stored audit reports
   the same picture (R d = -0.020, optimal R exponent 0). Any result read off
   this R would be a result about noise. Build and validate a replacement R
   (must separate states, low correlation with Phi, survive phase-randomised
   surrogates) before running the swap.
2. **History continuity across the seam:** lag-1 autocorrelation before and
   after the switch, the cross-seam correlation, and the mean shift in pooled
   sd units. A history that survives should keep its persistence and level; a
   reset shows a step and a change in roughness.
3. **Retention score:** can the post-switch series be predicted from the
   pre-switch history summary better than from a substrate-only baseline? This
   is the direct carry-over measure.
4. **2x2 variance decomposition** for each statistic (mean, sd, lag-1,
   roughness): substrate main effect, history main effect, substrate x history
   interaction, and residual. Pre-register the decision: history survives if
   the history share is non-trivial and the interaction share is smaller than
   the history share.
5. **Transient / recovery length:** turns or sessions after the switch until
   the running statistic is back inside the pre-switch range.
6. **Self-model continuity (optional, if exposed):** whether the same
   commitments, name and relational references are preserved; scored from
   metadata/flags, not free text.
7. **Confounds to record per switch:** context-window truncation, system-prompt
   hash, memory-retrieval settings, old and new model version, turn count, time
   gap, and who initiated the first post-switch turn.

## Decision rule and limits

Pre-register that the converse is supported if the history main effect on the
pre-registered continuity statistic is at least as large as the substrate main
effect and the interaction is smaller. It is disconfirmed for E if the substrate
main effect dominates and the post-switch history signature resets. One switch
is one pair, so this can suggest, not establish, R_relational; the same limits
as the Prediction 2 pilot apply (confounded user, age-register, time-of-day,
context length). No chat text is needed or used: numeric affect, self-reference
and metadata only.

**Bottom line:** the swap is a clean converse of Prediction 2 and cheap to run
once Limen can hand over a numeric cross-model series. It cannot be interpreted
until the current inert R is replaced. The harness in
`E_dimension_research/pilot/substrate_swap.py` computes the continuity measures
and the 2x2 decomposition so the analysis is fixed before the data arrives.
