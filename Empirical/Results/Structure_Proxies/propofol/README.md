# Propofol sedation, 91 channels: surrogate test and audit (Cambridge, Chennu et al. 2016)

Run 2026-11-30 on 73 of the 80 recordings (19 of 20 people; the last 7 files
are still being scored on G7 and will be folded in). Each person was recorded
at baseline, mild sedation, moderate sedation and recovery. Depth is coded
baseline 0, mild 1, moderate 2; recovery is left out of the depth correlation.
Twelve 10 s epochs per recording, each scored real and on the same three
surrogate types, with the same pass rule as Sleep-EDF (see `../README.md`).

## In plain terms

- Nothing passes. No measure both tracks sedation depth (|rho| >= 0.30) and
  loses that tracking on surrogates.
- Granger coupling is again the nearest miss, and again the only measure that
  loses a large share of its separation on surrogates (it keeps about half).
  Here it is coupling between eight electrode regions. As in deep sleep, it
  rises with sedation.
- The single-channel measures read power, as on Sleep-EDF. LZC and spectral
  entropy keep 95% to 99% of their tracking on surrogates. Both rise with
  propofol at these doses, which may reflect the extra fast (beta) activity
  often seen under light propofol sedation.
- wSMI and spatiotemporal LZ, the two "integration" measures built for 91
  channels, track depth weakly (|rho| about 0.2 to 0.25) and do so at least as
  well on surrogates, so what they pick up here is spectral.
- Comparing each person only with themselves raises LZC's tracking to 0.41,
  but it still keeps 95% on surrogates, and Granger stays at about 0.21.
- Multiplicative vs additive is again a tie: within 1 point either way, and
  which one leads depends on the scaling.
- The one lead is in the people who stopped responding. At moderate
  sedation 7 of 18 people lost most of their responses (hit rate 0 to 21 of
  40) while 11 kept near their baseline. In the 7, spatiotemporal LZ drops
  (within-person rho -0.26) and that drop is gone on surrogates (it keeps 9%
  to 13%): a structural loss of diversity across the scalp, the direction an
  integration/differentiation axis should move. In the 11 who stayed
  responsive, LZs moves only with the spectrum. This is a post-hoc split of 7
  people with an effect below the 0.30 bar, so it is a lead to test, not a
  result.
- This dataset is mild to moderate sedation with no full loss of
  consciousness, which is where the theory's predictions are sharpest.

## Surrogate test

876 real epochs (baseline 228, mild 216, moderate 216, recovery 216). All
multichannel measures use all 91 channels: wSMI is the median over electrode
pairs at least 6 cm apart (3,388 pairs, tau 32 ms); GC is regional Granger
causality between 8 k-means electrode regions (order 25, 100 ms); LZs
binarises each channel's Hilbert amplitude and compares the compressed size of
the whole channel-by-time matrix with a time-shuffled copy.

| Measure | rho depth | kept on ft_ind | kept on IAAFT | kept on ft_mv | d baseline vs moderate | within-person rho | within-person kept on ft_ind | same direction | Pass |
|---|---|---|---|---|---|---|---|---|---|
| LZC_mean | 0.277 | 95% | 95% | 95% | -0.58 | 0.414 | 95% | 12/18 | no |
| SpecEnt_mean | 0.274 | 99% | 99% | 99% | -0.47 | 0.331 | 101% | 13/18 | no |
| PE_mean | 0.060 | 61% | 101% | 54% | -0.12 | 0.059 | 85% | 10/18 | no |
| wSMI_global | -0.186 | 202% | 204% | 107% | 0.51 | -0.214 | 202% | 12/18 | no |
| GC_regional | 0.230 | 51% | 76% | 39% | -0.57 | 0.213 | 55% | 13/18 | no (nearest miss) |
| LZs | -0.248 | 118% | 120% | 116% | 0.53 | -0.258 | 124% | 11/18 | no |

Positive rho means the measure rises with sedation. d is baseline minus
moderate, so negative d also means it rises. "Within-person" columns rank each
measure and depth inside each person before pooling; "same direction" counts
the people whose moderate-minus-baseline median moves the group's way (18
people have both levels). The within-person columns and the behavioural
hit-rate check are exploratory, added after the fixed pass rule; hit rate is
unrelated to every measure (|rho| <= 0.30, PE highest).

