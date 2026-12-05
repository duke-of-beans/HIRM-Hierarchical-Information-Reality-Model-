"""Cheap, one-subject pre-check for R-proxy candidates, before a full re-audit.

Context: the canonical audit found R inert (d=-0.020, exponent 0). Permutation
entropy (PE) and recurrence determinism (RQA_DET) are candidate replacements.
Rather than rerunning all ~94K epochs, score both on ONE Sleep-EDF subject and
correlate them with the canonical Phi and D_eff proxies for the same epochs.
A candidate that already looks like a copy of Phi on one subject is not worth
a full audit; one that looks independent is.

Note: `../../Results/Structure_Proxies/README.md` already ran this exact
screen on 9 subjects (13,582 epochs) and found PE correlates ~0.87 and
RQA_DET ~-0.93 with Phi (both keep 96-97% of their stage separation under
phase-randomization surrogates, i.e. they read the same axis as Phi; only
Granger causality passed as a second axis). This script reproduces that check
cheaply on a single subject as a sanity gate, not a replacement for it.

Usage:
    python single_subject_proxy_check.py --subject SC4001 --per-stage 200 --out OUT.json

Needs numpy, scipy, mne, pandas, numba (same as run_candidates.py).
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'Code' / 'Core'))
sys.path.insert(1, str(HERE.parent))
sys.path.insert(2, str(HERE))
import phase_randomization as pr  # noqa: E402
import candidates as C  # noqa: E402

DATA = ROOT / 'Empirical' / 'Datasets' / 'physionet-sleep-data'
BATCH = ROOT / 'Empirical' / 'Results' / 'Sleep_EDF_Batch'

# Below this |Pearson r| with Phi, a candidate is loose enough from the
# canonical proxy to be worth a full surrogate test. This is a one-subject
# pre-filter, not the audit's own pass rule (stage rho + surrogate retention).
INDEPENDENCE_BAR = 0.5


def ranks(x):
    o = np.argsort(x, kind='mergesort')
    r = np.empty(len(x))
    xs = x[o]
    i = 0
    while i < len(x):
        j = i + 1
        while j < len(x) and xs[j] == xs[i]:
            j += 1
        r[o[i:j]] = 0.5 * (i + j - 1) + 1
        i = j
    return r


def pearson(x, y):
    return float(np.corrcoef(x, y)[0, 1])


def spearman(x, y):
    return float(np.corrcoef(ranks(x), ranks(y))[0, 1])


def batch_csv_path(subject):
    """Map a Sleep-EDF subject prefix (e.g. 'SC4001') to its canonical batch
    CSV (e.g. 'S000_R1.csv'), following the SC4<subject:2><night:1> naming
    used throughout structure_proxies/ (see run_candidates.py:batch_values)."""
    rid = subject + 'E'
    return BATCH / f'S{int(rid[3:5]):03d}_R{rid[5]}.csv'


def canonical_batch(subject):
    """Canonical batch Phi/D_eff keyed by rounded epoch start time."""
    f = batch_csv_path(subject)
    if not f.exists():
        raise FileNotFoundError(f'no canonical batch CSV for {subject}: {f}')
    with open(f) as fh:
        return {round(float(r['time']), 1): (float(r['Phi']), float(r['D_eff']))
                for r in csv.DictReader(fh)}


def stratified_sample(labels, per_stage, rng):
    by_stage = {}
    for i, lab in enumerate(labels):
        by_stage.setdefault(lab, []).append(i)
    pick = []
    for idx in by_stage.values():
        if len(idx) > per_stage:
            idx = sorted(rng.choice(idx, per_stage, replace=False).tolist())
        pick += idx
    pick.sort()
    return pick, {k: len(v) for k, v in by_stage.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--subject', default='SC4001', help="Sleep-EDF subject prefix, e.g. SC4001")
    ap.add_argument('--per-stage', type=int, default=200, help='max epochs sampled per sleep stage')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--out', default=None, help='optional path to write the JSON report')
    a = ap.parse_args()

    psg = DATA / f'{a.subject}E0-PSG.edf'
    hyp_matches = sorted(DATA.glob(f'{a.subject}E?-Hypnogram.edf'))
    if not psg.exists() or not hyp_matches:
        raise SystemExit(f'missing EDF/hypnogram for {a.subject} in {DATA}')
    hyp = hyp_matches[0]

    epochs, times, labels, _sf = pr.load_sleep_edf_epochs(str(psg), str(hyp))
    bv = canonical_batch(a.subject)

    rng = np.random.default_rng(a.seed)
    pick, stage_counts = stratified_sample(labels, a.per_stage, rng)

    pe, det, phi, d = [], [], [], []
    missing = 0
    for i in pick:
        key = round(float(times[i]), 1)
        if key not in bv:
            missing += 1
            continue
        ep = epochs[i]
        pe.append(float(np.mean([C.perm_entropy(ep[c]) for c in C.EEG])))
        det.append(float(np.mean([C.rqa_det(ep[c]) for c in C.EEG])))
        p, dd = bv[key]
        phi.append(p)
        d.append(dd)

    pe, det, phi, d = (np.array(v) for v in (pe, det, phi, d))
    corr = {
        'PE_vs_Phi': {'pearson': pearson(pe, phi), 'spearman': spearman(pe, phi)},
        'PE_vs_D': {'pearson': pearson(pe, d), 'spearman': spearman(pe, d)},
        'RQA_DET_vs_Phi': {'pearson': pearson(det, phi), 'spearman': spearman(det, phi)},
        'RQA_DET_vs_D': {'pearson': pearson(det, d), 'spearman': spearman(det, d)},
    }
    independent = [name for name, vs_phi in (('PE', corr['PE_vs_Phi']), ('RQA_DET', corr['RQA_DET_vs_Phi']))
                   if abs(vs_phi['pearson']) < INDEPENDENCE_BAR]

    out = {
        'subject': a.subject,
        'n_epochs_scored': int(len(pe)),
        'n_epochs_missing_canonical_match': missing,
        'stage_counts_in_recording': stage_counts,
        'correlations': corr,
        'independence_bar_abs_pearson_vs_Phi': INDEPENDENCE_BAR,
        'independent_enough_for_full_audit': independent,
    }
    print(json.dumps(out, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(out, indent=1) + '\n')
    return out


if __name__ == '__main__':
    main()
