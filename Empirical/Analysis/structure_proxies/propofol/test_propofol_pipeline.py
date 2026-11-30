"""Synthetic tests for the propofol pipeline: measures, EEGLAB round trip, and
an end-to-end run on a fake two-participant dataset."""
import csv
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parent))
import multichannel as M  # noqa: E402
import propofol_data as P  # noqa: E402


def _pos(n=32):
    mne = pytest.importorskip('mne')
    mont = mne.channels.make_standard_montage('GSN-HydroCel-128')
    names = mont.ch_names[:n]
    p = mont.get_positions()['ch_pos']
    return names, np.array([p[c] for c in names])


def test_wsmi_ignores_identical_signals_but_sees_lagged_coupling():
    rng = np.random.default_rng(0)
    x = np.cumsum(rng.normal(size=2500))
    same = np.vstack([x, x])
    lagged = np.vstack([x, np.roll(x, 4) + 0.5 * rng.normal(size=2500)])
    pairs = (np.array([0]), np.array([1]))
    assert abs(M.wsmi_global(same, pairs)) < 1e-12
    indep = np.vstack([x, np.cumsum(rng.normal(size=2500))])
    assert M.wsmi_global(lagged, pairs) > 5 * abs(M.wsmi_global(indep, pairs))


def test_gc_regional_drops_when_regions_are_independent():
    rng = np.random.default_rng(1)
    src = np.cumsum(rng.normal(size=2500))
    coupled = np.vstack([src + rng.normal(size=2500), np.roll(src, 5) + rng.normal(size=2500)] * 2)
    lab = np.array([0, 1, 0, 1])
    indep = np.vstack([np.cumsum(rng.normal(size=2500)) for _ in range(4)])
    assert M.gc_regional(coupled, lab) > 5 * M.gc_regional(indep, lab)


def test_lzs_near_one_for_independent_noise_lower_for_shared_rhythm():
    rng = np.random.default_rng(2)
    noise = rng.normal(size=(16, 2500))
    t = np.arange(2500) / 250
    env = 1 + np.sin(2 * np.pi * 0.5 * t)  # one amplitude envelope shared by every channel
    shared = (env * np.sin(2 * np.pi * 10 * t))[None] * np.ones((16, 1)) + 0.1 * rng.normal(size=(16, 2500))
    assert 0.95 < M.lz_spatiotemporal(noise, rng) < 1.05
    assert M.lz_spatiotemporal(shared, rng) < 0.6


def test_region_labels_deterministic_and_complete():
    _, pos = _pos()
    a, b = M.region_labels(pos, 8), M.region_labels(pos, 8)
    assert (a == b).all() and len(np.unique(a)) == 8


def _fake_dataset(root, rng):
    mne = pytest.importorskip('mne')
    pytest.importorskip('eeglabio')
    names, _ = _pos()
    info = mne.create_info(names, 250.0, 'eeg')
    rows = []
    t = np.arange(2500) / 250
    for subj in ('01', '02'):
        for level in (1, 2, 3, 4):
            slow = {1: 0.3, 2: 0.6, 3: 1.2, 4: 0.4}[level]
            n_ep = 4
            src = np.sin(2 * np.pi * 1.0 * t + rng.uniform(0, 6.28, (n_ep, 1)))[:, None, :]
            data = 1e-5 * (rng.normal(size=(n_ep, len(names), 2500)) + slow * src)
            ep = mne.EpochsArray(data, info, verbose='ERROR')
            ep.set_montage('GSN-HydroCel-128')
            f = Path(root) / f'{subj}-2010-anest 2010021{level} 135.00{level}.set'  # real names carry a dotted suffix
            ep.export(f, fmt='eeglab', verbose='ERROR')
            rows.append({'file': f.name, 'level': level, 'hitrate': 40 - 5 * level})
    lab = Path(root) / 'labels.csv'
    with lab.open('w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['file', 'level', 'hitrate']); w.writeheader(); w.writerows(rows)
    return lab


def test_eeglab_round_trip(tmp_path):
    lab = _fake_dataset(tmp_path, np.random.default_rng(3))
    labels = P.load_labels(tmp_path, lab)
    sets = P.find_sets(tmp_path)
    assert len(sets) == 8 and all(P.set_key(s) in labels for s in sets)
    x, sf, pos = P.load_epochs(sets[0])
    assert x.shape == (4, 32, 2500) and sf == 250.0 and pos.shape == (32, 3)


def test_end_to_end(tmp_path):
    lab = _fake_dataset(tmp_path / 'data', np.random.default_rng(4)) if (tmp_path / 'data').mkdir() is None else None
    out, summ = tmp_path / 'runs', tmp_path / 'summary'
    subprocess.run([sys.executable, str(HERE / 'run_propofol.py'), '--data', str(tmp_path / 'data'), '--labels', str(lab),
                    '--out', str(out), '--per-file', '2', '--procs', '1'], check=True, capture_output=True)
    r = subprocess.run([sys.executable, str(HERE / 'analyze_propofol.py'), '--input', str(out), '--out', str(summ)],
                       check=True, capture_output=True, text=True)
    import json
    s = json.loads((summ / 'propofol_summary.json').read_text())
    assert s['n_epochs'] == 16 and s['n_participants'] == 2
    # the fake 'sedation' is extra slow power, so the spectral proxy must track depth
    assert s['per_metric']['SpecEnt_mean']['rho_depth_real'] < -0.3
    assert 'loso_balanced_accuracy_pct' in s['audit']
    subprocess.run([sys.executable, str(HERE / 'explore_propofol.py'), '--input', str(out), '--out', str(summ),
                    '--near-miss', 'GC_regional'], check=True, capture_output=True)
    w = json.loads((summ / 'propofol_within_person.json').read_text())
    assert w['n_participants'] == 2 and w['per_metric']['SpecEnt_mean']['within_rho_depth_real'] < -0.3
    assert 'LZC+GC_regional' in w['near_miss_audit']['GC_regional']['loso_balanced_accuracy_pct']
    assert sum(w['responsiveness_split']['n'].values()) == 2


def test_datainfo_cell_array_keys_keep_dotted_suffix(tmp_path):
    from scipy.io import savemat
    cell = np.empty((2, 5), dtype=object)
    cell[0] = ['02-2010-anest 20100210 135.003', 1, 0, 903, 40]
    cell[1] = ['02-2010-anest 20100210 135.006', 2, 204, 675, 39]
    savemat(tmp_path / 'datainfo.mat', {'datainfo': cell})
    lab = P.load_labels(tmp_path)
    assert lab['02-2010-anest 20100210 135.003'] == {'level': 1, 'conc': 0.0, 'hitrate': 40.0}
    assert lab['02-2010-anest 20100210 135.006']['level'] == 2
    assert P.set_key(Path('x/02-2010-anest 20100210 135.003.set')) == '02-2010-anest 20100210 135.003'


def test_threads_flag_sets_env_and_strips_argv(monkeypatch):
    import os
    import _venv
    monkeypatch.setattr(sys, 'argv', ['run_propofol.py', '--threads', '2', '--data', 'x'])
    for k in _venv.THREAD_VARS:
        monkeypatch.delenv(k, raising=False)
    assert _venv.threads_from_argv() == 2
    assert sys.argv == ['run_propofol.py', '--data', 'x']
    assert all(os.environ[k] == '2' for k in _venv.THREAD_VARS)
