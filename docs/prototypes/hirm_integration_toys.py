"""HIRM integration term Phi on toy systems. Stdlib only (no numpy/scipy).

HIRM defines the integration term as (Master_Data/Framework/component_definitions.md):

    Phi = min_{partition}  I(whole) - I(parts)

and the repo's operational code (Code/Core/consciousness_measure.py) computes a
bipartition mutual information and clips it: `max(0, MI)`. This script evaluates
that quantity exactly on four toy systems:

    independent bits, two copied bits, an XOR pair, a noisy copy.

It computes three readings so we can see whether the redundancy trap bites:

    phi_hirm     : min over bipartitions of MI(A;B), clipped at 0
                   (exactly the repo code path, reproduced in pure stdlib)
    phi_unclipped: the same without the max(0, .) clip
    phi_naive    : I(whole) - sum_i I(part_i) = H(all) - sum_i H(x_i)
                   (the textbook "whole minus parts" that is known to go negative)

All distributions are exact and enumerated, so the numbers are exact to the
floating-point tolerance, not sampled. Run:

    python3 docs/prototypes/hirm_integration_toys.py
"""
import itertools
import math


# ---------------------------------------------------------------- information
def entropy(probs):
    """Shannon entropy in bits of an iterable of probabilities."""
    h = 0.0
    for p in probs:
        if p > 0.0:
            h -= p * math.log2(p)
    return h


def marginal(joint, indices):
    """Marginal distribution over the given variable indices."""
    out = {}
    for state, p in joint.items():
        key = tuple(state[i] for i in indices)
        out[key] = out.get(key, 0.0) + p
    return out


def h_joint(joint, indices=None):
    if indices is None:
        return entropy(joint.values())
    return entropy(marginal(joint, indices).values())


def mutual_information(joint, idx_a, idx_b):
    """I(A;B) = H(A) + H(B) - H(A,B), from an enumerated joint."""
    return h_joint(joint, idx_a) + h_joint(joint, idx_b) - h_joint(
        joint, tuple(idx_a) + tuple(idx_b)
    )


# ---------------------------------------------------------------- toy systems
def independent_bits():
    """X, Y uniform and independent."""
    joint = {}
    for x, y in itertools.product((0, 1), repeat=2):
        joint[(x, y)] = 0.25
    return joint, [(0,), (1,)]


def copied_bits():
    """Y = X exactly. Two parts carry the same information."""
    joint = {(0, 0): 0.5, (1, 1): 0.5}
    return joint, [(0,), (1,)]


def xor_pair():
    """X, Y independent uniform; Z = X XOR Y. Genuine synergy."""
    joint = {}
    for x, y in itertools.product((0, 1), repeat=2):
        joint[(x, y, x ^ y)] = 0.25
    # all nontrivial bipartitions, up to complement
    parts = [((0,), (1, 2)), ((1,), (0, 2)), ((2,), (0, 1))]
    return joint, parts


def noisy_copy(eps=0.1):
    """Y = X with probability 1-eps, else 1-X. Partly redundant, partly noisy."""
    joint = {}
    for x in (0, 1):
        joint[(x, x)] = 0.5 * (1.0 - eps)
        joint[(x, 1 - x)] = 0.5 * eps
    return joint, [(0,), (1,)]


SYSTEMS = {
    "independent": (independent_bits, None),
    "copied": (copied_bits, None),
    "xor": (xor_pair, None),
    "noisy_copy": (noisy_copy, None),
}


# ---------------------------------------------------------------- measures
def _bipartitions(parts):
    """Normalise a parts spec into a list of (idx_a, idx_b) pairs."""
    if parts and isinstance(parts[0][0], tuple):
        return parts
    a, b = parts
    return [(a, b)]


def phi_hirm(joint, parts, clip=True):
    """min over bipartitions of I(A;B); clipped at 0 to match repo code."""
    vals = [mutual_information(joint, a, b) for a, b in _bipartitions(parts)]
    phi = min(vals)
    if clip:
        phi = max(0.0, phi)
    return phi


def phi_naive(joint):
    """H(all) - sum_i H(x_i) = -(total correlation). Known to go negative."""
    n = len(next(iter(joint)))
    return h_joint(joint) - sum(h_joint(joint, (i,)) for i in range(n))


def evaluate(joint, parts):
    return {
        "phi_hirm": phi_hirm(joint, parts, clip=True),
        "phi_unclipped": phi_hirm(joint, parts, clip=False),
        "phi_naive": phi_naive(joint),
        "H_whole": h_joint(joint),
        "multi_information": -phi_naive(joint),
    }


def run_all():
    rows = {}
    for name, (builder, _) in SYSTEMS.items():
        joint, parts = builder()
        rows[name] = evaluate(joint, parts)
    return rows


def report():
    rows = run_all()
    lines = [
        f"{'system':12s} {'phi_hirm':>9s} {'unclipped':>10s} {'phi_naive':>10s} {'H_whole':>8s} {'TI':>6s}",
        "-" * 60,
    ]
    for name, r in rows.items():
        lines.append(
            f"{name:12s} {r['phi_hirm']:9.6f} {r['phi_unclipped']:10.6f} "
            f"{r['phi_naive']:10.6f} {r['H_whole']:8.6f} {r['multi_information']:6.4f}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
