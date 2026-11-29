"""Pipeline check: recompute Phi/D_eff/R_obs from raw SC4001 EEG with the numpy
backend and compare with Results/Sleep_EDF_Batch/S000_R1.csv (canonical run)."""
import csv, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import edfnp
DATA = HERE.parents[1] / 'Datasets' / 'physionet-sleep-data'
x, sf = edfnp.read_edf(DATA / 'SC4001E0-PSG.edf')
xf = edfnp.filtfilt_bandpass(x, sf)
starts, spe = edfnp.create_epochs(xf, sf)
ref = list(csv.DictReader(open(HERE.parents[1] / 'Results' / 'Sleep_EDF_Batch' / 'S000_R1.csv')))
assert len(starts) == len(ref), (len(starts), len(ref))
m = edfnp.CanonicalNumpyMeasure(sf)
idx = list(range(0, len(ref), 177))
vals = {k: [] for k in ('Phi', 'D_eff', 'R_obs')}
for i in idx:
    r = m.calculate_C(xf[:, starts[i]:starts[i] + spe])
    for k in vals:
        vals[k].append((r[k], float(ref[i][k])))
print(f'epochs: {len(starts)} (batch CSV: {len(ref)}), checked {len(idx)}')
for k, v in vals.items():
    v = np.array(v)
    print(f'{k}: max |diff| {np.abs(v[:, 0] - v[:, 1]).max():.6f}, r = {np.corrcoef(v[:, 0], v[:, 1])[0, 1]:.7f}')
