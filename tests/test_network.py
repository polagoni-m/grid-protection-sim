import numpy as np
import pytest

from gridprot.power.network import Fault
from gridprot.protection.shortcircuit import ShortCircuit, terminal


@pytest.fixture(scope="module")
def sc():
    return ShortCircuit()


def test_prefault_reproduces_power_flow(sc):
    fs = sc.solve(None)
    assert np.max(np.abs(fs.V1[:9] - sc.pf.V)) < 1e-9


def test_open_circuit_fault_node_changes_nothing(sc):
    fs0 = sc.solve(None)
    fs = sc.solve(Fault("3ph", branch="L57", m=0.37, rf=1e9))
    # splitting one pi-section into two moves part of the line charging to the internal node, so the
    # result is close to, not identical with, the unsplit line
    assert np.max(np.abs(fs.V1[:9] - fs0.V1[:9])) < 1e-3
    assert abs(fs.net.y_fault) < 1e-8


def test_slg_bus_fault_current_matches_sequence_formula(sc):
    # bolted SLG at bus 5: If = 3 V_pre / (Z1 + Z2 + Z0) with Thevenin impedances at bus 5
    fs = sc.solve(Fault("slg", bus=5, rf=1e-6))
    net = fs.net
    Y1 = net.Y1 + np.diag(net.y_load)
    for b, (_e, x) in sc.E.items():
        Y1[b - 1, b - 1] += 1 / (1j * x)
    z1 = np.linalg.solve(Y1, np.eye(net.n)[:, 4])[4]
    expected = 3 * sc.pf.V[4] / (z1 + net.zf2 + net.zf0 + 3e-6)
    i_f1 = net.y_fault * fs.V1[4]
    assert 3 * i_f1 == pytest.approx(expected, rel=1e-9)
    # phase-A voltage at the faulted bus is zero, phases B/C are not
    va = fs.V1[4] + fs.V2[4] + fs.V0[4]
    assert abs(va) < 1e-5
    assert abs(fs.V1[4]) > 0.3


def test_ll_fault_has_no_zero_sequence_and_equal_and_opposite_bc_currents(sc):
    fs = sc.solve(Fault("ll", branch="L46", m=0.5))
    assert fs.V0 is None
    _v, i = terminal(fs, "L46", 4)
    assert abs(i.sum()) < 1e-9  # no residual current
    assert abs(i[1]) > 2.0 and abs(i[1] + i[2]) < abs(i[1])


def test_open_breaker_isolates_line_current(sc):
    fs = sc.solve(None, open_ends={("L57", 5), ("L57", 7)})
    _v, i = terminal(fs, "L57", 5)
    assert np.all(i == 0)
