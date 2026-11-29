"""Candidate HIRM proxies meant to read EEG structure rather than spectral power.

Every function takes one epoch as (channels x samples) at 100 Hz, already
band-passed 0.5-45 Hz, and returns a float. Single-channel measures are averaged
over the two EEG derivations (Fpz-Cz, Pz-Oz); the EOG channel is not brain
signal and is left out. Cross-channel measures use the one EEG pair, because
Sleep-EDF has only two EEG derivations.

References (method sources, not results):
  PE    Bandt & Pompe 2002, Phys Rev Lett 88:174102
  WPE   Fadlallah et al. 2013, Phys Rev E 87:022911
  wSMI  King et al. 2013, Curr Biol 23:1914
  STE   Staniek & Lehnertz 2008, Phys Rev Lett 100:158101
  GC    Granger 1969; Seth 2010 (MVGC) for the log-variance-ratio form
  MSE   Costa, Goldberger & Peng 2002, Phys Rev Lett 89:068102
  RQA   Webber & Zbilut 1994; Marwan et al. 2007 Phys Rep 438:237 (fixed-RR DET)
  LZCn  Schartner et al. 2017, Sci Rep 7:46421 (LZC relative to phase-randomised surrogates)
  Trev  Schreiber & Schmitz 2000 (time-reversal asymmetry as a nonlinearity statistic)
"""
import math
from itertools import permutations
import numpy as np
from scipy.spatial import cKDTree
try:
    from numba import njit
except ImportError:  # numba only speeds up the LZC and RQA loops; results are identical without it
    def njit(*args, **kwargs):
        if args and callable(args[0]):
            return args[0]
        return lambda f: f

EEG = (0, 1)  # Fpz-Cz, Pz-Oz in the [Fpz-Cz, Pz-Oz, EOG] channel order used everywhere


# ---------------------------------------------------------------- surrogates
def ft_surrogate(x, rng, multivariate=False):
    """Phase-randomised surrogate. multivariate=True adds the SAME random phase
    vector to every channel (Prichard & Theiler 1994), which keeps each
    channel's spectrum AND the cross-spectrum (linear coupling), destroying only
    nonlinear structure. multivariate=False randomises each channel separately
    (as in phase_randomization.py), which also destroys linear coupling."""
    x = np.atleast_2d(np.asarray(x, float))
    F = np.fft.rfft(x, axis=1)
    nb = F.shape[1]
    if multivariate:
        ph = np.tile(rng.uniform(0, 2 * np.pi, nb), (x.shape[0], 1))
    else:
        ph = rng.uniform(0, 2 * np.pi, (x.shape[0], nb))
    ph[:, 0] = 0
    if x.shape[1] % 2 == 0:
        ph[:, -1] = 0
    return np.fft.irfft(F * np.exp(1j * ph), n=x.shape[1], axis=1)


def iaaft_surrogate(x, rng, n_iter=50):
    """Iterative amplitude-adjusted FT surrogate per channel (Schreiber &
    Schmitz 1996): keeps the power spectrum AND the amplitude distribution, so
    a measure that drops on it is not just reacting to non-Gaussian values."""
    x = np.atleast_2d(np.asarray(x, float))
    out = np.empty_like(x)
    for c in range(x.shape[0]):
        amp = np.abs(np.fft.rfft(x[c]))
        srt = np.sort(x[c])
        y = rng.permutation(x[c])
        for _ in range(n_iter):
            Y = np.fft.rfft(y)
            y = np.fft.irfft(amp * np.exp(1j * np.angle(Y)), n=x.shape[1])
            y = srt[np.argsort(np.argsort(y))]
        out[c] = y
    return out


# ---------------------------------------------------------------- symbols
def _ordinal(x, m, tau):
    n = len(x) - (m - 1) * tau
    emb = np.stack([x[i * tau:i * tau + n] for i in range(m)], axis=1)
    ranks = np.argsort(np.argsort(emb, axis=1, kind='mergesort'), axis=1)
    code = np.zeros(n, dtype=np.int64)
    for i in range(m):
        code = code * m + ranks[:, i]
    return code, emb


def perm_entropy(x, m=4, tau=1):
    code, _ = _ordinal(x, m, tau)
    p = np.bincount(code).astype(float)
    p = p[p > 0] / p.sum()
    return float(-(p * np.log(p)).sum() / math.log(math.factorial(m)))


