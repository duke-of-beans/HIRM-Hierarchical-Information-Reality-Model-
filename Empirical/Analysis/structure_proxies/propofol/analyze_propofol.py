"""Surrogate table and mult vs add audit for run_propofol.py output.

Depth: baseline 0, mild 1, moderate 2 (recovery is reported but kept out of
the depth correlation, because by then propofol is still in the blood but
behaviour has recovered). Pass rule as on Sleep-EDF: |Spearman rho| >= 0.30
against depth on real epochs, and at most 50% of it kept on ft_ind and iaaft
surrogates. Audit: baseline vs moderate, components oriented so higher means
less sedated, min-max and rank scaling, best single threshold, and
leave-one-participant-out logistic regression.
"""
import argparse, csv, json, sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _venv  # noqa: E402
_venv.activate_from_argv()  # optional --venv DIR, before numpy/scipy load
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analyze_candidates import spearman, cohen, ranks  # noqa: E402
from audit_with_candidates import best_threshold, loso_balanced  # noqa: E402

DEPTH = {1: 0, 2: 1, 3: 2}
META = ('file', 'participant', 'level', 'hitrate', 'epoch', 'kind')


def load(d):
    rows = defaultdict(dict)
    metrics = None
    for f in sorted(Path(d).glob('*.csv')):
        for r in csv.DictReader(open(f)):
            metrics = metrics or [k for k in r if k not in META]
            rows[(r['file'], int(r['epoch']))][r['kind']] = r
    return rows, metrics


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rows, metrics = load(a.input)
    # a metric with no variance on real epochs carries no information; report and drop it
    real_sd = {m: np.nanstd([float(v['real'][m]) for v in rows.values()]) for m in metrics}
    constant = [m for m in metrics if not real_sd[m] > 0]
    metrics = [m for m in metrics if m not in constant]
    keys = sorted(rows)
    kinds = sorted({k for v in rows.values() for k in v} - {'real'})
    level = np.array([int(rows[k]['real']['level']) for k in keys])
    part = np.array([rows[k]['real']['participant'] for k in keys])
    val = lambda kind, m: np.array([float(rows[k][kind][m]) if kind in rows[k] else np.nan for k in keys])
    dm = np.isin(level, list(DEPTH)); depth = np.array([DEPTH.get(l, -1) for l in level], float)
    res = {'n_epochs': len(keys), 'n_participants': int(len(set(part))), 'per_level_epochs': {int(l): int((level == l).sum()) for l in np.unique(level)},
           'constant_metrics_dropped': constant, 'per_metric': {}}
    for m in metrics:
        e = {}
        for kind in ['real'] + kinds:
            v = val(kind, m)
            e[f'rho_depth_{kind}'] = spearman(v[dm], depth[dm])
            e[f'd_baseline_vs_moderate_{kind}'] = cohen(v[level == 1], v[level == 3])
        for kind in kinds:
            e[f'kept_{kind}'] = e[f'rho_depth_{kind}'] / e['rho_depth_real']
        e['pass'] = bool(abs(e['rho_depth_real']) >= 0.30 and all(e.get(f'kept_{k}', 1) <= 0.5 for k in ('ft_ind', 'iaaft')))
        res['per_metric'][m] = e
    passing = [m for m in metrics if res['per_metric'][m]['pass']]
    # audit
    X = {m: val('real', m) for m in metrics}
    lab = np.isin(level, [1, 3]); y = (level[lab] == 1).astype(int)
    orient = {m: (1 if res['per_metric'][m]['rho_depth_real'] <= 0 else -1) for m in metrics}  # higher = less sedated
    mm = lambda v: (v - v.min()) / (v.max() - v.min())
    N = {m: mm(orient[m] * X[m][lab]) for m in metrics}
    NR = {m: ranks(orient[m] * X[m][lab]) / lab.sum() for m in metrics}
    def models(parts):
        return {'mult': best_threshold(np.prod([N[p] for p in parts], 0), y), 'add': best_threshold(np.mean([N[p] for p in parts], 0), y),
                'mult_rank': best_threshold(np.prod([NR[p] for p in parts], 0), y), 'add_rank': best_threshold(np.mean([NR[p] for p in parts], 0), y)}
    base = [b for b in ('LZC_mean', 'SpecEnt_mean') if b in metrics]
    audit = {'majority_baseline_pct': round(100 * max(y.mean(), 1 - y.mean()), 2), 'passing': passing,
             'models': {'LZC_mean (Phi kernel)': {'single': best_threshold(N['LZC_mean'], y)}, 'LZC x SpecEnt (Phi x D)': models(base)}}
    for m in passing:
        audit['models'][f'LZC x {m}'] = models(['LZC_mean', m])
        audit['models'][f'LZC x SpecEnt x {m}'] = models(base + [m])
    Z = np.column_stack([X[m][lab] for m in metrics]); col = {m: i for i, m in enumerate(metrics)}
    loso = {'LZC_mean': loso_balanced(Z[:, [col['LZC_mean']]], y, part[lab]),
            'LZC+SpecEnt': loso_balanced(Z[:, [col[b] for b in base]], y, part[lab])}
    for m in passing:
        loso[f'LZC+{m}'] = loso_balanced(Z[:, [col['LZC_mean'], col[m]]], y, part[lab])
        loso[f'LZC+SpecEnt+{m}'] = loso_balanced(Z[:, [col[b] for b in base] + [col[m]]], y, part[lab])
    audit['loso_balanced_accuracy_pct'] = loso
    Rs = np.corrcoef(np.column_stack([ranks(X[m]) for m in metrics]), rowvar=False)
    audit['spearman_matrix'] = {m: {n: round(float(Rs[i, j]), 3) for j, n in enumerate(metrics)} for i, m in enumerate(metrics)}
    audit['pca_spearman_eigenvalues'] = [round(float(v), 3) for v in np.sort(np.linalg.eigvalsh(Rs))[::-1]]
    res['audit'] = audit
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / 'propofol_summary.json').write_text(json.dumps(res, indent=1) + '\n')
    for m, e in res['per_metric'].items():
        kept = ' '.join(f"{k} {e[f'kept_{k}']:.2f}" for k in kinds)
        print(f"{m:13s} rho {e['rho_depth_real']:6.3f}  {kept}  pass {e['pass']}")
    print(json.dumps(audit['loso_balanced_accuracy_pct']))


if __name__ == '__main__':
    main()
