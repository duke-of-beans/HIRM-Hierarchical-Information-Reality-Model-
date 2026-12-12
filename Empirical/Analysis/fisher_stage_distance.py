"""
Fisher-metric stage distance prototype (RC-03 backlog item, wo-20261204-95c3b348)
===================================================================================

Question: does the distance between sleep-stage distributions in (Phi, D)
space follow the stage ordering (W, N1, N2, N3, REM) better than Phi alone
does?

This is a cheap, parametric version of the "Fisher metric on EEG data"
backlog item (BACKLOG.md RC-03). Instead of estimating the Fisher metric from
raw neural data (the heavy, dependency-hungry sketch in
`Code/Tools/info_geometry.py`), it fits a Gaussian to the per-stage
distribution of the already-computed proxies (Phi, D_eff) from the Sleep-EDF
batch run (`Empirical/Results/Sleep_EDF_Batch/S*.csv`, ~94K epochs, 9
subjects, 17 recordings) and uses the closed-form KL divergence between
Gaussians as the basis for a Fisher-Rao-style distance.

Distance definitions
---------------------
- KL(p, q): closed-form KL divergence between two Gaussians (1-D or N-D).
- Jeffreys divergence J(p, q) = KL(p, q) + KL(q, p) (symmetric).
- Fisher-style distance = sqrt(J(p, q)). For two nearby distributions,
  J(p, q) is the second-order (quadratic-form) approximation to the squared
  Fisher-Rao geodesic distance, so sqrt(J) is a standard practical stand-in
  for the Fisher-Rao distance when no closed-form geodesic exists (true for
  general 2-D Gaussians with unequal covariance). For the 1-D case there is
  an exact closed form (the hyperbolic-plane / Rao distance for univariate
  normals); it is reported alongside sqrt(J) as a cross-check that the
  approximation is not misleading the comparison.

Test
----
Stage order is fixed to W=0, N1=1, N2=2, N3=3, REM=4 (as specified for this
prototype; this is a hypothesized linear "chain" position, not a claim that
REM is physiologically "deeper" than N3). For every stage pair, the
"chain distance" is |position_i - position_j|. Spearman correlation between
the 10 pairwise distances and the 10 chain distances tells us whether the
metric's distance ordering matches the hypothesized stage order. This is
computed twice: once with Phi alone (1-D Gaussian), once with (Phi, D_eff)
jointly (2-D Gaussian). A higher rho for the joint space is the finding the
task asks for.

Usage
-----
    python3 fisher_stage_distance.py
    python3 fisher_stage_distance.py --glob "../Results/Sleep_EDF_Batch/S*.csv" \
        --out ../Results/Fisher_Stage_Distance/stage_distance.json
"""

from __future__ import annotations

import argparse
import csv
import glob
import itertools
import json
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

STAGE_ORDER = ["W", "N1", "N2", "N3", "REM"]
STAGE_POSITION = {name: i for i, name in enumerate(STAGE_ORDER)}

# AASM-style consolidation of the raw Sleep-EDF (R&K) stage labels. R&K
# stages 3 and 4 (>20% and >50% delta power respectively) are merged into a
# single N3, matching the modern AASM scheme the requested order names.
# "Movement time" and "Sleep stage ?" are unscored/artifact epochs and are
# dropped, which is why 94,203 raw rows become the audit's familiar 94,182.
RAW_TO_STAGE = {
    "Sleep stage W": "W",
    "Sleep stage 1": "N1",
    "Sleep stage 2": "N2",
    "Sleep stage 3": "N3",
    "Sleep stage 4": "N3",
    "Sleep stage R": "REM",
}


def load_epochs(pattern: str) -> dict[str, dict[str, np.ndarray]]:
    """Read Phi/D_eff per stage from the Sleep-EDF batch CSVs.

    Returns {stage: {"Phi": array, "D": array}}.
    """
    values: dict[str, list[tuple[float, float]]] = {s: [] for s in STAGE_ORDER}
    n_rows = 0
    for path in sorted(glob.glob(pattern)):
        with open(path, newline="") as fh:
            for row in csv.DictReader(fh):
                stage = RAW_TO_STAGE.get(row["stage"])
                if stage is None:
                    continue  # Movement time / unscored
                values[stage].append((float(row["Phi"]), float(row["D_eff"])))
                n_rows += 1
    if n_rows == 0:
        raise FileNotFoundError(f"no epochs matched glob pattern {pattern!r}")
    out = {}
    for stage, rows in values.items():
        arr = np.asarray(rows, dtype=float).reshape(-1, 2)
        out[stage] = {"Phi": arr[:, 0], "D": arr[:, 1], "n": len(arr)}
    return out


def gaussian_1d(x: np.ndarray) -> tuple[float, float]:
    mu = float(np.mean(x))
    sigma = float(np.std(x, ddof=1))
    return mu, max(sigma, 1e-9)


