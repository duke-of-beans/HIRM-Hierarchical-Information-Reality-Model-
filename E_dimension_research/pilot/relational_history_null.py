"""HYPOTHESIS PROTOTYPE (wo-20261203-eb3dfb8b): Prediction 2 pilot null model.

Question: do two affect-history curves from the same substrate but different
relational histories diverge more than a history-blind null predicts?

Inputs are numeric affect series only (e.g. per-session valence). No chat text.
Null model: both curves are draws from ONE AR(1) process (pooled parameters),
so any divergence is sampling noise plus whatever the shared substrate does.
Test: parametric bootstrap of the divergence vector under that null.

Blocked as evidence until the R independence test passes (see
04_SYNTHESIS_VERDICT.md). Numpy only. Run `--demo` for a synthetic calibration.
"""
from __future__ import annotations

import argparse
import json
import numpy as np

STAT_NAMES = ("mean", "sd", "lag1", "roughness")


def curve_stats(x) -> np.ndarray:
    """mean, sd, lag-1 autocorrelation, roughness (sd of successive diffs)."""
    x = np.asarray(x, dtype=float)
    if x.ndim != 1 or x.size < 4:
        raise ValueError("need a 1-D series with >= 4 points")
    if not np.all(np.isfinite(x)):
        raise ValueError("series contains non-finite values")
    sd = x.std(ddof=1)
    d = x - x.mean()
    denom = float(np.dot(d, d))
    lag1 = float(np.dot(d[:-1], d[1:]) / denom) if denom > 0 else 0.0
    return np.array([x.mean(), sd, lag1, np.diff(x).std(ddof=1)])


def divergence(a, b) -> np.ndarray:
    """Absolute stat differences, scaled so each is comparable: mean diff is
    scaled by pooled sd; the others are raw (sd, roughness in series units)."""
    sa, sb = curve_stats(a), curve_stats(b)
    pooled_sd = np.sqrt((sa[1] ** 2 + sb[1] ** 2) / 2) or 1.0
    out = np.abs(sa - sb)
    out[0] = out[0] / pooled_sd
    return out


def fit_ar1(x):
    """Return (mu, phi, sigma_innov) by moment estimates."""
    x = np.asarray(x, dtype=float)
    mu = x.mean()
    d = x - mu
    denom = float(np.dot(d, d))
    phi = float(np.dot(d[:-1], d[1:]) / denom) if denom > 0 else 0.0
    phi = float(np.clip(phi, -0.99, 0.99))
    var = x.var(ddof=1)
    return mu, phi, float(np.sqrt(max(var * (1 - phi ** 2), 1e-12)))


def simulate_ar1(n, mu, phi, sigma, rng):
    x = np.empty(n)
    x[0] = mu + rng.normal(0, sigma / np.sqrt(1 - phi ** 2))
    for t in range(1, n):
        x[t] = mu + phi * (x[t - 1] - mu) + rng.normal(0, sigma)
    return x


def null_test(a, b, n_boot: int = 500, seed: int = 0) -> dict:
    """Parametric-bootstrap p-values for each divergence stat under the
    pooled-AR(1) null. Reports the pooled fit so the null is inspectable."""
    rng = np.random.default_rng(seed)
    a, b = np.asarray(a, float), np.asarray(b, float)
    pooled = np.concatenate([a - a.mean(), b - b.mean()]) + (a.mean() + b.mean()) / 2
    mu, phi, sig = fit_ar1(pooled)
    obs = divergence(a, b)
    exceed = np.zeros(len(obs))
    for _ in range(n_boot):
        d = divergence(simulate_ar1(len(a), mu, phi, sig, rng),
                       simulate_ar1(len(b), mu, phi, sig, rng))
        exceed += d >= obs
    p = (exceed + 1) / (n_boot + 1)
    return {
        "null_fit": {"mu": mu, "phi": phi, "sigma": sig},
        "observed": dict(zip(STAT_NAMES, obs.tolist())),
        "p": dict(zip(STAT_NAMES, p.tolist())),
        "p_min_bonferroni": float(min(1.0, p.min() * len(p))),
    }


def calibrate(n=120, reps=200, n_boot=200, seed=1) -> dict:
    """Synthetic only: false-positive rate under the null, and power when the
    two curves have different AR dynamics. Says nothing about Greg/kid_greg."""
    rng = np.random.default_rng(seed)
    fp = hit = 0
    for i in range(reps):
        a = simulate_ar1(n, 0.0, 0.5, 1.0, rng)
        b0 = simulate_ar1(n, 0.0, 0.5, 1.0, rng)
        b1 = simulate_ar1(n, 0.0, 0.9, 1.0, rng)  # stickier affect
        fp += null_test(a, b0, n_boot, seed + i)["p_min_bonferroni"] < 0.05
        hit += null_test(a, b1, n_boot, seed + i)["p_min_bonferroni"] < 0.05
    return {"n_points": n, "reps": reps, "false_positive_rate": fp / reps,
            "power_phi_0.5_vs_0.9": hit / reps}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--a", help="JSON list or {'series': [...]} for curve A")
    ap.add_argument("--b", help="same, curve B")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--n-boot", type=int, default=500)
    args = ap.parse_args()
    if args.demo:
        print(json.dumps(calibrate(), indent=2))
        return
    if not (args.a and args.b):
        ap.error("give --a and --b JSON files (numeric series only) or --demo")
    load = lambda p: (lambda d: d["series"] if isinstance(d, dict) else d)(json.load(open(p)))
    print(json.dumps(null_test(load(args.a), load(args.b), args.n_boot), indent=2))


if __name__ == "__main__":
    main()
