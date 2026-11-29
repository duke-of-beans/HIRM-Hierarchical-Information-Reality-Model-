"""Multiplicative vs additive audit, rerun with candidate structure proxies.

Input: run_candidates.py --mode audit output (real epochs, candidates plus the
canonical batch Phi, D_eff, R_obs for the same epochs).

Keeps the audit's own definitions (MC_Additive_Audit / the MC repo's faithful
recompute): min-max normalised components, C_mult = product, C_add = mean,
conscious {W, REM} vs unconscious {N2, N3, N4}, N1 excluded, best single
threshold. One change is needed for new axes: each component is oriented so
that higher means more conscious (sign of its Spearman rho with stage) before
normalising, because a product of a component that falls with consciousness is
meaningless.

Adds what the original audit lacked:
  * the same mult vs add comparison with rank (percentile) normalisation
  * balanced accuracy and the majority baseline next to raw accuracy
  * leave-one-subject-out logistic regression, Phi alone vs Phi + candidate,
    so "adds information" is tested on held-out people
  * correlation matrix and PCA of the components: how many independent axes
"""
import argparse, csv, json
from pathlib import Path
import numpy as np

LEVEL = {'W': 5, 'REM': 4, 'N1': 3, 'N2': 2, 'N3': 1, 'N4': 0}


def ranks(x):
    o = np.argsort(x, kind='mergesort'); r = np.empty(len(x)); xs = x[o]; i = 0
    while i < len(x):
        j = i + 1
        while j < len(x) and xs[j] == xs[i]:
            j += 1
        r[o[i:j]] = 0.5 * (i + j - 1) + 1; i = j
    return r


def spearman(x, y):
    return float(np.corrcoef(ranks(x), ranks(y))[0, 1])


def best_threshold(v, y):
    o = np.argsort(v, kind='mergesort'); vs, ys = v[o], y[o]
    n, P = len(y), int(y.sum()); N = n - P
    pos_below = np.concatenate([[0], np.cumsum(ys)]); neg_below = np.arange(n + 1) - pos_below
    valid = np.concatenate([[True], vs[1:] != vs[:-1], [True]])
    acc = np.where(valid, (P - pos_below + neg_below) / n, -1)
    k = int(np.argmax(acc)); tp = P - pos_below[k]; tn = neg_below[k]
    bal = np.where(valid, 0.5 * ((P - pos_below) / P + neg_below / N), -1)
    return {'accuracy_pct': round(100 * float(acc[k]), 2), 'balanced_at_that_cut_pct': round(50 * (tp / P + tn / N), 2),
            'best_balanced_pct': round(100 * float(bal.max()), 2)}


def logit_fit(X, y, iters=50, lam=1e-3):
    X = np.hstack([np.ones((len(X), 1)), X]); w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ w)); g = X.T @ (p - y) + lam * w
        H = (X * (p * (1 - p))[:, None]).T @ X + lam * np.eye(len(w))
        w -= np.linalg.solve(H, g)
    return w