def gaussian_nd(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mu = np.mean(x, axis=0)
    cov = np.cov(x, rowvar=False)
    # Ridge for numerical stability; proxy values are well-conditioned but a
    # tiny floor avoids a singular covariance on a pathological stage split.
    cov = cov + np.eye(cov.shape[0]) * 1e-9
    return mu, cov


def kl_gaussian_1d(mu1: float, s1: float, mu2: float, s2: float) -> float:
    return float(np.log(s2 / s1) + (s1**2 + (mu1 - mu2) ** 2) / (2 * s2**2) - 0.5)


def kl_gaussian_nd(mu1: np.ndarray, cov1: np.ndarray, mu2: np.ndarray, cov2: np.ndarray) -> float:
    k = mu1.shape[0]
    inv2 = np.linalg.inv(cov2)
    diff = mu2 - mu1
    _, logdet1 = np.linalg.slogdet(cov1)
    _, logdet2 = np.linalg.slogdet(cov2)
    return float(
        0.5
        * (np.trace(inv2 @ cov1) + diff @ inv2 @ diff - k + (logdet2 - logdet1))
    )


def fisher_rao_1d_normal(mu1: float, s1: float, mu2: float, s2: float) -> float:
    """Exact Fisher-Rao geodesic distance between two univariate normals."""
    arg = 1.0 + ((mu1 - mu2) ** 2 + 2 * (s1 - s2) ** 2) / (4 * s1 * s2)
    return float(np.sqrt(2.0) * np.arccosh(max(arg, 1.0)))


def pairwise_distances(
    stats: dict[str, tuple], kl_fn, dim: int, order: list[str] = STAGE_ORDER
) -> dict[tuple[str, str], dict]:
    position = {name: i for i, name in enumerate(order)}
    out = {}
    for a, b in itertools.combinations(STAGE_ORDER, 2):
        pa, pb = stats[a], stats[b]
        kl_ab = kl_fn(*pa, *pb)
        kl_ba = kl_fn(*pb, *pa)
        jeffreys = kl_ab + kl_ba
        out[(a, b)] = {
            "kl_ab": kl_ab,
            "kl_ba": kl_ba,
            "jeffreys": jeffreys,
            "fisher_style": float(np.sqrt(max(jeffreys, 0.0))),
            "chain_dist": abs(position[a] - position[b]),
        }
    return out


def spearman_vs_chain(pairs: dict[tuple[str, str], dict], key: str) -> tuple[float, float]:
    dist = [v[key] for v in pairs.values()]
    chain = [v["chain_dist"] for v in pairs.values()]
    rho, p = spearmanr(dist, chain)
    return float(rho), float(p)


def run(pattern: str, order: list[str] = STAGE_ORDER) -> dict:
    assert sorted(order) == sorted(STAGE_ORDER), f"order must permute {STAGE_ORDER}"
    epochs = load_epochs(pattern)
    counts = {s: epochs[s]["n"] for s in STAGE_ORDER}

    stats_1d = {s: gaussian_1d(epochs[s]["Phi"]) for s in STAGE_ORDER}
    stats_2d = {
        s: gaussian_nd(np.column_stack([epochs[s]["Phi"], epochs[s]["D"]]))
        for s in STAGE_ORDER
    }

    pairs_1d = pairwise_distances(stats_1d, kl_gaussian_1d, dim=1, order=order)
    pairs_2d = pairwise_distances(stats_2d, kl_gaussian_nd, dim=2, order=order)

    # Exact 1-D Fisher-Rao distance, reported as a cross-check on sqrt(Jeffreys).
    for (a, b), v in pairs_1d.items():
        v["fisher_rao_exact"] = fisher_rao_1d_normal(*stats_1d[a], *stats_1d[b])

    rho_1d, p_1d = spearman_vs_chain(pairs_1d, "fisher_style")
    rho_2d, p_2d = spearman_vs_chain(pairs_2d, "fisher_style")
    rho_1d_exact, p_1d_exact = spearman_vs_chain(pairs_1d, "fisher_rao_exact")

    return {
        "n_epochs_total": sum(counts.values()),
        "n_epochs_by_stage": counts,
        "stage_order": list(order),
        "gaussian_params_phi_only": {
            s: {"mu": mu, "sigma": sigma} for s, (mu, sigma) in stats_1d.items()
        },
        "gaussian_params_phi_d": {
            s: {"mu": mu.tolist(), "cov": cov.tolist()} for s, (mu, cov) in stats_2d.items()
        },
        "pairwise_phi_only": {f"{a}-{b}": v for (a, b), v in pairs_1d.items()},
        "pairwise_phi_d": {f"{a}-{b}": v for (a, b), v in pairs_2d.items()},
        "spearman_rho_distance_vs_chain_order": {
            "phi_only_sqrt_jeffreys": rho_1d,
            "phi_only_exact_fisher_rao": rho_1d_exact,
            "phi_d_sqrt_jeffreys": rho_2d,
        },
        "spearman_p_value": {
            "phi_only_sqrt_jeffreys": p_1d,
            "phi_only_exact_fisher_rao": p_1d_exact,
            "phi_d_sqrt_jeffreys": p_2d,
        },
    }


def main() -> None:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--glob",
        default=str(here / ".." / "Results" / "Sleep_EDF_Batch" / "S*.csv"),
        help="glob of per-recording CSVs with Phi/D_eff/stage columns",
    )
    parser.add_argument(
        "--out",
        default=str(here / ".." / "Results" / "Fisher_Stage_Distance" / "stage_distance.json"),
    )
    parser.add_argument(
        "--order",
        default=",".join(STAGE_ORDER),
        help="comma-separated chain order; audit order (N3/N4 merged): W,REM,N1,N2,N3",
    )
    args = parser.parse_args()

    result = run(args.glob, args.order.split(","))

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2))

    rho = result["spearman_rho_distance_vs_chain_order"]
    print(f"Epochs: {result['n_epochs_total']} ({result['n_epochs_by_stage']})")
    print("Spearman rho(distance, chain order position difference):")
    print(f"  Phi alone   (sqrt Jeffreys):      {rho['phi_only_sqrt_jeffreys']:.4f}")
    print(f"  Phi alone   (exact Fisher-Rao):   {rho['phi_only_exact_fisher_rao']:.4f}")
    print(f"  Phi + D_eff (sqrt Jeffreys):      {rho['phi_d_sqrt_jeffreys']:.4f}")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
