import numpy as np
import pytest

from gridprot.power.network import Fault
from gridprot.protection.elements import (
    BreakerFailure50BF,
    DefiniteTimer,
    DftEstimator,
    InverseTimeOC,
    Undervoltage27,
    iec_trip_time,
    mho_operates,
    synth,
)
from gridprot.protection.scheme import LineIED, LineSettings
from gridprot.protection.shortcircuit import ShortCircuit, terminal


@pytest.mark.parametrize("curve,k,alpha", [("SI", 0.14, 0.02), ("VI", 13.5, 1.0), ("EI", 80.0, 2.0), ("LTI", 120.0, 1.0)])
@pytest.mark.parametrize("m", [1.5, 2.0, 5.0, 10.0, 20.0])
def test_iec_curves_match_formula(curve, k, alpha, m):
    tms = 0.3
    assert iec_trip_time(curve, m, tms) == pytest.approx(tms * k / (m**alpha - 1))


def test_iec_reference_values():
    # IEC 60255-151 standard inverse at TMS 1: 10x -> 2.97 s, 2x -> 10.03 s
    assert iec_trip_time("SI", 10, 1.0) == pytest.approx(2.971, abs=1e-3)
    assert iec_trip_time("SI", 2, 1.0) == pytest.approx(10.029, abs=1e-3)
    assert iec_trip_time("SI", 1.0, 1.0) == np.inf


@pytest.mark.parametrize("curve", ["SI", "VI", "EI"])
def test_inverse_time_integration_equals_formula(curve):
    dt = 1 / 960
    el = InverseTimeOC(pickup=0.2, curve=curve, tms=0.2)
    i = 1.0
    t = 0.0
    while not el.update(i, dt):
        t += dt
    assert t == pytest.approx(iec_trip_time(curve, i / 0.2, 0.2), abs=dt)


def test_dft_exact_in_steady_state_and_one_cycle_transient():
    est = DftEstimator(2, 16)
    ph = np.array([1.0 * np.exp(0.3j), 0.5 * np.exp(-1.1j)])
    est.prefill(ph)
    out = est.push(synth(ph, est.k))
    assert np.allclose(out, ph, atol=1e-12)
    new = ph * 0.2
    for k in range(15):
        out = est.push(synth(new, est.k))
        assert not np.allclose(out, new, atol=1e-6)
    out = est.push(synth(new, est.k))
    assert np.allclose(out, new, atol=1e-12)


def test_mho_circle_boundary():
    zr = 0.1 * np.exp(1j * np.radians(80))
    i = 1.0 + 0j
    pol = 1.0 + 0j
    assert mho_operates(zr, 0.5 * zr * i, i, pol * zr / abs(zr))  # centre of the circle
    assert not mho_operates(zr, 1.05 * zr * i, i, zr / abs(zr))  # just beyond the reach
    assert mho_operates(zr, 0.95 * zr * i, i, zr / abs(zr))
    # reverse fault: current flows out of the line (i = -1), apparent impedance -0.05 Zr
    assert not mho_operates(zr, 0.05 * zr, -1.0 + 0j, zr / abs(zr))


def test_timers_uv_and_bf():
    tm = DefiniteTimer(0.3)
    assert not tm.update(True, 0.0) and not tm.update(True, 0.29) and tm.update(True, 0.3)
    assert not tm.update(False, 0.31)
    uv = Undervoltage27(0.9, 0.4)
    assert uv.update(0.85, 1.0) == (True, False)
    assert uv.update(0.85, 1.4) == (True, True)
    assert uv.update(0.95, 1.5) == (False, False)
    bf = BreakerFailure50BF(0.1, 0.15)
    bf.start(0.0)
    assert not bf.update(5.0, 0.149)
    assert bf.update(5.0, 0.15)
    bf2 = BreakerFailure50BF(0.1, 0.15)
    bf2.start(0.0)
    assert not bf2.update(0.01, 0.1)  # breaker opened: current gone -> reset
    assert not bf2.update(5.0, 0.2)


@pytest.fixture(scope="module")
def sc():
    return ShortCircuit()


def _ied(name):
    from gridprot.power.case9 import wscc9

    br = next(b for b in wscc9().branches if b.name == name.split("_")[1])
    bus = int(name.split("_B")[1])
    return br, LineIED(None, br.name, bus, br.t if bus == br.f else br.f, complex(br.r, br.x), LineSettings())


@pytest.mark.parametrize("kind", ["3ph", "slg", "ll"])
def test_zone1_reach_close_to_80_percent(sc, kind):
    br, ied = _ied("IED_L57_B5")
    v1m = sc.pf.V[4]

    def z1(x):
        v, i = terminal(sc.solve(Fault(kind, branch="L57", m=x)), "L57", 5)
        return ied.zones(v, i, v1m)[0]

    assert z1(0.75) and not z1(0.82)


def test_zone1_does_not_see_adjacent_line_faults(sc):
    br, ied = _ied("IED_L57_B5")
    for kind in ("3ph", "slg", "ll"):
        for m in (0.02, 0.5):
            v, i = terminal(sc.solve(Fault(kind, branch="L78", m=m)), "L57", 5)
            z1, _z2, _ = ied.zones(v, i, sc.pf.V[4])
            assert not z1


def test_no_operation_on_load_up_to_150_percent(sc):
    for name in ("IED_L57_B5", "IED_L57_B7", "IED_L45_B4", "IED_L89_B9"):
        br, ied = _ied(name)
        v, i = terminal(sc.solve(None, load_factor=1.5), br.name, ied.bus)
        z1, z2, _ = ied.zones(v, i, sc.pf.V[ied.bus - 1])
        assert not z1 and not z2


def test_committed_reach_and_security_results(results):
    d = results("reach_coordination.json")
    assert d["zone1_operations_for_external_faults"] == []
    # only terminals of other lines are counted: 6 lines x 5 positions x 10 terminals per fault type
    assert d["security_evaluations_by_condition"] == {"nominal": 900, "statcom_1pu_infeed": 900, "load_x1.5": 900,
                                                      "rf_10ohm": 600}
    assert d["security_relay_evaluations"] == 3300
    assert d["zone2_misses_at_99pct_of_own_line"] == []
    lo, hi = d["zone1_reach_bolted_min_max_pct"]
    assert 75 <= lo <= hi <= 80
    assert d["coordination_51N"]["min_cti_s"] >= 0.3
    for v in d["load_encroachment"].values():
        assert v["zone2_operations"] == 0