def weighted_perm_entropy(x, m=4, tau=1):
    code, emb = _ordinal(x, m, tau)
    w = emb.var(axis=1)
    p = np.bincount(code, weights=w).astype(float)
    p = p[p > 0] / p.sum()
    return float(-(p * np.log(p)).sum() / math.log(math.factorial(m)))


def _sym_ids(x, m, tau):
    """Ordinal symbol index 0..m!-1 and its time-reversed (opposite) partner."""
    code, _ = _ordinal(x, m, tau)
    perms = list(permutations(range(m)))
    lut = {}
    for k, p in enumerate(perms):
        c = 0
        for v in p:
            c = c * m + v
        lut[c] = k
    ids = np.array([lut[c] for c in code])
    return ids, perms


def wsmi(x, y, m=3, tau=3):
    """Weighted symbolic mutual information (King et al. 2013). Pairs of
    identical or opposite symbols get weight 0, so common-source (volume
    conducted) coupling does not count as integration."""
    a, perms = _sym_ids(x, m, tau)
    b, _ = _sym_ids(y, m, tau)
    k = len(perms)
    J = np.bincount(a * k + b, minlength=k * k).reshape(k, k).astype(float)
    J /= J.sum()
    pa, pb = J.sum(1), J.sum(0)
    W = np.ones((k, k))
    for i, p in enumerate(perms):
        opp = tuple(m - 1 - v for v in p)
        W[i, i] = 0
        W[i, perms.index(opp)] = 0
    nz = J > 0
    return float((W[nz] * J[nz] * np.log(J[nz] / np.outer(pa, pb)[nz])).sum() / math.log(k))


def symbolic_te(x, y, m=3, tau=3):
    """Symbolic transfer entropy x->y (Staniek & Lehnertz 2008), one-step lag."""
    a, perms = _sym_ids(x, m, tau)
    b, _ = _sym_ids(y, m, tau)
    k = len(perms)
    y1, y0, x0 = b[1:], b[:-1], a[:-1]
    def H(*cols):
        idx = np.zeros(len(cols[0]), dtype=np.int64)
        for c in cols:
            idx = idx * k + c
        p = np.bincount(idx).astype(float)
        p = p[p > 0] / p.sum()
        return -(p * np.log(p)).sum()
    return float(H(y1, y0) + H(y0, x0) - H(y0) - H(y1, y0, x0))


def granger_total(x, y, p=10):
    """Sum of both directions of pairwise linear Granger causality,
    GC = ln(var restricted / var full), lag order p (100 ms at 100 Hz)."""
    def gc(src, dst):
        n = len(dst)
        Yt = dst[p:]
        L_d = np.stack([dst[p - i:n - i] for i in range(1, p + 1)], 1)
        L_s = np.stack([src[p - i:n - i] for i in range(1, p + 1)], 1)
        one = np.ones((len(Yt), 1))
        Xr = np.hstack([one, L_d]); Xf = np.hstack([one, L_d, L_s])
        rr = Yt - Xr @ np.linalg.lstsq(Xr, Yt, rcond=None)[0]
        rf = Yt - Xf @ np.linalg.lstsq(Xf, Yt, rcond=None)[0]
        return math.log(rr.var() / rf.var())
    x = (x - x.mean()) / x.std(); y = (y - y.mean()) / y.std()
    return float(gc(x, y) + gc(y, x))


# ---------------------------------------------------------------- regularity
def sample_entropy(x, m=2, r=0.15):
    """SampEn with tolerance r*SD (of the series passed in), Chebyshev metric."""
    x = np.asarray(x, float)
    tol = r * x.std()
    n = len(x) - m
    def count(mm):
        emb = np.stack([x[i:i + n] for i in range(mm)], 1)
        t = cKDTree(emb)
        return t.count_neighbors(t, tol, p=np.inf) - n  # drop self-matches
    B, A = count(m), count(m + 1)
    if A <= 0 or B <= 0:
        return float('nan')
    return float(-math.log(A / B))


def mse_index(x, scales=(1, 2, 3, 4, 5), m=2, r=0.15):
    """Multiscale entropy complexity index: mean SampEn over coarse-grained
    scales, tolerance fixed from the original series (Costa et al. 2002)."""
    x = np.asarray(x, float)
    sd = x.std()
    vals = []
    for s in scales:
        n = len(x) // s
        cg = x[:n * s].reshape(n, s).mean(1)
        vals.append(sample_entropy(cg, m, r * sd / cg.std()))
    return float(np.nanmean(vals))


