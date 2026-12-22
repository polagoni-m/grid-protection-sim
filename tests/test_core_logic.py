"""Unit tests for core protection / short-circuit / feed logic not covered by the scenario tests."""

import numpy as np
import pytest

from gridprot.comms.feed import load_feed, save_feed
from gridprot.power.case9 import Z0_OVER_Z1
from gridprot.power.network import Fault
from gridprot.protection.elements import (
    POL_ROT,
    InverseTimeOC,
    iec_trip_time,
    loop_quantities,
)
from gridprot.protection.scheme import SOE, Breaker, LineIED, LineSettings
from gridprot.protection.shortcircuit import ShortCircuit, phases, terminal

A = np.exp(2j * np.pi / 3)


# ----------------------------------------------------------------------------- elements
def test_iec_trip_time_vectorised_with_inf_at_and_below_pickup():
    m = np.array([0.5, 1.0, 2.0, 10.0])
    t = iec_trip_time("SI", m, 1.0)
    assert isinstance(t, np.ndarray) and t.shape == (4,)
    assert np.isinf(t[0]) and np.isinf(t[1])
    assert t[2] == pytest.approx(iec_trip_time("SI", 2.0, 1.0))
    assert t[3] == pytest.approx(iec_trip_time("SI", 10.0, 1.0))
    # inverse characteristic: more current, faster trip
    assert t[3] < t[2]


def test_inverse_time_oc_resets_instantly_below_pickup():
    dt = 1 / 960
    el = InverseTimeOC(pickup=0.2, curve="SI", tms=0.1)
    t_full = iec_trip_time("SI", 5.0, 0.1)
    # integrate for half of the operate time, then drop below pickup for one sample
    for _ in range(int(0.5 * t_full / dt)):
        assert not el.update(1.0, dt)
    assert el.acc == pytest.approx(0.5, abs=0.01)
    assert not el.update(0.2, dt)  # at pickup: no operation, accumulator cleared
    assert el.acc == 0.0
    # the full operate time is needed again after the reset
    n = 0
    while not el.update(1.0, dt):
        n += 1
    assert n * dt == pytest.approx(t_full, abs=dt)


def test_residual_compensation_gives_positive_sequence_line_impedance_for_slg():
    """For an SLG fault fed from one end, V_A / (I_A + k0 * 3I0) is Z1 of the faulted section."""
    z1 = 0.032 + 0.161j
    ied = LineIED(None, "L57", 5, 7, z1, LineSettings())
    assert ied.k0 == pytest.approx((Z0_OVER_Z1 - 1) / 3)
    x = 0.6  # fraction of the line to the fault
    ia = 2.0 * np.exp(-1.2j)
    i1 = i2 = i0 = ia / 3
    va = x * z1 * (i1 + i2) + x * Z0_OVER_Z1 * z1 * i0  # bolted fault: V_fault = 0
    ib = ic = 0j
    vb = A * A * 1.0  # healthy-phase voltages do not enter the AG loop
    vc = A * 1.0
    (vl, il), *_ = loop_quantities(va, vb, vc, ia, ib, ic, ied.k0)
    assert vl / il == pytest.approx(x * z1, rel=1e-12)


def test_balanced_fault_all_six_loops_see_the_same_impedance():
    z = 0.01 + 0.08j
    ia = 3.0 * np.exp(-1.3j)
    i = np.array([ia, A * A * ia, A * ia])
    v = z * i
    for vl, il in loop_quantities(*v, *i, k0=0.7):
        assert vl / il == pytest.approx(z, rel=1e-12)


def test_memory_polarisation_rotation_matches_each_loop_voltage_angle():
    v1 = 1.02 * np.exp(0.4j)
    v = np.array([v1, A * A * v1, A * v1])
    loops = loop_quantities(*v, *np.ones(3), k0=0.0)
    for k, (vl, _il) in enumerate(loops):
        pol = v1 * POL_ROT[k]
        assert np.angle(pol / vl) == pytest.approx(0.0, abs=1e-12)


# ----------------------------------------------------------------------------- static short circuit
@pytest.fixture(scope="module")
def sc():
    return ShortCircuit()


