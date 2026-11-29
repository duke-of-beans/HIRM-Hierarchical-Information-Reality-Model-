"""Load the Cambridge propofol sedation dataset (Chennu et al. 2016, PLOS
Comput Biol 12:e1004669; University of Cambridge repository handle
1810/252736, CC BY 2.0 UK).

Expected layout after unzipping sedation-restingstate.zip: EEGLAB .set/.fdt
files (91 scalp channels, 250 Hz, average reference, 0.5-45 Hz, 10 s epochs)
and datainfo.mat with one row per file: name, sedation level (1 baseline,
2 mild, 3 moderate, 4 recovery), propofol concentration, reaction time, hit
rate (Empirical/Datasets/Cambridge_Access_Instructions.md).

datainfo.mat is read with scipy when it is a cell array or struct. If it is a
MATLAB table object, which scipy cannot read, pass a CSV instead
(--labels file,level[,hitrate]); load_labels stops with what it found rather
than guessing.
"""
import csv
from pathlib import Path

import numpy as np

LEVELS = {1: 'baseline', 2: 'mild', 3: 'moderate', 4: 'recovery'}


def _cellstr(v):
    v = np.asarray(v).squeeze()
    if v.dtype.kind in 'US':
        return str(v)
    if v.dtype == object and v.size == 1:
        return _cellstr(v.item())
    return str(v)


def _num(v):
    v = np.asarray(v, dtype=float).squeeze()
    return float(v) if v.size == 1 else float('nan')


def load_labels(root, labels_csv=None):
    """Return {file stem: {'level': int, 'hitrate': float or nan, 'conc': float or nan}}."""
    if labels_csv:
        out = {}
        for r in csv.DictReader(open(labels_csv)):
            f = r['file']
            out[f[:-4] if f.lower().endswith('.set') else f] = {'level': int(r['level']), 'hitrate': float(r.get('hitrate') or 'nan'),
                                         'conc': float(r.get('conc') or 'nan'), 'participant': r.get('participant')}
        return out
    from scipy.io import loadmat
    hits = list(Path(root).rglob('datainfo.mat'))
    if not hits:
        raise FileNotFoundError(f'no datainfo.mat under {root}; pass --labels')
    mat = loadmat(hits[0], squeeze_me=False)
    names = [k for k in mat if not k.startswith('__')]
    for k in names:
        v = mat[k]
        if v.dtype == object and v.ndim == 2 and v.shape[1] >= 2:
            out = {}
            for row in v:
                # names look like '02-2010-anest 20100210 135.003': the '.003' is part of
                # the name (the .set file is '...135.003.set'), so strip only a '.set' suffix
                name = _cellstr(row[0])
                stem = name[:-4] if name.lower().endswith('.set') else name
                out[stem] = {'level': int(_num(row[1])),
                             'conc': _num(row[2]) if v.shape[1] > 2 else float('nan'),
                             'hitrate': _num(row[4]) if v.shape[1] > 4 else float('nan')}
            return out
    raise ValueError(f'datainfo.mat variables {names} are not a cell array this loader understands '
                     f'(a MATLAB table object cannot be read by scipy); pass --labels with file,level[,hitrate]')


def load_epochs(set_path, epoch_s=10.0):
    """Return (data epochs x channels x samples, sfreq, positions channels x 3)."""
    import mne
    try:
        ep = mne.read_epochs_eeglab(set_path, verbose='ERROR')
        x, sf, info = ep.get_data(), ep.info['sfreq'], ep.info
    except (ValueError, TypeError):
        raw = mne.io.read_raw_eeglab(set_path, preload=True, verbose='ERROR')
        sf, info = raw.info['sfreq'], raw.info
        n = int(epoch_s * sf)
        d = raw.get_data()
        k = d.shape[1] // n
        x = d[:, :k * n].reshape(d.shape[0], k, n).transpose(1, 0, 2)
    pos = np.array([ch['loc'][:3] for ch in info['chs']])
    if not np.all(np.isfinite(pos)) or np.allclose(pos, 0):
        raise ValueError(f'{set_path}: no channel positions; regional and distance-based measures need them')
    return x, float(sf), pos


def find_sets(root):
    return sorted(Path(root).rglob('*.set'))


def set_key(path):
    """Label key for a .set file: its name without the '.set' suffix only."""
    n = Path(path).name
    return n[:-4] if n.lower().endswith('.set') else n
