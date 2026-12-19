import numpy as np
import pytest

from gridprot.power.case9 import PUBLISHED_GEN, PUBLISHED_PF, Branch, Case, wscc9
from gridprot.power.powerflow import solve


def test_matches_published_anderson_fouad():
    pf = solve(wscc9())
    assert pf.mismatch < 1e-9
    for bus, (vm, va) in PUBLISHED_PF.items():
        v = pf.V[bus - 1]
        assert abs(abs(v) - vm) <= 0.0006  # published to 3 decimals
        assert abs(np.degrees(np.angle(v)) - va) <= 0.051  # published to 0.1 deg
    for bus, (p, q) in PUBLISHED_GEN.items():
        assert pf.S_gen[bus].real == pytest.approx(p, abs=6e-4)
        assert pf.S_gen[bus].imag == pytest.approx(q, abs=6e-4)


def test_two_bus_hand_calculation():
    # lossless line X = 0.1 pu, load 1.0 pu at unity pf: Q2 = 0 gives V2 = cos(d), P = V2 sin(d)/X
    case = Case(n_bus=2, branches=[Branch("L", 1, 2, 0.0, 0.1, 0.0)], load={2: 1.0 + 0j}, gen_p={},
                v_set={1: 1.0}, slack=1, machines=[])
    pf = solve(case)
    d = 0.5 * np.arcsin(2 * 0.1 * 1.0)
    assert abs(pf.V[1]) == pytest.approx(np.cos(d), abs=1e-9)
    assert np.angle(pf.V[1]) == pytest.approx(-d, abs=1e-9)


def test_agrees_with_pypower():
    pytest.importorskip("pypower")
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scenarios"))
    from pypower.api import ppoption, runpf
    from s01_powerflow import pypower_case

    res, ok = runpf(pypower_case(wscc9()), ppoption(VERBOSE=0, OUT_ALL=0))
    pf = solve(wscc9())
    assert ok
    assert np.max(np.abs(res["bus"][:, 7] - np.abs(pf.V))) < 1e-8
    assert np.max(np.abs(res["bus"][:, 8] - np.degrees(np.angle(pf.V)))) < 1e-6
