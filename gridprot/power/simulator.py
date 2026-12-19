"""Phasor-domain (RMS) time-domain simulator for the WSCC 9-bus system with an optional STATCOM.

* Generators: two-axis model + IEEE Type DC1 exciter (Sauer & Pai 1998, Ch. 7), constant mechanical
  torque (no governor; ASSUMPTION acceptable for the 1-3 s windows simulated here).
* Network: algebraic, solved every integration stage together with the salient stator equations
  (real 2n x 2n form, so X'd != X'q is handled exactly).
* Loads: constant impedance at the pre-disturbance voltage.
* Faults: shunt at a bus or at a point on a line; unbalanced faults use the sequence-network fault
  shunt; relays get negative/zero-sequence quantities from the sequence networks.
* Integration: Heun (explicit trapezoid) with a fixed step dt = 1/(60*16*20) s, so every 20th step is
  a relay sample at 16 samples/cycle.

The simulator owns the network state; protection objects are called at each relay sample and may
schedule breaker operations through ``Sim.open_breaker``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from . import statcom as st
from .case9 import Case, wscc9
from .network import Fault, Network, Topology
from .powerflow import solve as pf_solve

F0 = 60.0
WS = 2 * np.pi * F0
SAMPLES_PER_CYCLE = 16
STEPS_PER_SAMPLE = 20
DT = 1.0 / (F0 * SAMPLES_PER_CYCLE * STEPS_PER_SAMPLE)
A_OP = np.exp(2j * np.pi / 3)

NM = 7  # states per machine: delta, omega, Eq', Ed', Efd, VR, RF


@dataclass
class Snapshot:
    """Network solution at a relay sample instant."""

    t: float
    V1: np.ndarray  # positive-sequence node voltages
    V2: np.ndarray | None
    V0: np.ndarray | None
    net: Network


@dataclass
class Trace:
    t: list = field(default_factory=list)
    v: list = field(default_factory=list)  # |V| at all buses
    delta: list = field(default_factory=list)
    omega: list = field(default_factory=list)
    efd: list = field(default_factory=list)
    st_q: list = field(default_factory=list)
    st_iq: list = field(default_factory=list)
    st_iqref: list = field(default_factory=list)
    st_id: list = field(default_factory=list)
    st_vdc: list = field(default_factory=list)
    st_vm: list = field(default_factory=list)
    pe: list = field(default_factory=list)

    def arrays(self) -> dict[str, np.ndarray]:
        return {k: np.asarray(v) for k, v in self.__dict__.items()}


class Sim:
    def __init__(self, case: Case | None = None, statcom: st.StatcomParams | None = None,
                 record_every: int = STEPS_PER_SAMPLE):
        self.case = case or wscc9()
        # the STATCOM draws its converter losses from the grid in steady state
        extra = {statcom.bus: complex(statcom.p_loss_dc, 0.0)} if statcom is not None else None
        self.pf = pf_solve(self.case, extra_load=extra)
        self.V0 = self.pf.V.copy()
        self.gen_buses = [m.bus for m in self.case.machines]
        self.topo = Topology(self.case)
        self.t = 0.0
        self.k = 0
        self.record_every = record_every
        self.trace = Trace()
        self.events: list[tuple[float, Callable[[], None]]] = []
        self.sample_hooks: list[Callable[[Snapshot], None]] = []
        self.step_hooks: list[Callable[["Sim"], None]] = []
        self.sc = statcom
        self._init_machines()
        if self.sc is not None:
            self.x_sc, self.v_ref_sc = st.init_states(self.sc, self.V0[self.sc.bus - 1])
        else:
            self.x_sc = np.zeros(0)
            self.v_ref_sc = 0.0
        self._rebuild()

    # ------------------------------------------------------------------ setup
    def _init_machines(self):
        ms = self.case.machines
        ex = self.case.exciter
        n = len(ms)
        self.H = np.array([m.H for m in ms])
        self.D = np.array([m.D for m in ms])
        self.xd = np.array([m.xd for m in ms])
        self.xdp = np.array([m.xdp for m in ms])
        self.xq = np.array([m.xq for m in ms])
        self.xqp = np.array([m.xqp for m in ms])
        self.Td0p = np.array([m.Td0p for m in ms])
        self.Tq0p = np.array([m.Tq0p for m in ms])
        x = np.zeros((n, NM))
        self.Tm = np.zeros(n)
        self.Vref = np.zeros(n)
        for k, m in enumerate(ms):
            V = self.V0[m.bus - 1]
            S = self.pf.S_gen[m.bus]
            I = np.conj(S / V)
            E = V + 1j * m.xq * I
            delta = np.angle(E)
            rot = np.exp(-1j * (delta - np.pi / 2))
            idq = I * rot
            vdq = V * rot
            Id, Iq = idq.real, idq.imag
            Vd, Vq = vdq.real, vdq.imag
            Edp = Vd - m.xqp * Iq
            Eqp = Vq + m.xdp * Id
            Efd = Eqp + (m.xd - m.xdp) * Id
            VR = ex.KE * Efd
            RF = ex.KF / ex.TF * Efd
            self.Vref[k] = abs(V) + VR / ex.KA
            x[k] = [delta, 1.0, Eqp, Edp, Efd, VR, RF]
            self.Tm[k] = Edp * Id + Eqp * Iq + (m.xqp - m.xdp) * Id * Iq
        self.x_m = x

    def _rebuild(self):
        self.net = Network(self.topo, self.V0, self.gen_buses)
        n = self.net.n
        Y = self.net.Y1_f
        A = np.zeros((2 * n, 2 * n))
        A[0::2, 0::2] = Y.real
        A[0::2, 1::2] = -Y.imag
        A[1::2, 0::2] = Y.imag
        A[1::2, 1::2] = Y.real
        self.A0 = A
        self.gidx = np.array([g - 1 for g in self.gen_buses])
        self.r0 = 2 * self.gidx
        self.r1 = 2 * self.gidx + 1

    # ------------------------------------------------------------------ public API
    def schedule(self, t: float, fn: Callable[[], None]):
        self.events.append((t, fn))
        self.events.sort(key=lambda e: e[0])

    def apply_fault(self, fault: Fault):
        self.topo.fault = fault
        self._rebuild()

    def clear_fault(self):
        self.topo.fault = None
        self._rebuild()

    def open_breaker(self, branch: str, bus: int):
        self.topo.open_ends.add((branch, bus))
        self._rebuild()

    def close_breaker(self, branch: str, bus: int):
        self.topo.open_ends.discard((branch, bus))
        self._rebuild()

    def add_load(self, bus: int, s: complex):
        self.topo.load_scale[bus] = self.topo.load_scale.get(bus, 0) + s
        self._rebuild()

    # ------------------------------------------------------------------ dynamics
    def _network(self, xm: np.ndarray, i_sc: complex) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Solve network + stator; return node voltages and machine Id, Iq."""
        n = self.net.n
        delta = xm[:, 0]
        phi = delta - np.pi / 2
        c, s = np.cos(phi), np.sin(phi)
        # Machine Norton matrix in the network frame: I = G (V - E), G = R Minv R^T, with
        # R = rotation by phi = delta - pi/2 and Minv = [[0, -1/xd'], [1/xq', 0]] (stator, Rs = 0).
        a, b = 1.0 / self.xdp, 1.0 / self.xqp
        g11 = c * s * (a - b)
        g12 = -(s * s * b + c * c * a)
        g21 = c * c * b + s * s * a
        g22 = c * s * (b - a)
        A = self.A0.copy()
        rhs = np.zeros(2 * n)
        # E in network frame: (Ed' + j Eq') e^{j phi}
        E = (xm[:, 3] + 1j * xm[:, 2]) * np.exp(1j * phi)
        er, ei = E.real, E.imag
        r0, r1 = self.r0, self.r1
        A[r0, r0] -= g11
        A[r0, r1] -= g12
        A[r1, r0] -= g21
        A[r1, r1] -= g22
        rhs[r0] = -(g11 * er + g12 * ei)
        rhs[r1] = -(g21 * er + g22 * ei)
        if self.sc is not None:
            bi = self.sc.bus - 1
            rhs[2 * bi] += i_sc.real
            rhs[2 * bi + 1] += i_sc.imag
        sol = np.linalg.solve(A, rhs)
        V = sol[0::2] + 1j * sol[1::2]
        Vg = V[self.gidx]
        vdq = Vg * np.exp(-1j * phi)
        # i_dq = Minv (v_dq - e_dq)
        dvd = vdq.real - xm[:, 3]
        dvq = vdq.imag - xm[:, 2]
        Id = -a * dvq
        Iq = b * dvd
        return V, Id, Iq

    def _f(self, xm: np.ndarray, xs: np.ndarray, dxm: np.ndarray, dxs: np.ndarray):
        i_sc = complex(xs[st.I_R], xs[st.I_I]) if self.sc is not None else 0j
        V, Id, Iq = self._network(xm, i_sc)
        ex = self.case.exciter
        delta, w, Eqp, Edp, Efd, VR, RF = xm.T
        Vt = np.abs(V[self.gidx])
        Te = Edp * Id + Eqp * Iq + (self.xqp - self.xdp) * Id * Iq
        dxm[:, 0] = WS * (w - 1.0)
        dxm[:, 1] = (self.Tm - Te - self.D * (w - 1.0)) / (2 * self.H)
        dxm[:, 2] = (-Eqp - (self.xd - self.xdp) * Id + Efd) / self.Td0p
        dxm[:, 3] = (-Edp + (self.xq - self.xqp) * Iq) / self.Tq0p
        dxm[:, 4] = (-ex.KE * Efd + VR) / ex.TE
        dxm[:, 5] = (-VR + ex.KA * RF - ex.KA * ex.KF / ex.TF * Efd + ex.KA * (self.Vref - Vt)) / ex.TA
        dxm[:, 6] = (-RF + ex.KF / ex.TF * Efd) / ex.TF
        out = None
        if self.sc is not None:
            out = st.deriv(self.sc, xs, V[self.sc.bus - 1], self.v_ref_sc, dxs)
        return V, Te, out

    def step(self):
        dt = DT
        k1m = np.zeros_like(self.x_m)
        k1s = np.zeros_like(self.x_sc)
        V, Te, out = self._f(self.x_m, self.x_sc, k1m, k1s)
        xm1 = self.x_m + dt * k1m
        xs1 = self.x_sc + dt * k1s
        k2m = np.zeros_like(self.x_m)
        k2s = np.zeros_like(self.x_sc)
        self._f(xm1, xs1, k2m, k2s)
        # record/sample with the solution at the start of the step (consistent with states)
        if self.k % self.record_every == 0:
            self._record(V, Te, out)
        if self.k % STEPS_PER_SAMPLE == 0 and self.sample_hooks:
            snap = self.snapshot(V)
            for h in self.sample_hooks:
                h(snap)
        self.x_m = self.x_m + 0.5 * dt * (k1m + k2m)
        self.x_sc = self.x_sc + 0.5 * dt * (k1s + k2s)
        self.k += 1
        self.t = self.k * dt
        for h in self.step_hooks:
            h(self)
        while self.events and self.events[0][0] <= self.t + 1e-12:
            _, fn = self.events.pop(0)
            fn()

    def run(self, t_end: float):
        n = int(round(t_end / DT))
        while self.k < n:
            self.step()

    # ------------------------------------------------------------------ outputs
    def snapshot(self, V1: np.ndarray) -> Snapshot:
        net = self.net
        V2 = V0 = None
        f = self.topo.fault
        if f is not None and f.kind in ("slg", "ll") and net.Z2col is not None:
            If1 = net.y_fault * V1[net.fault_node]
            If2 = If1 if f.kind == "slg" else -If1
            V2 = -net.Z2col * If2
            if f.kind == "slg":
                V0 = -net.Z0col * If1
        return Snapshot(self.t, V1, V2, V0, net)

    def _record(self, V, Te, out):
        tr = self.trace
        tr.t.append(self.t)
        tr.v.append(np.abs(V[: self.case.n_bus]))
        tr.delta.append(self.x_m[:, 0].copy())
        tr.omega.append(self.x_m[:, 1].copy())
        tr.efd.append(self.x_m[:, 4].copy())
        tr.pe.append(Te.copy())
        if out is not None:
            tr.st_q.append(out.q)
            tr.st_iq.append(out.iq)
            tr.st_iqref.append(out.iq_ref)
            tr.st_id.append(out.id)
            tr.st_vdc.append(out.vdc)
            tr.st_vm.append(out.vm)


def phase_quantities(V0, V1, V2):
    """Return (a, b, c) phasors from sequence components (any may be None -> 0)."""
    z = 0j
    V0 = z if V0 is None else V0
    V2 = z if V2 is None else V2
    a = A_OP
    return V0 + V1 + V2, V0 + a * a * V1 + a * V2, V0 + a * V1 + a * a * V2
