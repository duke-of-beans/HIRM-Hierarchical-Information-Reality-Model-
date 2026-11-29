"""Multi-channel integration measures for high-density EEG (e.g. the 91-channel
Cambridge propofol set, Chennu et al. 2016).

Sleep-EDF has two EEG derivations, which is too few to test integration. These
measures use every channel. Each takes one epoch (channels x samples) and,
where relevant, channel positions (channels x 3, metres).

  wSMI_global   median wSMI over channel pairs farther apart than
                min_dist (King et al. 2013 use distant pairs so that volume
                conduction does not count as integration)
  GC_regional   mean pairwise Granger causality between regional averages
                (channels grouped into n_regions by position, k-means)
  LZs           spatiotemporal complexity of the binarised Hilbert amplitude
                across all channels, normalised by a time-shuffled copy
                (after Schartner et al. 2015, PLoS ONE 10:e0133532; zlib
                compressed length stands in for the LZ76 phrase count)
Single-channel references averaged over channels: LZC (the Phi kernel),
spectral entropy (the D kernel) and permutation entropy.
"""
import math
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.signal import hilbert, welch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import candidates as C  # noqa: E402


def region_labels(pos, n_regions=8, seed=0, iters=100):
    """Deterministic k-means on electrode positions -> region index per channel."""
    pos = np.asarray(pos, float)
    rng = np.random.default_rng(seed)
    cent = pos[rng.choice(len(pos), n_regions, replace=False)]
    for _ in range(iters):
        lab = np.argmin(((pos[:, None, :] - cent[None]) ** 2).sum(-1), 1)
        new = np.array([pos[lab == k].mean(0) if np.any(lab == k) else cent[k] for k in range(n_regions)])
        if np.allclose(new, cent):
            break
        cent = new
    return lab


def distant_pairs(pos, min_dist):
    pos = np.asarray(pos, float)
    d = np.sqrt(((pos[:, None] - pos[None]) ** 2).sum(-1))
    i, j = np.triu_indices(len(pos), 1)
    keep = d[i, j] >= min_dist
    return i[keep], j[keep]


def _wsmi_weights(m):
    from itertools import permutations
    perms = list(permutations(range(m)))
    k = len(perms)
    W = np.ones((k, k))
    for a, p in enumerate(perms):
        W[a, a] = 0
        W[a, perms.index(tuple(m - 1 - v for v in p))] = 0
    return W


def wsmi_global(ep, pairs, m=3, tau=8):
    """Median wSMI over the given channel pairs. tau=8 samples is 32 ms at
    250 Hz, the King et al. 2013 setting."""
    ids = np.stack([C._sym_ids(ep[c], m, tau)[0] for c in range(ep.shape[0])])
    k = math.factorial(m)
    W = _wsmi_weights(m)
    vals = np.empty(len(pairs[0]))
    for n, (a, b) in enumerate(zip(*pairs)):
        J = np.bincount(ids[a] * k + ids[b], minlength=k * k).reshape(k, k).astype(float)
        J /= J.sum()
        pa, pb = J.sum(1), J.sum(0)
        nz = J > 0
        vals[n] = (W[nz] * J[nz] * np.log(J[nz] / np.outer(pa, pb)[nz])).sum() / math.log(k)
    return float(np.median(vals))


def gc_regional(ep, labels, p=25):
    """Mean of pairwise Granger causality over ordered region pairs, regional
    signal = mean of its channels. p=25 samples is 100 ms at 250 Hz."""
    regs = [ep[labels == k].mean(0) for k in np.unique(labels)]
    vals = []
    for a in range(len(regs)):
        for b in range(a + 1, len(regs)):
            vals.append(C.granger_total(regs[a], regs[b], p=p) / 2)  # granger_total sums both directions
    return float(np.mean(vals))


def lz_spatiotemporal(ep, rng):
    """LZs: binarise each channel's Hilbert amplitude at its mean, read the
    channels x time matrix one time point at a time, and compare its
    compressed size with the same matrix after shuffling time points.

    Schartner et al. count Lempel-Ziv 76 phrases. The exact counter is
    quadratic and takes minutes on 91 x 2,500 bits, so this uses zlib
    (LZ77 + Huffman) compressed length as the complexity estimate; the
    normalisation by a time-shuffled copy is the same."""
    amp = np.abs(hilbert(ep, axis=1))
    b = (amp > amp.mean(1, keepdims=True)).astype(np.uint8)
    real = len(zlib.compress(np.packbits(b.T.reshape(-1)).tobytes(), 9))
    shuf = len(zlib.compress(np.packbits(b[:, rng.permutation(b.shape[1])].T.reshape(-1)).tobytes(), 9))
    return float(real / shuf)


def spectral_entropy(x, sf):
    f, p = welch(x, fs=sf, nperseg=min(256, len(x)))
    p = p[1:]
    p = p / p.sum()
    p = p[p > 0]
    return float(-(p * np.log(p)).sum() / math.log(len(f) - 1))


def score_epoch(ep, sf, pairs, labels, rng):
    out = {
        'LZC_mean': float(np.mean([C.lzc_ks(ep[c]) for c in range(ep.shape[0])])),
        'SpecEnt_mean': float(np.mean([spectral_entropy(ep[c], sf) for c in range(ep.shape[0])])),
        'PE_mean': float(np.mean([C.perm_entropy(ep[c], m=4, tau=1) for c in range(ep.shape[0])])),
        'wSMI_global': wsmi_global(ep, pairs),
        'GC_regional': gc_regional(ep, labels),
        'LZs': lz_spatiotemporal(ep, rng),
    }
    return out
