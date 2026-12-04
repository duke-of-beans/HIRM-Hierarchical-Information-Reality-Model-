# Research note: does arXiv 2611.38605 name a usable second replication dataset?

**wo-20261204-0c6e0f2a** — 2026-12-04

## Paper

arXiv:2611.38605v1 [cs.CV], 28 Nov 2026. "A Unified Framework for EEG–Video
Emotion Recognition with Brain Anatomy and Temporal Priors" (EVER). Kim,
Yoon, Jeong, Saghinadze, Shi, Cho, Brémond, Park. Graph-based fusion of
multi-channel EEG (BAR-GCN, anatomically grouped into 10-20 regions) with
video clip sequences (Video Clip Gaussian temporal prior), benchmarked
against 12 unimodal/multimodal baselines.

## EEG datasets it uses

| | MDMER (Yang et al. 2024, *Sci. Data* 11:847) | Emognition (Saganowski et al. 2022, *Sci. Data* 9:158) |
|---|---|---|
| Participants | 73 total (58 train / 15 eval) | 37 total (29 train / 8 eval) |
| Paired EEG-video samples (EVER's split) | 2.3K: 1.8K train / 475 eval | 404: 319 train / 85 eval |
| EEG channels | 18 | 4 |
| Channel → 10-20 region mapping (EVER Table A14) | Frontal 7, Temporal 2, Central 3, Parietal 3, Occipital 3 (sums to 18, all 5 canonical regions populated) | Frontal 2, Temporal 2 (sums to 4; only 2 of 5 regions populated — consistent with a 4-electrode consumer band, e.g. Muse-style AF7/AF8 + TP9/TP10) |
| Video | 30 fps, 640×480 | 60 fps (294 samples) or 30 fps (110 samples), 1080×1920 |
| Labels | Self-assessed valence, arousal, dominance, 9-point scale; EVER uses valence+arousal, discretized to 5 classes ({1,2},{3,4},{5},{6,7},{8,9}) | Self-assessed valence, arousal, motivation, 9-point scale; same 5-class discretization in EVER |
| Stimulus / state | 32 emotion-eliciting video clips, participants awake throughout | Affective multimedia stimuli, participants awake throughout |
| Access terms | Public per *Scientific Data* publication norms, but EVER does not state the license/EULA text, and the dataset bundles identifiable facial video, so a registration or data-use agreement at the dataset's own host is likely. Not confirmed here — would need to check the *Scientific Data* paper's Data Availability section directly. | Same caveat: public per *Scientific Data*, exact access/license terms not stated in EVER, facial video likely gates it behind a request/agreement. Not confirmed here. |

## Can either rerun the Phi/D additive audit?

**No.** The audit (`Empirical/Analysis/mc_additive_audit.js`, built on
`Empirical/Analysis/sleep_edf_validation.py`) needs two things: (1) at least
3 neural channels for a non-degenerate geometric Phi (Sleep-EDF itself only
used 2 EEG + 1 EOG), and (2) an independent ordinal/binary ground truth for
*level of consciousness* — Sleep-EDF supplies this as sleep stage, ranked
Wake > REM > N1 > N2 > N3 > N4 and collapsed to conscious {W, R} vs.
unconscious {N2, N3, N4}.

MDMER (18 ch) and Emognition (4 ch) both clear the channel floor. Neither
clears the label requirement: both datasets record fully awake,
continuously conscious participants watching emotional stimuli. The only
annotations are self-reported valence/arousal/dominance/motivation — an
affect axis, not a consciousness-level axis. There is no sleep stage,
anaesthesia depth, or disorder-of-consciousness label in either dataset, so
there is nothing to rank epochs against for the audit's core comparison
(does Phi/D/R predict the *consciousness* ordering better additively or
multiplicatively). Relabeling low-arousal trials as "less conscious" would
test a different, much weaker hypothesis than the one the audit was built
for, and isn't something this paper's annotations support.

## Bottom line for Greg's hypothesis

The hypothesis — that a new EEG+video emotion paper would name public,
awake, labelled datasets suitable for testing Phi's dominance outside sleep
— is only half right. The datasets are public, awake, and labelled, exactly
as guessed. But the labels are emotion labels, not consciousness-level
labels, which is the one thing the HIRM additive audit actually needs. This
paper does not supply the second replication dataset the backlog is
looking for.
