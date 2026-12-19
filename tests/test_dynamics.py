import numpy as np
import pytest

from gridprot.power import loops
from gridprot.power.network import Fault
from gridprot.power.simulator import Sim
from gridprot.power.statcom import StatcomParams, stiff_grid_step
from gridprot.study import run_case


@pytest.mark.parametrize("statcom", [None, StatcomParams()])
def test_flat_start_is_an_equilibrium(statcom):
    s = Sim(statcom=statcom)
    dm = np.zeros_like(s.x_m)
    ds = np.zeros_like(s.x_sc)
    V, _, _ = s._f(s.x_m, s.x_sc, dm, ds)
    assert np.abs(dm).max() < 1e-6
    if statcom is not None:
        assert np.abs(ds).max() < 1e-4
    assert np.max(np.abs(V[:9] - s.V0)) < 1e-8


def test_inner_current_loop_matches_design_time_constant():
    p = StatcomParams()
    t, iq = stiff_grid_step(p, 0.5, t_end=0.03)
    t63 = t[np.argmax(iq >= 0.5 * (1 - np.exp(-1)))]
    assert t63 == pytest.approx(p.tau_i, rel=0.05)
    assert iq[-1] == pytest.approx(0.5, rel=0.01)


def test_all_loops_have_margin():
    for m in loops.all_margins(StatcomParams()):
        assert m.pm_deg > 45, m
        assert m.gm_db > 6, m


def test_injection_agrees_with_linear_model(results):
    d = results("control_loops.json")
    for row in d["vref_injection_full_sim"]:
        assert abs(row["sim_gain_db"] - row["linear_gain_db"]) < 1.0
        dp = (row["sim_phase_deg"] - row["linear_phase_deg"] + 180) % 360 - 180
        assert abs(dp) < 5.0


def test_fault_regression_relay_cleared():
    run = run_case(0.25, statcom=True, fault=Fault("3ph", branch="L57", m=0.3), t_fault=0.1)
    soe = run.scheme.soe
    assert soe.first("IED_L57_B5", "trip") - 0.1 == pytest.approx(0.0125, abs=1.1e-3)
    assert soe.first("IED_L57_B7", "trip") - 0.1 == pytest.approx(0.0125, abs=1.1e-3)
    assert soe.first("52_L57_B5", "open") - soe.first("IED_L57_B5", "trip") == pytest.approx(0.050, abs=1e-6)
    tripped = {r[1] for r in soe.rows if r[2] == "trip"}
    assert tripped == {"IED_L57_B5", "IED_L57_B7"}
    assert run.tr["st_iq"].max() > 0.9  # STATCOM goes to full capacitive current during the fault


def test_committed_scenario_results(results):
    f = results("fault_voltage_support.json")
    assert f["with_statcom"]["v5_post_clear_min"] > f["without_statcom"]["v5_post_clear_min"] + 0.1
    assert f["with_statcom"]["other_ieds_tripped"] == [] == f["without_statcom"]["other_ieds_tripped"]
    p = results("pott_and_security.json")
    assert p["pott_speedup_ms"] > 250
    for k in ("slg_L78_50pct", "slg_L46_50pct"):
        assert p[k]["unwanted_trips"] == []
    b = results("breaker_failure.json")
    assert not b["stuck_breaker_opened"] and b["fault_isolated_ms"] < 250
    u = results("undervoltage_27.json")
    assert u["without_statcom"]["uv_trip"] and not u["with_statcom"]["uv_trip"]
    ls = results("statcom_loadstep.json")
    assert ls["with_statcom"]["v5_final_2s"] > ls["without_statcom"]["v5_final_2s"]
