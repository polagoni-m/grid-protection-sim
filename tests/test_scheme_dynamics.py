"""Dynamic regression tests that re-run short simulations instead of reading committed results:
POTT vs step-distance timing, the GOOSE transfer delay, breaker-failure timing and the STATCOM
steady state (droop law, PLL alignment)."""

import numpy as np
import pytest

from gridprot.power import statcom as st
from gridprot.power.network import Fault
from gridprot.protection.scheme import LineSettings
from gridprot.study import run_case

T_F = 0.1
F90 = Fault("slg", branch="L57", m=0.9)  # zone 2 for the bus-5 relay, zone 1 for the bus-7 relay


def _trip(soe, ied):
    row = next(r for r in soe.rows if r[1] == ied and r[2] == "trip")
    return row[0] - T_F, row[3]


def test_pott_trips_on_permissive_after_goose_delay():
    run = run_case(0.12, statcom=False, fault=F90, t_fault=T_F)
    soe = run.scheme.soe
    t5, why5 = _trip(soe, "IED_L57_B5")
    t7, why7 = _trip(soe, "IED_L57_B7")
    assert "zone 1" in why7 and "POTT" in why5
    assert t5 == pytest.approx(0.01354, abs=2e-4)
    # permissive keyed by the bus-7 relay arrives exactly one GOOSE transfer delay (3 ms) later
    t_tx = next(r[0] for r in soe.rows if r[1] == "IED_L57_B7" and r[2] == "GOOSE publish" and "ProTx=True" in r[3])
    t_rx = next(r[0] for r in soe.rows if r[1] == "IED_L57_B5" and r[2] == "GOOSE rx permissive" and r[3].startswith("True"))
    assert t_rx - t_tx == pytest.approx(0.003, abs=1e-4)
    assert t5 + T_F >= t_rx - 1e-9  # the POTT trip never precedes the permissive
    assert {r[1] for r in soe.rows if r[2] == "trip"} == {"IED_L57_B5", "IED_L57_B7"}


def test_without_pott_bus5_waits_for_zone2_timer():
    run = run_case(0.45, statcom=False, fault=F90, t_fault=T_F, settings=LineSettings(pott=False))
    t5, why5 = _trip(run.scheme.soe, "IED_L57_B5")
    assert "zone 2" in why5
    assert t5 == pytest.approx(0.01354 + 0.300, abs=2e-4)


def test_breaker_failure_timer_and_goose_transfer():
    run = run_case(0.33, statcom=False, fault=Fault("slg", branch="L78", m=0.9), t_fault=T_F, stuck={("L78", 8)})
    soe = run.scheme.soe
    t_trip = soe.first("IED_L78_B8", "trip")
    t_bf = soe.first("IED_L78_B8", "50BF operate")
    t_rx = soe.first("IED_L89_B8", "GOOSE rx bus 50BF")
    assert t_bf - t_trip == pytest.approx(0.150, abs=2e-4)
    assert t_rx - t_bf == pytest.approx(0.003, abs=1e-4)
    assert soe.first("52_L89_B8", "open") - t_rx == pytest.approx(0.050, abs=1e-6)
    assert soe.first("52_L78_B8", "open") is None


def test_statcom_steady_state_droop_and_pll_alignment():
    run = run_case(0.8, statcom=True, load_step=(5, 0.6 + 0.4j), t_load=T_F, protection=False)
    sim, tr = run.sim, run.tr
    iq, vm = tr["st_iq"][-1], tr["st_vm"][-1]
    assert iq > 0.05  # capacitive support for the voltage dip
    # integral AC-voltage control with droop: v_ref - |V| - droop * iq -> 0
    assert sim.v_ref_sc - vm - sim.sc.droop * iq == pytest.approx(0.0, abs=2e-3)
    # the PLL angle follows the PCC voltage angle (which moved with the load step)
    V, _, _ = sim._f(sim.x_m, sim.x_sc, np.zeros_like(sim.x_m), np.zeros_like(sim.x_sc))
    err = (sim.x_sc[st.TH] - np.angle(V[4]) + np.pi) % (2 * np.pi) - np.pi
    assert abs(np.degrees(err)) < 0.5