def test_phases_rebuilds_symmetrical_components():
    x1, x2, x0 = 1.0 + 0.2j, 0.3 - 0.1j, 0.05j
    p = phases(x1, x2, x0)
    # inverse transform recovers the sequence quantities
    assert (p[0] + A * p[1] + A * A * p[2]) / 3 == pytest.approx(x1)
    assert (p[0] + A * A * p[1] + A * p[2]) / 3 == pytest.approx(x2)
    assert p.sum() / 3 == pytest.approx(x0)
    # positive sequence only -> balanced set
    b = phases(x1, None, None)
    assert abs(b.sum()) < 1e-12 and np.allclose(np.abs(b), abs(x1))


def test_statcom_capacitive_infeed_raises_its_bus_voltage(sc):
    f = Fault("3ph", branch="L57", m=0.3)
    v0 = abs(sc.solve(f).V1[4])
    v1 = abs(sc.solve(f, statcom_iq=1.0).V1[4])
    assert v1 > v0
    # steady state too, and a larger current supports more
    n0, n1, n2 = (abs(sc.solve(None, statcom_iq=q).V1[4]) for q in (0.0, 0.5, 1.0))
    assert n0 < n1 < n2


@pytest.mark.parametrize("kind", ["3ph", "slg", "ll"])
def test_reverse_fault_is_outside_zones_1_and_2(sc, kind):
    """IED_L57_B5 looks towards bus 7; a fault on L45 is behind it."""
    from gridprot.power.case9 import wscc9

    br = next(b for b in wscc9().branches if b.name == "L57")
    ied = LineIED(None, "L57", 5, 7, complex(br.r, br.x), LineSettings())
    for m in (0.5, 0.9):
        v, i = terminal(sc.solve(Fault(kind, branch="L45", m=m)), "L57", 5)
        z1, z2, _ = ied.zones(v, i, sc.pf.V[4])
        assert not z1 and not z2


# ----------------------------------------------------------------------------- SOE, breaker, feed
def test_soe_first_and_csv_format(tmp_path):
    soe = SOE()
    soe.log(0.1, "IED_A", "trip", "21 zone 1")
    soe.log(0.15, "52_X", "open")
    soe.log(0.2, "IED_A", "trip reset")
    assert soe.first("IED_A") == 0.1
    assert soe.first(event="open") == 0.15
    assert soe.first("IED_B") is None
    p = tmp_path / "soe.csv"
    soe.to_csv(p)
    raw = p.read_bytes()
    assert b"\r\n" not in raw
    lines = raw.decode().splitlines()
    assert lines[0] == "t_ms,source,event,detail"
    assert lines[1] == "100.000,IED_A,trip,21 zone 1"


class _FakeSim:
    def __init__(self):
        self.t = 0.0
        self.scheduled = []
        self.opened = []

    def schedule(self, t, fn):
        self.scheduled.append((t, fn))

    def open_breaker(self, branch, bus):
        self.opened.append((branch, bus))


def test_breaker_opens_after_operating_time_and_ignores_repeat_commands():
    sim, soe = _FakeSim(), SOE()
    brk = Breaker(sim, soe, "L57", 5, op_time=0.05)
    brk.trip(0.1, "IED_L57_B5 21 zone 1")
    brk.trip(0.11, "again")
    assert len(sim.scheduled) == 1 and sim.scheduled[0][0] == pytest.approx(0.15)
    sim.t = 0.15
    sim.scheduled[0][1]()
    assert not brk.closed and sim.opened == [("L57", 5)]
    assert [e for _, _, e, _ in soe.rows] == ["open command", "open"]


def test_stuck_breaker_never_opens():
    sim, soe = _FakeSim(), SOE()
    brk = Breaker(sim, soe, "L78", 8, stuck=True)
    brk.trip(0.1, "IED_L78_B8")
    assert sim.scheduled == [] and brk.closed
    assert soe.first("52_L78_B8", "stuck (fails to open)") == 0.1


def test_feed_csv_round_trip(tmp_path):
    t = np.arange(0.0, 0.02, 0.002)
    cols = {"t": t, "V5": 0.99 + 0.001 * np.sin(t * 100), "52_L57_B5": (t >= 0.01).astype(float)}
    p = tmp_path / "feed.csv"
    save_feed(cols, p)
    back = load_feed(p)
    assert list(back) == list(cols)
    for k in cols:
        assert np.allclose(back[k], cols[k], rtol=1e-5, atol=1e-9)
