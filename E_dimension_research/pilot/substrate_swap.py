"""HYPOTHESIS PROTOTYPE (wo-20261218-e764a6e3): substrate-swap harness.

Converse of Prediction 2: hold the relational history fixed, change the model.
Provides (1) R-proxy audit on the committed Sleep-EDF batch, (2) single-switch
continuity measures, and (3) a 2x2 substrate x history variance decomposition.

Numeric series and metadata only; no chat text. Numpy only. Not wired in.
Run `--demo` to calibrate on constructed data, or `--r-audit` for the real R
audit. The current R proxy is inert; see 06_SUBSTRATE_SWAP_NOTE.md.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os

import numpy as np

STAT_NAMES = ("mean", "sd", "lag1", "roughness")
CONSCIOUS_STAGES = ("Sleep stage W", "Sleep stage R")


def curve_stats(x) -> dict:
    """Level and persistence descriptors for one numeric series."""
    x = np.asarray(x, dtype=float)
    if x.ndim != 1 or x.size < 4:
        raise ValueError("need a 1-D series with >= 4 points")
    if not np.all(np.isfinite(x)):
        raise ValueError("series contains non-finite values")
    d = x - x.mean()
    denom = float(np.dot(d, d))
    lag1 = float(np.dot(d[:-1], d[1:]) / denom) if denom > 0 else 0.0
    return {
        "n": int(x.size),
        "mean": float(x.mean()),
        "sd": float(x.std(ddof=1)),
        "lag1": lag1,
        "roughness": float(np.diff(x).std(ddof=1)),
    }


def cohens_d(a, b) -> float:
    """Standardised mean difference a - b (positive: a larger)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    return float((a.mean() - b.mean()) / pooled) if pooled > 0 else 0.0


def switch_continuity(pre, post, window: int = 10) -> dict:
    """Measures on one natural switch: continuity of the history across the seam."""
    pre, post = np.asarray(pre, float), np.asarray(post, float)
    sp, sq = curve_stats(pre), curve_stats(post)
    pooled_sd = np.sqrt((sp["sd"] ** 2 + sq["sd"] ** 2) / 2) or 1.0
    w = int(max(2, min(window, pre.size, post.size)))
    a, b = pre[-w:], post[:w]
    seam = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else 0.0
    lo, hi = sp["mean"] - sp["sd"], sp["mean"] + sp["sd"]
    transient = next((i for i in range(post.size) if lo <= post[i] <= hi), None)
    return {
        "n_pre": int(pre.size),
        "n_post": int(post.size),
        "mean_shift_sd": float(abs(sq["mean"] - sp["mean"]) / pooled_sd),
        "lag1_pre": sp["lag1"],
        "lag1_post": sq["lag1"],
        "seam_corr": seam,
        "sd_ratio_post_pre": float(sq["sd"] / sp["sd"]) if sp["sd"] > 0 else None,
        "roughness_ratio_post_pre": (
            float(sq["roughness"] / sp["roughness"]) if sp["roughness"] > 0 else None
        ),
        "transient_index": transient,
    }


def _two_way(y, levels_a, levels_b):
    """Balanced 2x2 ANOVA sums of squares for observations y[i, j, r]."""
    y = np.asarray(y, float)
    a, b, n = y.shape
    grand = y.mean()
    ma = y.mean(axis=(1, 2))
    mb = y.mean(axis=(0, 2))
    mab = y.mean(axis=2)
    ss_a = b * n * float(np.sum((ma - grand) ** 2))
    ss_b = a * n * float(np.sum((mb - grand) ** 2))
    ss_ab = n * float(
        np.sum((mab - ma[:, None] - mb[None, :] + grand) ** 2)
    )
    ss_e = float(np.sum((y - mab[:, :, None]) ** 2))
    ss_t = ss_a + ss_b + ss_ab + ss_e
    share = (lambda s: float(s / ss_t) if ss_t > 0 else 0.0)
    return {
        "grand_mean": float(grand),
        "effect_substrate": float(ma[0] - ma[1]),
        "effect_history": float(mb[0] - mb[1]),
        "interaction": float(
            (mab[0, 0] - mab[1, 0]) - (mab[0, 1] - mab[1, 1])
        ),
        "variance_share": {
            "substrate": share(ss_a),
            "history": share(ss_b),
            "interaction": share(ss_ab),
            "residual": share(ss_e),
        },
    }


