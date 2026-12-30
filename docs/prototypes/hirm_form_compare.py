"""Compare C = Phi*R*D against additive, min and geometric-mean forms. Stdlib only.

Run: python3 docs/prototypes/hirm_form_compare.py
"""
import random

FORMS = {
    "product": lambda p, r, d: p * r * d,
    "additive": lambda p, r, d: (p + r + d) / 3,
    "min": lambda p, r, d: min(p, r, d),
    "geomean": lambda p, r, d: (p * r * d) ** (1 / 3),
}


def zero_collapse(f):
    """C when one factor is 0 and the others are 0.8."""
    return f(0, .8, .8)


def scale_exponent(f, x=(.5, .6, .7)):
    """k in C(s*x)=s^k*C(x); 1 = linear, 3 = cubic (homogeneity degree)."""
    import math
    return math.log(f(*(2 * v for v in x)) / f(*x)) / math.log(2)


def sensitivity(f, base=(.5, .5, .5), h=1e-6):
    """Elasticity dlnC/dlnx_i at base, per factor."""
    c = f(*base)
    out = []
    for i in range(3):
        b = list(base)
        b[i] *= 1 + h
        out.append(((f(*b) - c) / c) / h)
    return out


def imbalance_sensitivity(f, n=20000, seed=0):
    """Mean |elasticity| per factor over random inputs; spread = how unevenly factors matter."""
    rng = random.Random(seed)
    acc = [0, 0, 0]
    for _ in range(n):
        e = sensitivity(f, tuple(rng.uniform(.05, 1) for _ in range(3)))
        for i in range(3):
            acc[i] += abs(e[i])
    return [a / n for a in acc]


def report():
    lines = []
    for name, f in FORMS.items():
        lines.append(
            f"{name:9s} collapse(0,.8,.8)={zero_collapse(f):.3f} "
            f"scale_exp={scale_exponent(f):.3f} "
            f"elasticity@.5={[round(e, 3) for e in sensitivity(f)]} "
            f"mean|elast|rand={[round(e, 3) for e in imbalance_sensitivity(f)]}"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
