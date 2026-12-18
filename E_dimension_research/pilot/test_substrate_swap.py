import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from substrate_swap import (analyze_crossover, cohens_d, curve_stats, demo,
                            r_audit, switch_continuity)


def test_curve_stats_shape_and_validation():
    s = curve_stats([1, 2, 3, 4, 5.0])
    assert s["n"] == 5 and s["mean"] == 3.0
    for bad in ([1, 2], [1, 2, np.nan, 4, 5]):
        with pytest.raises(ValueError):
            curve_stats(bad)


def test_cohens_d_sign_and_zero():
    a = np.array([2.0, 2.1, 1.9, 2.0])
    b = np.array([0.0, 0.1, -0.1, 0.0])
    assert cohens_d(a, b) > 1.0
    assert cohens_d(a, a) == 0.0


def test_switch_continuity_flags_a_level_jump():
    rng = np.random.default_rng(0)
    pre = rng.normal(0, 1, 120)
    post = np.concatenate([rng.normal(5, 1, 80), rng.normal(0, 1, 40)])
    got = switch_continuity(pre, post)
    assert got["n_pre"] == 120 and got["n_post"] == 120
    assert got["mean_shift_sd"] > 1.0
    assert got["transient_index"] is not None and got["transient_index"] < 90


def test_crossover_recovers_added_effects():
    rng = np.random.default_rng(1)
    cells = {}
    for a, sub in (("A", 0.0), ("B", 2.0)):
        for b, hist in (("H1", 1.0), ("H2", -1.0)):
            cells[f"{a}|{b}"] = [
                (rng.normal(0, 0.3, 80) + sub + hist).tolist() for _ in range(3)
            ]
    got = analyze_crossover(cells)["stats"]
    assert got["mean"]["effect_substrate"] == pytest.approx(-2.0, abs=0.15)
    assert got["mean"]["effect_history"] == pytest.approx(2.0, abs=0.15)
    assert abs(got["mean"]["interaction"]) < 0.15
    shares = got["mean"]["variance_share"]
    assert sum(shares.values()) == pytest.approx(1.0)
    assert shares["history"] > 0.3 and shares["substrate"] > 0.3


def test_crossover_rejects_missing_cell():
    with pytest.raises(ValueError):
        analyze_crossover({"A|H1": [[1, 2, 3, 4]], "A|H2": [[1, 2, 3, 4]],
                           "B|H1": [[1, 2, 3, 4]]})


def test_r_audit_reads_real_columns(tmp_path):
    header = "time,C,Phi,R_obs,R_theory,D_eff,sigma,stage\n"
    rows = []
    for stage, phi in (("Sleep stage W", 20.0), ("Sleep stage R", 18.0),
                       ("Sleep stage 4", 6.0), ("Sleep stage 3", 8.0)):
        for i in range(4):
            rows.append(f"0,0,{phi},{0.99 + i * 0.001},0,{0.2 + phi / 100},0,{stage}\n")
    path = tmp_path / "S000_R1.csv"
    path.write_text(header + "".join(rows))
    got = r_audit([str(path)])
    assert got["n_epochs"] == 16 and got["n_conscious"] == 8
    assert got["R"]["max"] > got["R"]["min"]
    assert np.isfinite(got["R"]["d_conscious_minus_unconscious"])
    assert "inert" in got["verdict"]


def test_demo_returns_both_analyses():
    got = demo(n=80, reps=2, seed=3)
    assert set(got["crossover"]["stats"]) == {"mean", "sd", "lag1", "roughness"}
    assert got["switch"]["n_pre"] > 0 and "calibration" in got["note"]
