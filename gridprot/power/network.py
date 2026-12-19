"""Network topology, admittance matrices and sequence networks.

A ``Topology`` describes which branch ends are connected (breaker states) and where a shunt fault
sits (on a bus, or at a fraction ``m`` along a line, which inserts an internal fault node). From it
we build:

* the positive-sequence bus admittance matrix (complex, with constant-impedance loads),
* the negative- and zero-sequence admittance matrices used to reduce an unbalanced shunt fault to
  an equivalent positive-sequence shunt (the classic "fault shunt" method, Kundur 1994, Sec. 13.x;
  Anderson, "Analysis of Faulted Power Systems", 1973),
* the branch-section list that relays use to compute terminal currents.

When one end of a line is open, the line's series element is dropped and only the half-line
charging at the connected end is kept (open-ended line approximation).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .case9 import B0_OVER_B1, Z0_OVER_Z1, Branch, Case


@dataclass(frozen=True)
class Fault:
    kind: str  # "3ph", "slg" (phase A to ground), "ll" (phase B to C)
    branch: str | None = None  # line name, or None for a bus fault
    m: float = 0.5  # fraction along the line from its "f" end
    bus: int | None = None  # bus fault
    rf: float = 0.001  # fault resistance [pu]


@dataclass(frozen=True)
class Section:
    """A piece of a branch between two network nodes (bus or fault node)."""

    branch: str
    a: int  # node index (0-based)
    b: int
    z: complex
    ysh: complex  # half charging at each end
    kind: str


@dataclass
class Topology:
    case: Case
    open_ends: set[tuple[str, int]] = field(default_factory=set)  # (branch name, bus) breaker open
    fault: Fault | None = None
    load_scale: dict[int, complex] = field(default_factory=dict)  # bus -> extra load P+jQ at 1 pu V

    def copy(self) -> "Topology":
        return Topology(self.case, set(self.open_ends), self.fault, dict(self.load_scale))


class Network:
    """Admittance matrices for one topology. Node i (0-based) is bus i+1; node 9 is the fault node."""

    def __init__(self, topo: Topology, v0: np.ndarray, gen_buses: list[int]):
        self.topo = topo
        case = topo.case
        self.n_bus = case.n_bus
        f = topo.fault
        self.fault_node: int | None = None
        if f is not None:
            if f.branch is not None:
                self.fault_node = self.n_bus  # extra internal node
            else:
                self.fault_node = f.bus - 1
        self.n = self.n_bus + (1 if (f is not None and f.branch is not None) else 0)
        self.sections = self._sections()
        self.branch_by_name = {b.name: b for b in case.branches}

        # Constant-impedance loads from the base case at the initial voltage (v0 at load buses).
        self.y_load = np.zeros(self.n, complex)
        for bus, s in case.load.items():
            s_tot = s + topo.load_scale.get(bus, 0.0)
            self.y_load[bus - 1] = np.conj(s_tot) / abs(v0[bus - 1]) ** 2 if s_tot != 0 else 0.0
        for bus, s in topo.load_scale.items():
            if bus not in case.load:
                self.y_load[bus - 1] = np.conj(s) / abs(v0[bus - 1]) ** 2

        self.Y1 = self._ybus(seq=1)
        self.y_gen2 = {g: 1.0 / (1j * m.x2) for g, m in zip(gen_buses, case.machines)}
        self.Y2 = self.Y1 + np.diag(self.y_load)  # loads appear in the negative-sequence network
        for g, y in self.y_gen2.items():
            self.Y2[g - 1, g - 1] += y
        self.Y0 = self._ybus(seq=0)
        self.y_fault = 0.0 + 0.0j
        self.zf2 = self.zf0 = None
        if f is not None and self._fault_energized():
            fn = self.fault_node
            if f.kind == "3ph":
                self.y_fault = 1.0 / f.rf
            else:
                z2 = self._thevenin(self.Y2, fn)
                self.zf2 = z2
                if f.kind == "slg":
                    z0 = self._thevenin(self.Y0, fn)
                    self.zf0 = z0
                    self.y_fault = 1.0 / (z2 + z0 + 3 * f.rf)
                elif f.kind == "ll":
                    self.y_fault = 1.0 / (z2 + f.rf)
                else:
                    raise ValueError(f.kind)
            self.Y1_f = self.Y1.copy()
            self.Y1_f[fn, fn] += self.y_fault
        else:
            self.Y1_f = self.Y1.copy()
        self.Y1_f = self.Y1_f + np.diag(self.y_load)
        # sequence impedance matrices for unbalanced-fault quantities
        self.Z2col = self.Z0col = None
        if self.zf2 is not None:
            self.Z2col = np.linalg.solve(self.Y2, np.eye(self.n)[:, self.fault_node])
            if self.zf0 is not None:
                self.Z0col = np.linalg.solve(self.Y0, np.eye(self.n)[:, self.fault_node])

    # ------------------------------------------------------------------
    def _fault_energized(self) -> bool:
        f = self.topo.fault
        if f.branch is None:
            return True
        return any(s.branch == f.branch and (s.a == self.fault_node or s.b == self.fault_node) and s.z != 0
                   and (s.a != s.b) for s in self.sections)

    def _sections(self) -> list[Section]:
        topo = self.topo
        out: list[Section] = []
        f = topo.fault
        for br in topo.case.branches:
            fo = (br.name, br.f) in topo.open_ends
            to = (br.name, br.t) in topo.open_ends
            z = complex(br.r, br.x)
            ysh = 1j * br.b / 2
            if f is not None and f.branch == br.name:
                fn = self.n_bus
                m = f.m
                parts = [(br.f - 1, fn, m, fo), (fn, br.t - 1, 1 - m, to)]
                for k, (a, b, frac, is_open) in enumerate(parts):
                    if not is_open:
                        out.append(Section(br.name, a, b, z * frac, ysh * frac, br.kind))
                    else:
                        # keep only the charging at the fault-node side of this section
                        keep = b if k == 0 else a
                        out.append(Section(br.name, keep, keep, 0j, ysh * frac, br.kind))
                continue
            if fo and to:
                continue
            if fo or to:
                keep = br.t - 1 if fo else br.f - 1
                out.append(Section(br.name, keep, keep, 0j, ysh, br.kind))
                continue
            out.append(Section(br.name, br.f - 1, br.t - 1, z, ysh, br.kind))
        return out

    def _ybus(self, seq: int) -> np.ndarray:
        Y = np.zeros((self.n, self.n), complex)
        for s in self.sections:
            if seq == 0:
                if s.kind == "xfmr":
                    # delta-wye(grounded): shunt reactance at the HV (wye) side, which is node b
                    if s.a != s.b:
                        Y[s.b, s.b] += 1.0 / s.z
                    continue
                z = s.z * Z0_OVER_Z1
                ysh = s.ysh * B0_OVER_B1
            else:
                z, ysh = s.z, s.ysh
            if s.a == s.b:  # open-ended charging only
                Y[s.a, s.a] += ysh
                continue
            y = 1.0 / z
            Y[s.a, s.a] += y + ysh
            Y[s.b, s.b] += y + ysh
            Y[s.a, s.b] -= y
            Y[s.b, s.a] -= y
        # tiny shunt keeps isolated nodes (e.g. de-energised buses) non-singular
        Y += np.eye(self.n) * 1e-9
        return Y

    @staticmethod
    def _thevenin(Y: np.ndarray, node: int) -> complex:
        e = np.zeros(Y.shape[0], complex)
        e[node] = 1.0
        return complex(np.linalg.solve(Y, e)[node])

    # ------------------------------------------------------------------
    def thevenin1(self, node: int, gen_buses: list[int], x_gen: list[float]) -> complex:
        """Positive-sequence Thevenin impedance at a node with generators behind given reactances."""
        Y = self.Y1 + np.diag(self.y_load)
        Y = Y.copy()
        for g, x in zip(gen_buses, x_gen):
            Y[g - 1, g - 1] += 1.0 / (1j * x)
        return self._thevenin(Y, node)

    def section_current(self, s: Section, V: np.ndarray, at: int, seq: int = 1) -> complex:
        """Current flowing from node ``at`` into the section (pu)."""
        if s.a == s.b:
            return 0j
        z, ysh = s.z, s.ysh
        if seq == 0:
            if s.kind == "xfmr":
                return 0j  # transformer zero-sequence currents are not needed by the line relays
            z, ysh = z * Z0_OVER_Z1, ysh * B0_OVER_B1
        other = s.b if at == s.a else s.a
        return (V[at] - V[other]) / z + V[at] * ysh


def branch_by_name(case: Case, name: str) -> Branch:
    for b in case.branches:
        if b.name == name:
            return b
    raise KeyError(name)
