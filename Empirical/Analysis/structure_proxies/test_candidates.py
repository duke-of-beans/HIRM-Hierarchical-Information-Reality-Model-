"""Tests for the candidate structure proxies and their surrogates (synthetic data only)."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidates as C  # noqa: E402


def _ar2(n, rng):
    x = np.zeros(n)
    e = rng.normal(size=n)
    for t in range(2, n):
        x[t] = 1.6 * x[t - 1] - 0.8 * x[t - 2] + e[t]
    return x


def test_surrogates_keep_each_channel_spectrum():
    rng = np.random.default_rng(0)
    ep = np.vstack([_ar2(3000, rng), _ar2(3000, rng)])
    for mv in (False, True):
        s = C.ft_surrogate(ep, np.random.default_rng(1), multivariate=mv)
        np.testing.assert_allclose(np.abs(np.fft.rfft(s, axis=1)), np.abs(np.fft.rfft(ep, axis=1)), rtol=1e-8, atol=1e-8)


def test_multivariate_surrogate_keeps_cross_spectrum_independent_does_not():
    rng = np.random.default_rng(2)
    a = _ar2(3000, rng)
    b = np.roll(a, 1) + 0.3 * rng.normal(size=3000)
    ep = np.vstack([a, b])
    cross = lambda x: np.fft.rfft(x[0]) * np.conj(np.fft.rfft(x[1]))
    mv = C.ft_surrogate(ep, np.random.default_rng(3), multivariate=True)
    np.testing.assert_allclose(cross(mv), cross(ep), rtol=1e-6, atol=1e-6)
    ind = C.ft_surrogate(ep, np.random.default_rng(3), multivariate=False)
    assert abs(np.corrcoef(ind)[0, 1]) < 0.3 < abs(np.corrcoef(ep)[0, 1])


def test_iaaft_keeps_amplitude_distribution():
    rng = np.random.default_rng(4)
    x = np.exp(_ar2(2000, rng) / 5)  # skewed values
    s = C.iaaft_surrogate(x, np.random.default_rng(5))[0]
    np.testing.assert_allclose(np.sort(s), np.sort(x))


def test_granger_sees_directed_coupling_and_drops_on_independent_surrogate():
    rng = np.random.default_rng(6)
    a = _ar2(3000, rng)
    b = np.zeros(3000)
    e = rng.normal(size=3000)
    for t in range(2, 3000):
        b[t] = 0.5 * b[t - 1] + 0.6 * a[t - 2] + e[t]
    real = C.granger_total(a, b)
    s = C.ft_surrogate(np.vstack([a, b]), np.random.default_rng(7))
    assert real > 0.2
    assert C.granger_total(s[0], s[1]) < 0.1 * real


def test_time_reversal_asymmetry_zero_for_linear_gaussian():
    rng = np.random.default_rng(8)
    lin = _ar2(3000, rng)
    saw = np.tile(np.linspace(0, 1, 30), 100) + 0.05 * rng.normal(size=3000)  # slow rise, sharp drop
    assert C.time_reversal_asymmetry(lin) < 0.1
    assert C.time_reversal_asymmetry(saw) > 0.5


def test_permutation_entropy_bounds():
    rng = np.random.default_rng(9)
    assert C.perm_entropy(rng.normal(size=3000)) > 0.98
    assert C.perm_entropy(np.arange(3000.0)) < 1e-9


def test_numba_lzc_matches_reference_loop():
    rng = np.random.default_rng(10)
    x = _ar2(1000, rng)
    b = (x > np.median(x)).astype(int).tolist()
    n = len(b); i, k, l, c = 0, 1, 1, 1
    while k + l <= n:
        if b[i + l - 1] == b[k + l - 1]:
            l += 1
        else:
            i += 1
            if i == k:
                c += 1; k += l; i = 0; l = 1
            else:
                l = 1
    c += 1
    assert math.isclose(C.lzc_ks(x), c / (n / math.log2(n)))


def test_rqa_det_matches_dense_reference():
    rng = np.random.default_rng(11)
    x = _ar2(400, rng)
    m, tau, theiler, rr = 3, 3, 5, 0.05
    n = len(x) - (m - 1) * tau
    emb = np.stack([x[i * tau:i * tau + n] for i in range(m)], 1).astype(np.float32)
    D = np.max(np.abs(emb[:, None, :] - emb[None, :, :]), axis=2)
    tri = np.triu(np.ones((n, n), bool), k=theiler + 1)
    d = D[tri]
    eps = np.partition(d, int(rr * len(d)))[int(rr * len(d))]
    R = (D <= eps) & tri
    nb = np.zeros_like(R); nb[1:, 1:] |= R[:-1, :-1]; nb[:-1, :-1] |= R[1:, 1:]
    assert math.isclose(C.rqa_det(x), (R & nb).sum() / R.sum(), rel_tol=1e-9)
