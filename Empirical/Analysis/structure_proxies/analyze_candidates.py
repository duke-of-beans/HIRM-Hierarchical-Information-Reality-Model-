"""Surrogate test table for candidate proxies (output of run_candidates.py --mode surrogate).

For each candidate: Spearman rho against stage level (W5 REM4 N1 3 N2 2 N3 1
N4 0) on real epochs and on each surrogate type, the share of that separation
a surrogate keeps, Cohen's d conscious {W, REM} vs unconscious {N2, N3, N4},
and the stage rho of the structure-only part (real minus ft_ind surrogate).

Pass rule (fixed before looking at results):
  1. separates stages on real data: |rho_real| >= 0.30
  2. drops on surrogates that keep the power spectrum: keeps <= 50% of
     rho_real on ft_ind AND on iaaft (signed ratio)
Cross-channel candidates also report ft_mv, which keeps linear coupling: a drop
there means the measure sees nonlinear coupling, not just coherence.
"""
import argparse, csv, json
from collections import defaultdict
from pathlib import Path
import numpy as np

LEVEL = {'W': 5, 'REM': 4, 'N1': 3, 'N2': 2, 'N3': 1, 'N4': 0}
KINDS = ['real', 'ft_ind', 'ft_mv', 'iaaft']
PAIR = {'wSMI', 'STE', 'GC'}


def ranks(x):
    o = np.argsort(x, kind='mergesort'); r = np.empty(len(x)); xs = x[o]; i = 0
    while i < len(x):
        j = i + 1
        while j < len(x) and xs[j] == xs[i]:
            j += 1
        r[o[i:j]] = 0.5 * (i + j - 1) + 1; i = j
    return r


def spearman(x, y):
    m = np.isfinite(x) & np.isfinite(y)
    return float(np.corrcoef(ranks(x[m]), ranks(y[m]))[0, 1])


def cohen(a, b):
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    p = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    return float((a.mean() - b.mean()) / p)


def load(d):
    rows = defaultdict(dict)
    metrics = None
    for f in sorted(Path(d).glob('SC*.csv')):
        for r in csv.DictReader(open(f)):
            if metrics is None:
                metrics = [k for k in r if k not in ('recording', 'epoch', 'time_s', 'stage_short', 'kind')]
            rows[(r['recording'], int(r['epoch']))][r['kind']] = r
    keys = sorted(rows)
    stage = np.array([rows[k]['real']['stage_short'] for k in keys])
    V = {kind: {m: np.array([float(rows[k][kind][m]) for k in keys]) for m in metrics} for kind in KINDS}
    return keys, stage, metrics, V


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    keys, stage, metrics, V = load(a.input)
    lv = np.array([LEVEL[s] for s in stage], float)
    con, unc = np.isin(stage, ['W', 'REM']), np.isin(stage, ['N2', 'N3', 'N4'])
    res = {'n_epochs': len(keys), 'n_recordings': len({k[0] for k in keys}), 'per_metric': {}}
    for m in metrics:
        e = {}
        for kind in KINDS:
            e[f'rho_{kind}'] = spearman(V[kind][m], lv)
            e[f'd_{kind}'] = cohen(V[kind][m][con], V[kind][m][unc])
        for kind in KINDS[1:]:
            e[f'kept_{kind}'] = e[f'rho_{kind}'] / e['rho_real']
        delta = V['real'][m] - V['ft_ind'][m]
        e['rho_structure_part'] = spearman(delta, lv)
        e['r_real_vs_ft_ind'] = float(np.corrcoef(V['real'][m], V['ft_ind'][m])[0, 1])
        e['pass'] = bool(abs(e['rho_real']) >= 0.30 and e['kept_ft_ind'] <= 0.5 and e['kept_iaaft'] <= 0.5)
        e['cross_channel'] = m in PAIR
        res['per_metric'][m] = e
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / 'candidate_summary.json').write_text(json.dumps(res, indent=1) + '\n')
    cols = ['metric', 'rho_real', 'rho_ft_ind', 'kept_ft_ind', 'rho_iaaft', 'kept_iaaft', 'rho_ft_mv', 'kept_ft_mv',
            'd_real', 'd_ft_ind', 'rho_structure_part', 'pass']
    with (out / 'candidate_table.csv').open('w', newline='') as fh:
        w = csv.writer(fh); w.writerow(cols)
        for m, e in res['per_metric'].items():
            w.writerow([m] + [round(e[c], 4) if isinstance(e[c], float) else e[c] for c in cols[1:]])
    print(f"{'metric':9s} {'rho':>6s} {'ftind':>6s} {'kept':>5s} {'iaaft':>6s} {'kept':>5s} {'ft_mv':>6s} {'kept':>5s} {'d':>6s} {'d_ft':>6s} {'rhoS':>6s} pass")
    for m, e in res['per_metric'].items():
        print(f"{m:9s} {e['rho_real']:6.3f} {e['rho_ft_ind']:6.3f} {e['kept_ft_ind']:5.2f} {e['rho_iaaft']:6.3f} {e['kept_iaaft']:5.2f} "
              f"{e['rho_ft_mv']:6.3f} {e['kept_ft_mv']:5.2f} {e['d_real']:6.2f} {e['d_ft_ind']:6.2f} {e['rho_structure_part']:6.3f} {e['pass']}")


if __name__ == '__main__':
    main()
