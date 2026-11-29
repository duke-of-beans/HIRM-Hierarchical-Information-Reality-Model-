"""Numpy-only Sleep-EDF loading + canonical HIRM proxies (no scipy/mne).

Mirrors Empirical/Analysis/sleep_edf_validation.py loading/preprocessing and
Code/Core/consciousness_measure.py (Phi LZC, Welch spectral-entropy D_eff,
LZC R_obs) so phase_randomization.py can run on real data without installs.
"""
import math
import re
import numpy as np

CHANNELS = ["EEG Fpz-Cz", "EEG Pz-Oz", "EOG horizontal"]


def _hdr(path):
    with open(path, "rb") as f:
        h = f.read(256)
        ns = int(h[252:256])
        hdr_bytes = int(h[184:192])
        n_rec = int(h[236:244])
        rec_dur = float(h[244:252])
        sh = f.read(ns * 256)
    labels = [sh[i * 16:(i + 1) * 16].decode("latin-1").strip() for i in range(ns)]
    # per-signal fields: label16 transducer80 dim8 pmin8 pmax8 dmin8 dmax8 prefilt80 nsamp8 reserved32
    def get(width, skip):
        start = skip * ns
        return [sh[start + i * width: start + (i + 1) * width].decode("latin-1").strip() for i in range(ns)]
    pmin = [float(x) for x in get(8, 16 + 80 + 8)]
    pmax = [float(x) for x in get(8, 16 + 80 + 8 + 8)]
    dmin = [float(x) for x in get(8, 16 + 80 + 8 + 16)]
    dmax = [float(x) for x in get(8, 16 + 80 + 8 + 24)]
    nsamp = [int(x) for x in get(8, 16 + 80 + 8 + 32 + 80)]
    return dict(ns=ns, hdr_bytes=hdr_bytes, n_rec=n_rec, rec_dur=rec_dur, labels=labels,
                pmin=pmin, pmax=pmax, dmin=dmin, dmax=dmax, nsamp=nsamp)


def read_edf(path, channels=CHANNELS):
    h = _hdr(path)
    rec_len = sum(h["nsamp"])
    raw = np.fromfile(path, dtype="<i2", offset=h["hdr_bytes"])
    n_rec = h["n_rec"] if h["n_rec"] > 0 else raw.size // rec_len
    raw = raw[: n_rec * rec_len].reshape(n_rec, rec_len)
    offs = np.concatenate([[0], np.cumsum(h["nsamp"])])
    out = []
    sf = None
    for name in channels:
        i = h["labels"].index(name)
        d = raw[:, offs[i]:offs[i + 1]].reshape(-1).astype(float)
        gain = (h["pmax"][i] - h["pmin"][i]) / (h["dmax"][i] - h["dmin"][i])
        out.append((d - h["dmin"][i]) * gain + h["pmin"][i])
        s = h["nsamp"][i] / h["rec_dur"]
        sf = s if sf is None else sf
        assert s == sf
    return np.vstack(out), sf


def read_hypnogram(path):
    h = _hdr(path)
    with open(path, "rb") as f:
        f.seek(h["hdr_bytes"])
        body = f.read()
    rows = []
    for tal in re.finditer(rb"([+-]\d+(?:\.\d*)?)(?:\x15(\d+(?:\.\d*)?))?\x14((?:[^\x00]*?\x14)*)\x00", body):
        onset = float(tal.group(1))
        dur = float(tal.group(2)) if tal.group(2) else 0.0
        texts = [t.decode("latin-1") for t in tal.group(3).split(b"\x14") if t]
        for t in texts:
            rows.append((onset, dur, t))
    return rows


def butter_bandpass_mag2(freqs, sfreq, low=0.5, high=45.0, order=4):
    """|H|^2 of scipy.signal.butter(order, [low, high], 'band') (digital, bilinear)."""
    nyq = sfreq / 2.0
    wl, wh = 4.0 * math.tan(math.pi * (low / nyq) / 2.0), 4.0 * math.tan(math.pi * (high / nyq) / 2.0)
    w0 = math.sqrt(wl * wh)
    bw = wh - wl
    omega = 4.0 * np.tan(np.pi * (freqs / nyq) / 2.0)
    with np.errstate(divide="ignore", invalid="ignore"):
        x = (omega ** 2 - w0 ** 2) / (bw * omega)
    mag2 = 1.0 / (1.0 + x ** (2 * order))
    mag2[~np.isfinite(mag2)] = 0.0
    return mag2


