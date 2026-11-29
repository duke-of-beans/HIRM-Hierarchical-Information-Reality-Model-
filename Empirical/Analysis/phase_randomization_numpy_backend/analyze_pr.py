"""Summarise phase-randomization runs: real vs surrogate per stage, and whether
stage separation survives on surrogates."""
import argparse, csv, json
from collections import defaultdict
from pathlib import Path
import numpy as np

ORDER = ['W', 'REM', 'N1', 'N2', 'N3', 'N4']
LEVEL = {'W': 5, 'REM': 4, 'N1': 3, 'N2': 2, 'N3': 1, 'N4': 0}
METRICS = ['Phi', 'D_eff', 'R_obs']


def ranks(x):
    o = np.argsort(x, kind='mergesort'); r = np.empty(len(x)); xs = x[o]; i = 0
    while i < len(x):
        j = i + 1
        while j < len(x) and xs[j] == xs[i]:
            j += 1
        r[o[i:j]] = 0.5 * (i + j - 1) + 1; i = j
    return r


def cohen(a, b):
    p = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return float((a.mean() - b.mean()) / p)


ap = argparse.ArgumentParser()
ap.add_argument('--input', required=True)
ap.add_argument('--out', required=True)
a = ap.parse_args()
real, sur = {}, defaultdict(list)
for f in sorted(Path(a.input).glob('SC*.csv')):
    for r in csv.DictReader(open(f)):
        key = (r['recording'], int(r['epoch']))
        vals = {m: float(r[m]) for m in METRICS}
        if r['kind'] == 'real':
            real[key] = (r['stage_short'], vals)
        else:
            sur[key].append(vals)
keys = sorted(real)
stage = np.array([real[k][0] for k in keys])
R = {m: np.array([real[k][1][m] for k in keys]) for m in METRICS}
S = {m: np.array([np.mean([s[m] for s in sur[k]]) for k in keys]) for m in METRICS}
S1 = {m: np.array([sur[k][0][m] for k in keys]) for m in METRICS}  # one surrogate: same noise level as real
lv = np.array([LEVEL[s] for s in stage])
rows = []
for st in ORDER:
    msk = stage == st
    row = {'stage': st, 'n_epochs': int(msk.sum())}
    for m in METRICS:
        row[f'{m}_real'] = float(R[m][msk].mean()); row[f'{m}_surrogate'] = float(S[m][msk].mean())
        row[f'{m}_pct_change'] = 100 * (row[f'{m}_surrogate'] - row[f'{m}_real']) / row[f'{m}_real']
    rows.append(row)
con, unc = np.isin(stage, ['W', 'REM']), np.isin(stage, ['N2', 'N3', 'N4'])
summary = {'n_recordings': len({k[0] for k in keys}), 'n_epochs': len(keys),
           'n_surrogates_per_epoch': int(np.median([len(sur[k]) for k in keys])), 'per_metric': {}}
for m in METRICS:
    summary['per_metric'][m] = {
        'spearman_vs_stage_real': float(np.corrcoef(ranks(R[m]), ranks(lv))[0, 1]),
        'spearman_vs_stage_surrogate': float(np.corrcoef(ranks(S[m]), ranks(lv))[0, 1]),
        'cohens_d_W_vs_N3N4_real': cohen(R[m][stage == 'W'], R[m][np.isin(stage, ['N3', 'N4'])]),
        'cohens_d_W_vs_N3N4_surrogate': cohen(S[m][stage == 'W'], S[m][np.isin(stage, ['N3', 'N4'])]),
        'cohens_d_conscious_vs_unconscious_real': cohen(R[m][con], R[m][unc]),
        'cohens_d_conscious_vs_unconscious_surrogate': cohen(S[m][con], S[m][unc]),
        'spearman_vs_stage_single_surrogate': float(np.corrcoef(ranks(S1[m]), ranks(lv))[0, 1]),
        'cohens_d_W_vs_N3N4_single_surrogate': cohen(S1[m][stage == 'W'], S1[m][np.isin(stage, ['N3', 'N4'])]),
        'pearson_real_vs_surrogate_per_epoch': float(np.corrcoef(R[m], S[m])[0, 1]),
        'mean_abs_pct_change_per_epoch': float(np.mean(np.abs(S[m] - R[m]) / np.abs(R[m])) * 100),
    }
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
with (out / 'stage_comparison.csv').open('w', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
(out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
for r in rows:
    print(r['stage'], r['n_epochs'], *[f"{m} {r[m+'_real']:.3f}->{r[m+'_surrogate']:.3f} ({r[m+'_pct_change']:+.1f}%)" for m in METRICS])
print(json.dumps(summary, indent=2))