def loso_balanced(Xcols, y, subj):
    """Leave-one-subject-out logistic regression; balanced accuracy pooled
    over held-out predictions, decision threshold set for equal class priors."""
    pred = np.zeros(len(y))
    for s in np.unique(subj):
        tr, te = subj != s, subj == s
        mu, sd = Xcols[tr].mean(0), Xcols[tr].std(0)
        Xtr, Xte = (Xcols[tr] - mu) / sd, (Xcols[te] - mu) / sd
        w = logit_fit(Xtr, y[tr])
        prior = np.log((y[tr] == 0).mean() / (y[tr] == 1).mean())  # shift to equal class priors
        logits = np.hstack([np.ones((te.sum(), 1)), Xte]) @ w + prior
        pred[te] = (logits > 0).astype(float)
    tpr = (pred[y == 1] == 1).mean(); tnr = (pred[y == 0] == 0).mean()
    return round(100 * 0.5 * (tpr + tnr), 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--candidates', required=True, help='comma-separated candidates that passed the surrogate test')
    ap.add_argument('--json-out', required=True)
    a = ap.parse_args()
    rows = [r for f in sorted(Path(a.input).glob('SC*.csv')) for r in csv.DictReader(open(f))]
    rows = [r for r in rows if r['Phi'] not in ('', 'nan')]
    cands = [c for c in a.candidates.split(',') if c]
    comps = ['Phi', 'D_eff', 'R_obs'] + cands
    X = {c: np.array([float(r[c]) for r in rows]) for c in comps}
    lv = np.array([LEVEL[r['stage_short']] for r in rows])
    subj = np.array([r['recording'][3:5] for r in rows])
    ok = np.all([np.isfinite(X[c]) for c in comps], axis=0)
    X = {c: v[ok] for c, v in X.items()}; lv, subj = lv[ok], subj[ok]
    out = {'n_epochs': int(ok.sum()), 'n_subjects': int(len(np.unique(subj))), 'candidates': cands}
    out['spearman_vs_stage'] = {c: round(spearman(X[c], lv), 4) for c in comps}
    orient = {c: (1 if out['spearman_vs_stage'][c] >= 0 else -1) for c in comps}
    mm = lambda v: (v - v.min()) / (v.max() - v.min())
    N = {c: mm(orient[c] * X[c]) for c in comps}
    # rank (percentile) normalisation as a robustness check: min-max lets one
    # skewed tail decide where a product puts its mass
    NR = {c: ranks(orient[c] * X[c]) / len(X[c]) for c in comps}
    lab = np.isin(lv, [5, 4, 2, 1, 0]); y = np.isin(lv[lab], [5, 4]).astype(int)
    out['majority_baseline_pct'] = round(100 * max(y.mean(), 1 - y.mean()), 2)

    def models(parts):
        mult = np.prod([N[p] for p in parts], axis=0); add = np.mean([N[p] for p in parts], axis=0)
        multr = np.prod([NR[p] for p in parts], axis=0); addr = np.mean([NR[p] for p in parts], axis=0)
        return {'mult': best_threshold(mult[lab], y), 'add': best_threshold(add[lab], y),
                'rho_mult': round(spearman(mult, lv), 4), 'rho_add': round(spearman(add, lv), 4),
                'mult_rank_norm': best_threshold(multr[lab], y), 'add_rank_norm': best_threshold(addr[lab], y)}
    out['models'] = {'Phi': {'single': best_threshold(N['Phi'][lab], y)},
                     'Phi*D*R (original)': models(['Phi', 'D_eff', 'R_obs'])}
    for c in cands:
        out['models'][c] = {'single': best_threshold(N[c][lab], y)}
        out['models'][f'Phi*{c}'] = models(['Phi', c])
        out['models'][f'Phi*D*{c} (R replaced)'] = models(['Phi', 'D_eff', c])
    if len(cands) > 1:
        out['models']['Phi*' + '*'.join(cands)] = models(['Phi'] + cands)

    Z = np.column_stack([X[c][lab] for c in comps]); ys = subj[lab]
    out['loso_balanced_accuracy_pct'] = {'Phi': loso_balanced(Z[:, [0]], y, ys),
                                         'Phi+D+R': loso_balanced(Z[:, [0, 1, 2]], y, ys)}
    for i, c in enumerate(cands):
        out['loso_balanced_accuracy_pct'][f'{c}'] = loso_balanced(Z[:, [3 + i]], y, ys)
        out['loso_balanced_accuracy_pct'][f'Phi+{c}'] = loso_balanced(Z[:, [0, 3 + i]], y, ys)
        out['loso_balanced_accuracy_pct'][f'Phi+D+{c}'] = loso_balanced(Z[:, [0, 1, 3 + i]], y, ys)
    if len(cands) > 1:
        out['loso_balanced_accuracy_pct']['Phi+D+all candidates'] = loso_balanced(Z[:, [0, 1] + list(range(3, 3 + len(cands)))], y, ys)

    M = np.column_stack([X[c] for c in comps])
    Rm = np.corrcoef(M, rowvar=False)
    out['pearson_matrix'] = {c: {d: round(float(Rm[i, j]), 3) for j, d in enumerate(comps)} for i, c in enumerate(comps)}
    Rs = np.corrcoef(np.column_stack([ranks(X[c]) for c in comps]), rowvar=False)
    out['spearman_matrix'] = {c: {d: round(float(Rs[i, j]), 3) for j, d in enumerate(comps)} for i, c in enumerate(comps)}
    ev = np.sort(np.linalg.eigvalsh(Rs))[::-1]
    out['pca_spearman_eigenvalues'] = [round(float(e), 3) for e in ev]
    out['pca_share_first_pc_pct'] = round(100 * float(ev[0] / ev.sum()), 1)
    # does each candidate carry stage information beyond Phi? partial Spearman controlling for Phi
    rp = ranks(X['Phi']); rl = ranks(lv)
    def resid(v):
        b = np.polyfit(rp, v, 1); return v - np.polyval(b, rp)
    out['partial_spearman_vs_stage_given_Phi'] = {c: round(float(np.corrcoef(resid(ranks(X[c])), resid(rl))[0, 1]), 4)
                                                  for c in comps if c != 'Phi'}
    Path(a.json_out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.json_out).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