def analyze_crossover(cells: dict) -> dict:
    """2x2 decomposition of every curve statistic.

    `cells` maps "A|H1", "A|H2", "B|H1", "B|H2" to a list of replicate series.
    Substrates are the first index (A, B); histories the second (H1, H2).
    """
    order_a, order_b = ("A", "B"), ("H1", "H2")
    for a in order_a:
        for b in order_b:
            key = f"{a}|{b}"
            if key not in cells:
                raise ValueError(f"missing cell {key}")
            if len(cells[key]) < 1:
                raise ValueError(f"cell {key} has no series")
    reps = {len(cells[f"{a}|{b}"]) for a in order_a for b in order_b}
    if len(reps) != 1:
        raise ValueError("cells must have the same number of replicates")
    out = {}
    for stat in STAT_NAMES:
        y = np.array(
            [
                [np.array([curve_stats(s)[stat] for s in cells[f"{a}|{b}"]]) for b in order_b]
                for a in order_a
            ]
        )
        out[stat] = _two_way(y, order_a, order_b)
    return {"cells": {k: len(v) for k, v in cells.items()}, "stats": out}


def _ar1(n, mu, phi, sigma, rng):
    x = np.empty(n)
    x[0] = mu + rng.normal(0, sigma / np.sqrt(1 - phi ** 2))
    for t in range(1, n):
        x[t] = mu + phi * (x[t - 1] - mu) + rng.normal(0, sigma)
    return x


def demo(n=240, reps=3, seed=7) -> dict:
    """Constructed 2x2: history shifts level, substrate shifts level+persistence.

    Calibration only. It says nothing about Limen or about E; it shows the
    decomposition recovers effects that were put in by hand.
    """
    rng = np.random.default_rng(seed)
    base, hist_level, sub_level = 0.0, 1.5, -1.0
    sub_phi = {"A": 0.3, "B": 0.7}
    cells = {}
    for a in ("A", "B"):
        for b, hshift in (("H1", hist_level), ("H2", -hist_level)):
            mu = base + hshift + (sub_level if a == "B" else 0.0)
            cells[f"{a}|{b}"] = [
                _ar1(n, mu, sub_phi[a], 1.0, rng).tolist() for _ in range(reps)
            ]
    pre = _ar1(120, 0.0, 0.4, 1.0, rng)
    post = np.concatenate([_ar1(20, 2.5, 0.4, 1.0, rng), _ar1(100, 0.0, 0.4, 1.0, rng)])
    return {
        "crossover": analyze_crossover(cells),
        "switch": switch_continuity(pre.tolist(), post.tolist()),
        "note": "constructed data; calibration, not a finding about Limen",
    }


def _read_rows(paths):
    for path in paths:
        with open(path, newline="") as fh:
            for row in csv.DictReader(fh):
                yield row


def r_audit(paths) -> dict:
    """Real R audit: effect size and correlation on the Sleep-EDF batch CSVs."""
    rows = list(_read_rows(paths))
    if not rows:
        raise ValueError("no rows found")
    get = lambda k: np.array([float(r[k]) for r in rows], float)
    R, Phi, D = get("R_obs"), get("Phi"), get("D_eff")
    conscious = np.array([r["stage"] in CONSCIOUS_STAGES for r in rows])
    if not conscious.any() or conscious.all():
        raise ValueError("need both conscious and unconscious stages")
    return {
        "n_files": len(paths),
        "n_epochs": int(R.size),
        "n_conscious": int(conscious.sum()),
        "R": {
            "d_conscious_minus_unconscious": cohens_d(R[conscious], R[~conscious]),
            "mean_conscious": float(R[conscious].mean()),
            "mean_unconscious": float(R[~conscious].mean()),
            "cv": float(R.std(ddof=1) / R.mean()),
            "min": float(R.min()),
            "max": float(R.max()),
            "r_phi": float(np.corrcoef(R, Phi)[0, 1]),
            "r_d": float(np.corrcoef(R, D)[0, 1]),
        },
        "Phi_d": cohens_d(Phi[conscious], Phi[~conscious]),
        "D_d": cohens_d(D[conscious], D[~conscious]),
        "r_phi_d": float(np.corrcoef(Phi, D)[0, 1]),
        "verdict": "R inert: no usable state separation; replace before any swap test",
    }


def _batch_paths(directory: str):
    return sorted(glob.glob(os.path.join(directory, "S*_R*.csv")))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--r-audit", metavar="DIR",
                    help="dir of Sleep-EDF batch CSVs (default: the committed batch)")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--switch", nargs=2, metavar=("PRE", "POST"),
                    help="two JSON numeric series around one switch")
    ap.add_argument("--design", help="JSON {cells: {'A|H1': [[...]], ...}}")
    args = ap.parse_args()
    if args.demo:
        print(json.dumps(demo(), indent=2))
        return
    if args.r_audit:
        print(json.dumps(r_audit(_batch_paths(args.r_audit)), indent=2))
        return
    if args.switch:
        load = lambda p: (lambda d: d["series"] if isinstance(d, dict) else d)(json.load(open(p)))
        print(json.dumps(switch_continuity(load(args.switch[0]), load(args.switch[1])), indent=2))
        return
    if args.design:
        cells = json.load(open(args.design))["cells"]
        print(json.dumps(analyze_crossover(cells), indent=2))
        return
    ap.error("give --r-audit DIR, --demo, --switch PRE POST or --design FILE")


if __name__ == "__main__":
    main()