def filtfilt_bandpass(data, sfreq, low=0.5, high=45.0):
    """Zero-phase filter with |H|^2: filtfilt's steady-state response."""
    out = np.empty_like(data)
    n = data.shape[1]
    pad = int(sfreq * 60)
    for ch in range(data.shape[0]):
        x = data[ch]
        xp = np.concatenate([2 * x[0] - x[pad:0:-1], x, 2 * x[-1] - x[-2:-pad - 2:-1]])
        spec = np.fft.rfft(xp)
        f = np.fft.rfftfreq(xp.size, 1.0 / sfreq)
        out[ch] = np.fft.irfft(spec * butter_bandpass_mag2(f, sfreq, low, high), n=xp.size)[pad:pad + n]
    return out


def create_epochs(data, sfreq, epoch_duration=30.0, overlap=15.0):
    spe = int(epoch_duration * sfreq)
    step = spe - int(overlap * sfreq)
    n_ep = (data.shape[1] - spe) // step + 1
    starts = np.arange(n_ep) * step
    return starts, spe


def label_times(times, annotations):
    onsets = np.array([a[0] for a in annotations])
    labels = []
    for t in times:
        idx = int((onsets <= t).sum()) - 1
        labels.append(annotations[idx][2] if 0 <= idx < len(annotations) else "Unknown")
    return labels


def welch_psd(x, nperseg=256):
    """scipy.signal.welch defaults: hann, 50% overlap, constant detrend, density, onesided."""
    n = x.size
    nperseg = min(nperseg, n)
    step = nperseg - nperseg // 2
    win = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(nperseg) / nperseg)  # periodic hann
    segs = []
    for s in range(0, n - nperseg + 1, step):
        seg = x[s:s + nperseg]
        seg = seg - seg.mean()
        segs.append(np.abs(np.fft.rfft(seg * win)) ** 2)
    p = np.mean(segs, axis=0)
    if nperseg % 2 == 0:
        p[1:-1] *= 2
    else:
        p[1:] *= 2
    return p


class CanonicalNumpyMeasure:
    """consciousness_measure.ConsciousnessMeasure(Phi_method='LZC') formulas in numpy."""

    def __init__(self, sfreq=100.0, Phi_scale=10.0):
        self.sfreq = float(sfreq)
        self.Phi_scale = Phi_scale

    @staticmethod
    def _lzc_ks(signal):
        median = np.median(signal)
        binary = "".join("1" if v > median else "0" for v in signal)
        n = len(binary)
        if n < 2:
            return 0.0
        i, k, l, c = 0, 1, 1, 1
        while k + l <= n:
            if binary[i + l - 1] == binary[k + l - 1]:
                l += 1
            else:
                i += 1
                if i == k:
                    c += 1
                    k += l
                    i = 0
                    l = 1
                else:
                    l = 1
        c += 1
        return c / (n / np.log2(n))

    @staticmethod
    def _lzc_fast(binary):
        n = len(binary)
        if n <= 1:
            return n
        s = "".join(str(int(b)) for b in binary)
        complexity, l = 1, 1
        while l < n:
            k = 1
            while l + k <= n:
                if s[l:l + k] in s[0:l + k - 1]:
                    k += 1
                else:
                    break
            complexity += 1
            l += max(k, 1)
        return complexity

    def calculate_C(self, activity, connectivity=None, history=None):
        a = np.asarray(activity, dtype=float)
        N, T = a.shape
        Phi = (float(np.mean([self._lzc_ks(a[c]) for c in range(N)])) if T >= 20 else 0.5) * self.Phi_scale
        ds = []
        for c in range(N):
            p = welch_psd(a[c])[1:]
            if p.sum() < 1e-20:
                ds.append(0.0)
                continue
            q = p / p.sum()
            q = q[q > 0]
            ds.append(float(-np.sum(q * np.log(q)) / np.log(len(p))))
        D = float(np.clip(np.mean(ds), 0, 1))
        h = a if history is None else np.asarray(history, dtype=float)
        step = max(1, h.shape[1] // 300)
        rs = []
        for c in range(h.shape[0]):
            sig = h[c, ::step]
            b = (sig > np.median(sig)).astype(np.int8)
            n = len(b)
            rs.append(self._lzc_fast(b) * np.log2(n) / n if n > 1 else 0.0)
        R = float(np.clip(np.mean(rs), 0, 1))
        Rt = 1.0 + 2.0 * R
        return {"C": Phi * Rt * D, "Phi": Phi, "R_obs": R, "R_theory": Rt, "D_eff": D}