@njit(cache=True)
def _upper_dists(emb, theiler):
    n, m = emb.shape
    cnt = 0
    for i in range(n):
        for j in range(i + theiler + 1, n):
            cnt += 1
    out = np.empty(cnt, np.float32)
    q = 0
    for i in range(n):
        for j in range(i + theiler + 1, n):
            d = 0.0
            for k in range(m):
                v = abs(emb[i, k] - emb[j, k])
                if v > d:
                    d = v
            out[q] = d
            q += 1
    return out


@njit(cache=True)
def _det_count(emb, theiler, eps):
    n, m = emb.shape
    rec = 0
    inline = 0
    for i in range(n):
        for j in range(i + theiler + 1, n):
            d = 0.0
            for k in range(m):
                v = abs(emb[i, k] - emb[j, k])
                if v > d:
                    d = v
            if d <= eps:
                rec += 1
                on = False
                if i > 0 and j - 1 > i - 1 + theiler:
                    d2 = 0.0
                    for k in range(m):
                        v = abs(emb[i - 1, k] - emb[j - 1, k])
                        if v > d2:
                            d2 = v
                    if d2 <= eps:
                        on = True
                if (not on) and j + 1 < n:
                    d2 = 0.0
                    for k in range(m):
                        v = abs(emb[i + 1, k] - emb[j + 1, k])
                        if v > d2:
                            d2 = v
                    if d2 <= eps:
                        on = True
                if on:
                    inline += 1
    return rec, inline


def rqa_det(x, m=3, tau=3, rr=0.05, theiler=5):
    """Determinism (share of recurrent points on diagonal lines of length >= 2)
    at a fixed 5% recurrence rate, so the threshold scales with the signal and
    amplitude alone cannot move it. Chebyshev distance, embedding m=3, tau=3."""
    n = len(x) - (m - 1) * tau
    emb = np.stack([x[i * tau:i * tau + n] for i in range(m)], 1).astype(np.float32)
    d = _upper_dists(emb, theiler)
    k = int(rr * len(d))
    eps = float(np.partition(d, k)[k])
    rec, inline = _det_count(emb, theiler, np.float32(eps))
    return float(inline / rec) if rec else float('nan')


# ---------------------------------------------------------------- complexity
@njit(cache=True)
def _lzc_ks_bits(b):
    n = len(b)
    i, k, l, c = 0, 1, 1, 1
    while k + l <= n:
        if b[i + l - 1] == b[k + l - 1]:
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
    return c / (n / math.log2(n))


def lzc_ks(signal):
    """Kaspar-Schuster LZC on the median-binarised signal, normalised by
    n/log2(n); the same kernel as the canonical Phi LZC (numba-compiled)."""
    s = np.asarray(signal, float)
    return float(_lzc_ks_bits((s > np.median(s)).astype(np.int8)))


def lzc_normalised(x, rng, n_sur=3):
    """LZC divided by the mean LZC of phase-randomised copies of the same
    channel (Schartner et al. 2017): 1.0 means 'no more complex than its own
    spectrum predicts'."""
    real = lzc_ks(x)
    sur = np.mean([lzc_ks(ft_surrogate(x, rng)[0]) for _ in range(n_sur)])
    return float(real / sur)


def time_reversal_asymmetry(x, lag=3):
    """Normalised third-order time-reversal statistic; 0 for any linear
    Gaussian process, so it is blind to power by construction."""
    d = x[lag:] - x[:-lag]
    return float(abs(np.mean(d ** 3)) / np.mean(d ** 2) ** 1.5)


# ---------------------------------------------------------------- registry
SINGLE = {
    'PE': perm_entropy,
    'WPE': weighted_perm_entropy,
    'MSE': mse_index,
    'RQA_DET': rqa_det,
    'TREV': time_reversal_asymmetry,
}
PAIR = {
    'wSMI': wsmi,
    'STE': lambda a, b: symbolic_te(a, b) + symbolic_te(b, a),
    'GC': granger_total,
}


def score_epoch(ep, rng):
    """All candidate values for one (3 x T) epoch."""
    out = {}
    for name, f in SINGLE.items():
        out[name] = float(np.mean([f(ep[c]) for c in EEG]))
    out['LZC_norm'] = float(np.mean([lzc_normalised(ep[c], rng) for c in EEG]))
    out['LZC_EEG'] = float(np.mean([lzc_ks(ep[c]) for c in EEG]))
    a, b = ep[EEG[0]], ep[EEG[1]]
    for name, f in PAIR.items():
        out[name] = float(f(a, b))
    return out
