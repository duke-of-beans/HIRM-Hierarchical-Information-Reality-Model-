"""Surrogate test and audit inputs on the Cambridge propofol data.

For every file (participant x sedation level) up to --per-file 10 s epochs are
scored real and on ft_ind, ft_mv and iaaft surrogates (see candidates.py).
Writes one CSV per file with the multichannel.score_epoch columns plus
participant, level, hitrate, epoch, kind.

    python run_propofol.py --data /path/to/unzipped --out /tmp/propofol_runs [--venv DIR] [--threads N]
"""
import argparse, csv, re, sys, time
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import _venv  # noqa: E402
_venv.activate_from_argv()  # optional --venv DIR, before numpy/scipy/mne load
_venv.threads_from_argv()  # optional --threads N, before numpy loads
import numpy as np  # noqa: E402

sys.path.insert(1, str(HERE.parent))
import candidates as C  # noqa: E402
import multichannel as M  # noqa: E402
import propofol_data as P  # noqa: E402


def _participant(stem, pattern):
    m = re.search(pattern, stem)
    if not m:
        raise ValueError(f'cannot read a participant id from {stem!r} with {pattern!r}; set --participant-regex or a participant column in --labels')
    return m.group(1)


def one(job):
    path, lab, per_file, seed, min_dist, n_regions, out_dir, kinds, part_re = job
    t0 = time.time()
    x, sf, pos = P.load_epochs(path)
    pairs = M.distant_pairs(pos, min_dist)
    regions = M.region_labels(pos, n_regions)
    rng = np.random.default_rng(seed)
    idx = np.arange(len(x)) if len(x) <= per_file else np.sort(rng.choice(len(x), per_file, replace=False))
    rows = []
    for i in idx:
        ep = x[i]
        conds = [('real', ep)]
        if 'ft_ind' in kinds:
            conds.append(('ft_ind', C.ft_surrogate(ep, rng)))
        if 'ft_mv' in kinds:
            conds.append(('ft_mv', C.ft_surrogate(ep, rng, multivariate=True)))
        if 'iaaft' in kinds:
            conds.append(('iaaft', C.iaaft_surrogate(ep, rng)))
        for kind, e in conds:
            r = {'file': P.set_key(path), 'participant': lab.get('participant') or _participant(path.stem, part_re),
                 'level': lab['level'], 'hitrate': lab['hitrate'], 'epoch': int(i), 'kind': kind}
            r.update(M.score_epoch(e, sf, pairs, regions, rng))
            rows.append(r)
    with (Path(out_dir) / f'{P.set_key(path)}.csv').open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
    return P.set_key(path), len(idx), len(pairs[0]), round(time.time() - t0)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--labels', help='CSV file,level[,hitrate] if datainfo.mat is unreadable')
    ap.add_argument('--per-file', type=int, default=20)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--min-dist', type=float, default=0.06, help='metres between electrodes for wSMI pairs')
    ap.add_argument('--n-regions', type=int, default=8)
    ap.add_argument('--kinds', default='ft_ind,ft_mv,iaaft', help='surrogate types; empty for real only')
    ap.add_argument('--participant-regex', default=r'^(\d+)', help='group 1 of this on the file stem is the participant id')
    ap.add_argument('--procs', type=int, default=4)
    ap.add_argument('--start', type=int, default=0, help='first file index (sorted) to score, for running in chunks')
    ap.add_argument('--stop', type=int, default=None, help='one past the last file index to score')
    a = ap.parse_args()
    labels = P.load_labels(a.data, a.labels)
    sets = P.find_sets(a.data)
    missing = [P.set_key(s) for s in sets if P.set_key(s) not in labels]
    if missing:
        sys.exit(f'no label for {len(missing)} files, e.g. {missing[:3]}')
    Path(a.out).mkdir(parents=True, exist_ok=True)
    kinds = [k for k in a.kinds.split(',') if k]
    jobs = [(s, labels[P.set_key(s)], a.per_file, a.seed + k, a.min_dist, a.n_regions, a.out, kinds, a.participant_regex)
            for k, s in enumerate(sets)
            if a.start <= k < (a.stop if a.stop is not None else len(sets))
            and not (Path(a.out) / f'{P.set_key(s)}.csv').exists()]  # already scored files are skipped, so a rerun resumes
    print(f'{len(sets)} files, scoring {len(jobs)}', flush=True)
    with Pool(a.procs) as pool:
        for res in pool.imap_unordered(one, jobs):
            print(*res, flush=True)
