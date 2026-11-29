"""Rerun the phase-randomization control with the canonical library code.

Same stratified sample as Results/Phase_Randomization/fullres_check (up to
--per-stage epochs per stage per recording, seed 100+k, 3 surrogates, full
3,000-sample epochs), but loaded with mne via sleep_edf_validation.py, filtered
with scipy.signal.filtfilt, and scored with Code/Core/consciousness_measure.py
(ConsciousnessMeasure, Phi_method='LZC') through phase_randomization.build_measure.
Output CSVs match run_phase_rand.py so analyze_pr.py reads them unchanged.
"""
import argparse, csv, sys, time, io, contextlib
from multiprocessing import Pool
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'Code' / 'Core'))
sys.path.insert(1, str(HERE.parent))
import phase_randomization as pr  # noqa: E402

DATA = ROOT / 'Empirical' / 'Datasets' / 'physionet-sleep-data'
KEEP = {'Sleep stage W', 'Sleep stage R', 'Sleep stage 1', 'Sleep stage 2', 'Sleep stage 3', 'Sleep stage 4'}


def pairs():
    out = []
    for psg in sorted(DATA.glob('SC4*E0-PSG.edf')):
        hyp = list(DATA.glob(psg.name[:7] + '*-Hypnogram.edf'))
        out.append((psg, hyp[0]))
    return out


def one(job):
    psg, hyp, per_stage, n_sur, seed, out_dir = job
    t0 = time.time()
    with contextlib.redirect_stdout(io.StringIO()):
        epochs, times, labels, sf = pr.load_sleep_edf_epochs(str(psg), str(hyp))
        measure, backend = pr.build_measure(sfreq=sf)
    assert backend == 'canonical', backend
    rng = np.random.default_rng(seed)
    pick = []
    for st in sorted(KEEP):
        idx = [i for i, l in enumerate(labels) if l == st]
        if len(idx) > per_stage:
            idx = sorted(rng.choice(idx, per_stage, replace=False).tolist())
        pick += idx
    pick.sort()
    recs = pr.build_records([epochs[i] for i in pick], times[pick], [labels[i] for i in pick], measure,
                            n_surrogates=n_sur, seed=seed, max_samples=None)
    rid = psg.name[:7]
    for r, i in zip(recs, np.repeat(pick, n_sur + 1)):
        r['recording'] = rid
        r['epoch'] = int(i)
    with (Path(out_dir) / f'{rid}.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(recs[0].keys()))
        w.writeheader(); w.writerows(recs)
    return rid, len(pick), round(time.time() - t0)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-stage', type=int, default=20)
    ap.add_argument('--n-surrogates', type=int, default=3)
    ap.add_argument('--seed', type=int, default=100)
    ap.add_argument('--out', required=True)
    ap.add_argument('--procs', type=int, default=2)
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    jobs = [(p, h, a.per_stage, a.n_surrogates, a.seed + k, a.out) for k, (p, h) in enumerate(pairs())]
    with Pool(a.procs) as pool:
        for res in pool.imap_unordered(one, jobs):
            print(*res, flush=True)
