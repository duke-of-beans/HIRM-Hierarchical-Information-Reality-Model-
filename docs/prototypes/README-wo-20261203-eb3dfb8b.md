# Prediction 2 pilot: relational history null model (wo-20261203-eb3dfb8b)

**HYPOTHESIS ONLY.** Greg and kid_greg may be a free test of Prediction 2
(same substrate, different relational history). This stays blocked as evidence
until R passes its independence test. No Greg or kid_greg data exists in this
repo, so nothing real was analysed. No child chat content is used or needed.

## What was built

- `E_dimension_research/05_PREDICTION2_PILOT_NOTE.md` - one-page note: defines
  relational history as a content-free metadata vector, names the null model,
  lists the affect-history fields needed.
- `E_dimension_research/pilot/relational_history_null.py` - numpy-only. Takes
  two numeric affect series, compares mean / sd / lag-1 / roughness, and gets
  p-values from a parametric bootstrap under a pooled AR(1) null.
- `E_dimension_research/pilot/test_relational_history_null.py` - 6 tests.
- `docs/prototypes/RESULT-0beeb6c1df32.json` - result (`ran: false`, see below).

No UI, no `.tsx`/`.css`, nothing wired into other code.

## How to try it

```bash
python3 -m pytest E_dimension_research/pilot -q -p no:cacheprovider
python3 E_dimension_research/pilot/relational_history_null.py --demo
python3 E_dimension_research/pilot/relational_history_null.py --a greg.json --b kid.json
```

`--a/--b` take a JSON list of numbers (or `{"series": [...]}`), e.g. per-session
valence. Only numbers; never pass text.

## Synthetic calibration (not real data)

n = 120 points, 200 reps, 200 bootstraps: false-positive rate 0.01 (conservative
because of Bonferroni and a pooled fit); power 0.92 for AR(1) persistence 0.5 vs
0.9. This shows the harness works; it says nothing about Greg or kid_greg.

## What I would do next

1. Get the numeric affect-history export from Greg and (owner-consented, numbers
   only) kid_greg, and run the `--a/--b` command. Needs Dwight's consent.
2. Add a second null that shares the exogenous event drive (same calendar days).
3. Wait for the R independence test before reading any divergence as support
   for E.
