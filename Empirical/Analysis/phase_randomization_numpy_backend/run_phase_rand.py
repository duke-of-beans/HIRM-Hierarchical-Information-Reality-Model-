"""Run HIRM phase_randomization.py on real Sleep-EDF epochs (numpy backend).

Stratified sample per recording (up to --per-stage epochs of each stage),
then phase_randomization.build_records (the merged prototype's own code) with
5 surrogates and its default 600-sample decimation unless overridden.
"""
import argparse, csv, sys, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent))
import edfnp
import phase_randomization as pr

DATA = HERE.parents[1] / 'Datasets' / 'physionet-sleep-data'
KEEP = {'Sleep stage W', 'Sleep stage R', 'Sleep stage 1', 'Sleep stage 2', 'Sleep stage 3', 'Sleep stage 4'}


def pairs():
    out = []
    for psg in sorted(DATA.glob('SC4*E0-PSG.edf')):
        hyp = list(DATA.glob(psg.name[:7] + '*-Hypnogram.edf'))
        out.append((psg, hyp[0]))
    return out


def one(job):
    psg, hyp, per_stage, n_sur, max_samples, seed, out_dir = job
    t0 = time.time()
    x, sf = edfnp.read_edf(psg)
    xf = edfnp.filtfilt_bandpass(x, sf)
    starts, spe = edfnp.create_epochs(xf, sf)
    times = starts / sf
    labels = edfnp.label_times(times, edfnp.read_hypnogram(hyp))
    rng = np.random.default_rng(seed)
    pick = []
    for st in sorted(KEEP):
        idx = [i for i, l in enumerate(labels) if l == st]
        if len(idx) > per_stage:
            idx = sorted(rng.choice(idx, per_stage, replace=False).tolist())
        pick += idx
    pick.sort()
    epochs = [xf[:, starts[i]:starts[i] + spe] for i in pick]
    measure = edfnp.CanonicalNumpyMeasure(sf)
    recs = pr.build_records(epochs, times[pick], [labels[i] for i in pick], measure,
                            n_surrogates=n_sur, seed=seed, max_samples=max_samples)
    rid = psg.name[:7]
    for r, i in zip(recs, np.repeat(pick, n_sur + 1)):
        r['recording'] = rid
        r['epoch'] = int(i)
    f = Path(out_dir) / f'{rid}.csv'
    with f.open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(recs[0].keys()))
        w.writeheader(); w.writerows(recs)
    return rid, len(pick), round(time.time() - t0)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-stage', type=int, default=100)
    ap.add_argument('--n-surrogates', type=int, default=5)
    ap.add_argument('--max-samples', type=int, default=600)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--out', required=True)
    ap.add_argument('--procs', type=int, default=4)
    a = ap.parse_args()
    ms = a.max_samples if a.max_samples > 0 else None
    Path(a.out).mkdir(parents=True, exist_ok=True)
    jobs = [(p, h, a.per_stage, a.n_surrogates, ms, a.seed + k, a.out) for k, (p, h) in enumerate(pairs())]
    with Pool(a.procs) as pool:
        for res in pool.imap_unordered(one, jobs):
            print(*res, flush=True)
