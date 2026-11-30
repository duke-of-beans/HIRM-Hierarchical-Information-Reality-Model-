"""Exploratory follow-up to analyze_propofol.py (not part of the fixed pass rule).

People differ a lot in their resting EEG, so a pooled Spearman rho against
sedation depth can be swamped by between-person differences. This script asks
the same questions within each person:

- within-person rho: each measure and depth are ranked inside each participant
  (baseline 0, mild 1, moderate 2; recovery left out), then pooled;
- the same rho on ft_ind, ft_mv and iaaft surrogates, and the share kept;
- sign consistency: in how many participants the moderate-minus-baseline
  median moves in the same direction as the group;
- rho against each person's behavioural hit rate across all four levels
  (hit rate is per recording, so this is a per-recording correlation);
- responders vs non-responders: people whose hit rate at moderate sedation is
  at or below --responsive-cut (default 25 of 40) against the rest, each
  group's within-person rho for baseline vs moderate, real and on surrogates;
- with --near-miss M: the baseline-vs-moderate audit rerun with M added to
  LZC (and LZC x SpecEnt), as on Sleep-EDF, though M failed the pass rule.

    python explore_propofol.py --input runs/ --out summary/
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _venv  # noqa: E402
_venv.activate_from_argv()
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analyze_candidates import ranks  # noqa: E402
from audit_with_candidates import best_threshold, loso_balanced  # noqa: E402
from analyze_propofol import load, DEPTH  # noqa: E402


def within_ranks(v, groups):
    """Rank v inside each group, centred to mean 0 so groups pool cleanly."""
    out = np.full(len(v), np.nan)
    for g in np.unique(groups):
        i = np.where(groups == g)[0]
        i = i[np.isfinite(v[i])]
        if len(i) > 1:
            r = ranks(v[i])
            out[i] = r - r.mean()
    return out


def pooled_within_rho(v, depth, groups):
    a, b = within_ranks(v, groups), within_ranks(depth, groups)
    m = np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[m], b[m])[0, 1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--responsive-cut', type=float, default=25.0, help='moderate-level hit rate at or below this = lost responsiveness')
    ap.add_argument('--near-miss', action='append', default=[], help='metric to add to the audit although it failed')
    a = ap.parse_args()
    rows, metrics = load(a.input)
    keys = sorted(rows)
    kinds = sorted({k for v in rows.values() for k in v} - {'real'})
    level = np.array([int(rows[k]['real']['level']) for k in keys])
    part = np.array([rows[k]['real']['participant'] for k in keys])
    files = np.array([k[0] for k in keys])
    hit = np.array([float(rows[k]['real']['hitrate']) for k in keys])
    val = lambda kind, m: np.array([float(rows[k][kind][m]) if kind in rows[k] else np.nan for k in keys])
    dm = np.isin(level, list(DEPTH))
    depth = np.array([DEPTH.get(l, -1) for l in level], float)
    res = {'n_participants': int(len(set(part))), 'n_recordings': int(len(set(files))), 'per_metric': {}}
    for m in metrics:
        if not np.nanstd(val('real', m)) > 0:
            continue
        e = {}
        for kind in ['real'] + kinds:
            e[f'within_rho_depth_{kind}'] = round(pooled_within_rho(val(kind, m)[dm], depth[dm], part[dm]), 3)
        for kind in kinds:
            e[f'within_kept_{kind}'] = round(e[f'within_rho_depth_{kind}'] / e['within_rho_depth_real'], 2)
        v = val('real', m)
        signs = []
        for p in np.unique(part):
            b, mo = v[(part == p) & (level == 1)], v[(part == p) & (level == 3)]
            if len(b) and len(mo):
                signs.append(np.sign(np.median(mo) - np.median(b)))
        signs = np.array(signs)
        group = np.sign(np.sum(signs)) or 1.0
        e['moderate_vs_baseline_same_sign'] = f'{int((signs == group).sum())}/{len(signs)}'
        e['group_direction'] = 'up with sedation' if group > 0 else 'down with sedation'
        # per-recording medians against behavioural hit rate, within person
        uf = np.unique(files)
        med = np.array([np.median(v[files == f]) for f in uf])
        fh = np.array([hit[files == f][0] for f in uf])
        fp = np.array([part[files == f][0] for f in uf])
        ok = np.isfinite(fh)
        e['within_rho_hitrate_recordings'] = round(pooled_within_rho(med[ok], fh[ok], fp[ok]), 3) if ok.sum() > 3 else None
        res['per_metric'][m] = e
    mod_hit = {p: hit[(part == p) & (level == 3)][0] for p in np.unique(part) if ((part == p) & (level == 3)).any()}
    groups = {'lost_responsiveness': [p for p, h in mod_hit.items() if h <= a.responsive_cut],
              'stayed_responsive': [p for p, h in mod_hit.items() if h > a.responsive_cut]}
    res['responsiveness_split'] = {'cut_hits_at_moderate': a.responsive_cut, 'n': {g: len(v) for g, v in groups.items()}, 'per_metric': {}}
    for m in res['per_metric']:
        e = {}
        for g, ps in groups.items():
            sel = np.isin(part, ps) & np.isin(level, [1, 3])
            if len(ps) < 2:
                continue
            for kind in ['real'] + kinds:
                e[f'{g}_within_rho_{kind}'] = round(pooled_within_rho(val(kind, m)[sel], (level[sel] == 3).astype(float), part[sel]), 3)
            e[f'{g}_kept_ft_ind'] = round(e[f'{g}_within_rho_ft_ind'] / e[f'{g}_within_rho_real'], 2)
            e[f'{g}_kept_iaaft'] = round(e[f'{g}_within_rho_iaaft'] / e[f'{g}_within_rho_real'], 2)
        res['responsiveness_split']['per_metric'][m] = e
    if a.near_miss:
        lab = np.isin(level, [1, 3]); y = (level[lab] == 1).astype(int)
        orient = {m: (1 if res['per_metric'][m]['within_rho_depth_real'] <= 0 else -1) for m in res['per_metric']}
        mm = lambda v: (v - v.min()) / (v.max() - v.min())
        N = {m: mm(orient[m] * val('real', m)[lab]) for m in res['per_metric']}
        NR = {m: ranks(orient[m] * val('real', m)[lab]) / lab.sum() for m in res['per_metric']}
        def models(parts):
            return {'mult': best_threshold(np.prod([N[q] for q in parts], 0), y)['best_balanced_pct'],
                    'add': best_threshold(np.mean([N[q] for q in parts], 0), y)['best_balanced_pct'],
                    'mult_rank': best_threshold(np.prod([NR[q] for q in parts], 0), y)['best_balanced_pct'],
                    'add_rank': best_threshold(np.mean([NR[q] for q in parts], 0), y)['best_balanced_pct']}
        Z = lambda ms: np.column_stack([val('real', q)[lab] for q in ms])
        nm = {}
        for m in a.near_miss:
            nm[m] = {'threshold_best_balanced_pct': {f'LZC x {m}': models(['LZC_mean', m]),
                                                      f'LZC x SpecEnt x {m}': models(['LZC_mean', 'SpecEnt_mean', m])},
                     'loso_balanced_accuracy_pct': {'LZC_mean': loso_balanced(Z(['LZC_mean']), y, part[lab]),
                                                    f'LZC+{m}': loso_balanced(Z(['LZC_mean', m]), y, part[lab]),
                                                    f'LZC+SpecEnt+{m}': loso_balanced(Z(['LZC_mean', 'SpecEnt_mean', m]), y, part[lab])}}
        res['near_miss_audit'] = nm
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / 'propofol_within_person.json').write_text(json.dumps(res, indent=1) + '\n')
    for m, e in res['per_metric'].items():
        kept = ' '.join(f"{k} {e[f'within_kept_{k}']:.2f}" for k in kinds)
        print(f"{m:13s} within rho {e['within_rho_depth_real']:6.3f}  {kept}  same sign {e['moderate_vs_baseline_same_sign']} "
              f"({e['group_direction']})  rho hitrate {e['within_rho_hitrate_recordings']}")
    print(json.dumps(res['responsiveness_split']))
    if 'near_miss_audit' in res:
        print(json.dumps(res['near_miss_audit']))


if __name__ == '__main__':
    main()
