"""Static (phasor) short-circuit calculation used for reach, security and coordination studies.

Generators are voltage sources E' behind X'd (classical, pre-fault E' from the power flow); loads are
constant impedances; unbalanced faults use the same sequence-network fault shunt as the dynamic
simulator. Optionally a STATCOM at its bus injects a fixed capacitive current magnitude (found by
fixed-point iteration on the PCC voltage angle), which is how it behaves at its current limit.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..power.case9 import Case, wscc9
from ..power.network import Fault, Network, Topology
from ..power.powerflow import solve

A = np.exp(2j * np.pi / 3)


@dataclass
class FaultState:
    net: Network
    V1: np.ndarray
    V2: np.ndarray | None
    V0: np.ndarray | None
    pre_V1: np.ndarray


class ShortCircuit:
    def __init__(self, case: Case | None = None):
        self.case = case or wscc9()
        self.pf = solve(self.case)
        self.gen_buses = [m.bus for m in self.case.machines]
        self.E = {}
        for m in self.case.machines:
            V = self.pf.V[m.bus - 1]
            I = np.conj(self.pf.S_gen[m.bus] / V)
            self.E[m.bus] = (V + 1j * m.xdp * I, m.xdp)

    def solve(self, fault: Fault | None, open_ends: set | None = None, statcom_iq: float = 0.0,
              statcom_bus: int = 5, load_factor: float = 1.0) -> FaultState:
        topo = Topology(self.case, set(open_ends or ()), fault)
        if load_factor != 1.0:
            topo.load_scale = {b: (load_factor - 1.0) * s for b, s in self.case.load.items()}
        net = Network(topo, self.pf.V, self.gen_buses)
        Y = net.Y1_f.copy()
        I = np.zeros(net.n, complex)
        for b, (e, x) in self.E.items():
            Y[b - 1, b - 1] += 1 / (1j * x)
            I[b - 1] += e / (1j * x)
        V1 = np.linalg.solve(Y, I)
        if statcom_iq:
            for _ in range(30):
                vb = V1[statcom_bus - 1]
                i_st = -1j * statcom_iq * vb / abs(vb)
                I2 = I.copy()
                I2[statcom_bus - 1] += i_st
                V1n = np.linalg.solve(Y, I2)
                if np.max(np.abs(V1n - V1)) < 1e-10:
                    V1 = V1n
                    break
                V1 = V1n
        V2 = V0 = None
        if fault is not None and fault.kind in ("slg", "ll") and net.Z2col is not None:
            If1 = net.y_fault * V1[net.fault_node]
            If2 = If1 if fault.kind == "slg" else -If1
            V2 = -net.Z2col * If2
            if fault.kind == "slg":
                V0 = -net.Z0col * If1
        return FaultState(net, V1, V2, V0, self.pf.V)


def phases(x1, x2, x0):
    x2 = 0j if x2 is None else x2
    x0 = 0j if x0 is None else x0
    return np.array([x0 + x1 + x2, x0 + A * A * x1 + A * x2, x0 + A * x1 + A * A * x2])


def terminal(fs: FaultState, branch: str, bus: int) -> tuple[np.ndarray, np.ndarray]:
    """Phase voltages at ``bus`` and phase currents into ``branch`` at ``bus``."""
    net = fs.net
    n = bus - 1
    v = phases(fs.V1[n], None if fs.V2 is None else fs.V2[n], None if fs.V0 is None else fs.V0[n])
    sec = None
    for s in net.sections:
        if s.branch == branch and s.a != s.b and n in (s.a, s.b):
            sec = s
            break
    if sec is None:
        return v, np.zeros(3, complex)
    i1 = net.section_current(sec, fs.V1, n, 1)
    i2 = net.section_current(sec, fs.V2, n, 1) if fs.V2 is not None else None
    i0 = net.section_current(sec, fs.V0, n, 0) if fs.V0 is not None else None
    return v, phases(i1, i2, i0)