## Responders vs non-responders (exploratory)

Split after the fact by hit rate at moderate sedation: at or below 25 of 40
(7 people: 0, 1, 3, 6, 12, 15, 21) vs above (11 people: 33 to 39; the
moderate-level hit rates have a gap between 21 and 33). Within-person rho for
baseline (0) vs moderate (1):

| Measure | Lost responsiveness: rho | kept ft_ind | kept IAAFT | Stayed responsive: rho | kept ft_ind | kept IAAFT |
|---|---|---|---|---|---|---|
| LZC_mean | -0.267 | 114% | 111% | 0.836 | 95% | 96% |
| SpecEnt_mean | -0.249 | 100% | 100% | 0.743 | 100% | 100% |
| PE_mean | -0.390 | 61% | 73% | 0.263 | 74% | 100% |
| wSMI_global | -0.144 | 289% | 277% | -0.323 | 191% | 187% |
| GC_regional | 0.103 | -12% | 118% | 0.353 | 72% | 83% |
| LZs | -0.261 | 9% | 13% | -0.294 | 194% | 202% |

LZC and spectral entropy go up in people who stay responsive and down in
people who stop, and both follow the spectrum either way. Only LZs in the
non-responders, and partly PE, behave like structure measures.

## Audit

Baseline vs moderate, 444 epochs, best single threshold, components oriented
so higher means less sedated; majority baseline 51.4%.

| Model | Mult | Add | Mult, rank-norm | Add, rank-norm |
|---|---|---|---|---|
| LZC alone | 67.3 | | | |
| LZC x SpecEnt (Phi x D) | 69.4 | 69.1 | 69.0 | 69.0 |
| LZC x GC (near miss, exploratory) | 68.1 | 68.7 | 68.7 | 68.4 |
| LZC x SpecEnt x GC (exploratory) | 70.5 | 70.2 | 69.9 | 69.8 |

Leave-one-person-out logistic regression, balanced accuracy on held-out
people: LZC 65.4%, LZC + SpecEnt 60.5%, LZC + GC 67.1%, LZC + SpecEnt + GC
64.7%.

Axes: Spearman matrix eigenvalues for the six measures are 2.21, 1.32, 0.98,
0.71, 0.68, 0.11. LZC, spectral entropy and PE form one power/complexity axis
(LZC-SpecEnt 0.87). wSMI, GC and LZs barely correlate with it or with each
other (|r| at most about 0.3), but none of them tracks depth well, so they add
directions to the measure space without adding a consciousness axis.

`propofol_summary.json` has the fixed-rule numbers;
`propofol_within_person.json` has the exploratory within-person,
hit-rate, responder-split and near-miss audit numbers; `runs/` has one CSV per
recording (every epoch, real and surrogates).

## What this adds for HIRM

- Two datasets, two kinds of reduced consciousness, same picture: the
  standard proxies read power, and the only consistent structural signal is
  linear coupling that rises as consciousness falls.
- With more channels the nonlinear integration measures did not appear. That
  makes "integration measured from spontaneous resting EEG" a weak basis for an
  HIRM axis at these depths of sedation.
- The multiplicative form is still untested: neither dataset separates it from
  additive.

## Reproduce

From the repo root (data unzipped from the Cambridge repository; the scoring run needs
mne and pymatreader, the analysis only numpy and scipy):

    python Empirical/Analysis/structure_proxies/propofol/run_propofol.py --data <unzipped dir> --out Empirical/Results/Structure_Proxies/propofol/runs --per-file 12 --procs 1
    python Empirical/Analysis/structure_proxies/propofol/analyze_propofol.py --input Empirical/Results/Structure_Proxies/propofol/runs --out Empirical/Results/Structure_Proxies/propofol
    python Empirical/Analysis/structure_proxies/propofol/explore_propofol.py --input Empirical/Results/Structure_Proxies/propofol/runs --out Empirical/Results/Structure_Proxies/propofol --near-miss GC_regional

Scoring takes about 70 s per recording on one core-limited job; run one job
at a time on a shared machine, or cap threads with --threads N.
