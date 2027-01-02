"""README statements about bus 5 and about where breaker failure isolates a fault, checked against the code."""

import json
from pathlib import Path

import pytest

from gridprot.power.case9 import wscc9
from gridprot.power.network import Fault
from gridprot.study import run_case

ROOT = Path(__file__).resolve().parents[1]
CASE = wscc9()
LINES = [b for b in CASE.branches if b.kind == "line"]
XFMR_BUSES = {bus for b in CASE.branches if b.kind == "xfmr" for bus in (b.f, b.t)}
T_F = 0.1


def test_bus_5_has_the_largest_load_and_the_lowest_voltage():
    buses = json.loads((ROOT / "results" / "powerflow.json").read_text(encoding="utf-8"))["buses"]
    assert max(CASE.load, key=lambda b: CASE.load[b].real) == 5
    assert min(buses, key=lambda b: b["vm"])["bus"] == 5


@pytest.mark.parametrize("line, bus", [(b, bus) for b in LINES for bus in (b.f, b.t)],
                         ids=lambda v: getattr(v, "name", v))
def test_breaker_failure_isolates_line_only_buses(line, bus):
    """STATCOM out of service. A breaker stuck at a bus with a step-up transformer leaves the generator feeding the fault."""
    fault = Fault("slg", branch=line.name, m=0.1 if bus == line.f else 0.9)  # 10 % from the bus
    run = run_case(0.45, statcom=False, fault=fault, t_fault=T_F, stuck={(line.name, bus)})
    soe, ied = run.scheme.soe, f"IED_{line.name}_B{bus}"
    assert soe.first(ied, "50BF operate") is not None
    isolated = soe.first(ied, "50BF reset") is not None
    assert isolated == (bus not in XFMR_BUSES)


@pytest.mark.parametrize("statcom", [False, True])
def test_the_statcom_can_keep_feeding_a_fault_at_its_own_bus(statcom):
    fault = Fault("3ph", branch="L57", m=0.1)  # 10 % from bus 5
    run = run_case(0.45, statcom=statcom, fault=fault, t_fault=T_F, stuck={("L57", 5)})
    soe = run.scheme.soe
    assert soe.first("IED_L57_B5", "50BF operate") is not None
    assert soe.first("52_L45_B5", "open") is not None  # the neighbouring line breaker did open
    assert (soe.first("IED_L57_B5", "50BF reset") is None) == statcom
