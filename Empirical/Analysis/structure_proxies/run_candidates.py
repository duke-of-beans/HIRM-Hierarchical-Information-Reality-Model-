"""Score candidate structure proxies on real Sleep-EDF epochs and surrogates.

--mode surrogate : the same stratified sample as the phase-randomization
    fullres check (up to --per-stage epochs per stage per recording, seed
    100+k). Each epoch is scored real and on three surrogates: ft_ind (each
    channel phase-randomised separately, the test the original proxies failed),
    ft_mv (one shared random phase for all channels: keeps linear cross-channel
    coupling) and iaaft (keeps spectrum and amplitude distribution).
--mode audit : real epochs only, a larger stratified sample, with the
    canonical batch values of Phi, D_eff and R_obs attached by epoch time from
    Results/Sleep_EDF_Batch, for the multiplicative vs additive audit.

Loading and filtering are the canonical path (mne + scipy filtfilt via
sleep_edf_validation.py, through phase_randomization.load_sleep_edf_epochs).
"""
import argparse, csv, io, contextlib, sys, time
from multiprocessing import Pool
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
KEEP = {'Sleep stage W', 'Sleep stage R', 'Sleep stage 1', 'Sleep stage 2', 'Sleep stage 3', 'Sleep stage 4'}


def pairs():
    out = []
    for psg in sorted(DATA.glob('SC4*E0-PSG.edf')):
        hyp = list(DATA.glob(psg.name[:7] + '*-Hypnogram.edf'))
        out.append((psg, hyp[0]))
    return out


def batch_values(rid):
    """Canonical batch Phi/D_eff/R_obs keyed by epoch start time (SC40ssN -> Sss_RN)."""
    f = BATCH / f'S{int(rid[3:5]):03d}_R{rid[5]}.csv'
    if not f.exists():
        return {}
    return {round(float(r['time']), 1): (float(r['Phi']), float(r['D_eff']), float(r['R_obs']))
            for r in csv.DictReader(open(f))}


def one(job):
    psg, hyp, per_stage, seed, mode, out_dir = job
    t0 = time.time()
    with contextlib.redirect_stdout(io.StringIO()):
        epochs, times, labels, sf = pr.load_sleep_edf_epochs(str(psg), str(hyp))
    rng = np.random.default_rng(seed)
    pick = []
    for st in sorted(KEEP):
        idx = [i for i, l in enumerate(labels) if l == st]
        if len(idx) > per_stage:
            idx = sorted(rng.choice(idx, per_stage, replace=False).tolist())
        pick += idx
    pick.sort()
    rid = psg.name[:7]
    bv = batch_values(rid) if mode == 'audit' else {}
    rows = []
    for i in pick:
        ep = epochs[i]
        conds = [('real', ep)]
        if mode == 'surrogate':
            conds += [('ft_ind', C.ft_surrogate(ep, rng)),
                      ('ft_mv', C.ft_surrogate(ep, rng, multivariate=True)),
                      ('iaaft', C.iaaft_surrogate(ep, rng))]
        for kind, x in conds:
            row = {'recording': rid, 'epoch': int(i), 'time_s': float(times[i]),
                   'stage_short': pr.stage_short(labels[i]), 'kind': kind}
            row.update(C.score_epoch(x, rng))
            if mode == 'audit':
                phi, d, r = bv.get(round(float(times[i]), 1), (float('nan'),) * 3)
                row.update({'Phi': phi, 'D_eff': d, 'R_obs': r})
            rows.append(row)
    with (Path(out_dir) / f'{rid}.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    return rid, len(pick), round(time.time() - t0)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=['surrogate', 'audit'], required=True)
    ap.add_argument('--per-stage', type=int, default=20)
    ap.add_argument('--seed', type=int, default=100)
    ap.add_argument('--out', required=True)
    ap.add_argument('--procs', type=int, default=4)
    ap.add_argument('--only', help='comma-separated recording ids, for smoke tests')
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    jobs = [(p, h, a.per_stage, a.seed + k, a.mode, a.out) for k, (p, h) in enumerate(pairs())
            if not a.only or p.name[:7] in a.only.split(',')]
    with Pool(a.procs) as pool:
        for res in pool.imap_unordered(one, jobs):
            print(*res, flush=True)
