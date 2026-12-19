"""Newton-Raphson power flow (polar form), as in Glover/Sarma/Overbye, Ch. 6."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .case9 import Case


@dataclass
class PFResult:
    V: np.ndarray  # complex bus voltages
    S_gen: dict[int, complex]  # generator bus -> injected P + jQ
    iterations: int
    mismatch: float


def ybus_base(case: Case) -> np.ndarray:
    n = case.n_bus
    Y = np.zeros((n, n), complex)
    for br in case.branches:
        a, b = br.f - 1, br.t - 1
        y = 1.0 / complex(br.r, br.x)
        ysh = 1j * br.b / 2
        Y[a, a] += y + ysh
        Y[b, b] += y + ysh
        Y[a, b] -= y
        Y[b, a] -= y
    return Y


def solve(case: Case, tol: float = 1e-10, max_iter: int = 20, extra_load: dict[int, complex] | None = None,
          q_inj: dict[int, float] | None = None) -> PFResult:
    """Solve the power flow. ``q_inj`` adds a fixed reactive injection (e.g. a STATCOM) at PQ buses."""
    n = case.n_bus
    Y = ybus_base(case)

    sl = case.slack - 1
    pv = [b - 1 for b in case.gen_p]
    pq = [i for i in range(n) if i != sl and i not in pv]
    P_spec = np.zeros(n)
    Q_spec = np.zeros(n)
    loads = dict(case.load)
    for bus, s in (extra_load or {}).items():
        loads[bus] = loads.get(bus, 0) + s
    for bus, s in loads.items():
        P_spec[bus - 1] -= s.real
        Q_spec[bus - 1] -= s.imag
    for bus, p in case.gen_p.items():
        P_spec[bus - 1] += p
    for bus, q in (q_inj or {}).items():
        Q_spec[bus - 1] += q
    Vm = np.ones(n)
    Va = np.zeros(n)
    for bus, v in case.v_set.items():
        Vm[bus - 1] = v
    pvpq = pv + pq
    mis = np.inf
    for it in range(1, max_iter + 1):
        V = Vm * np.exp(1j * Va)
        S = V * np.conj(Y @ V)
        dP = P_spec - S.real
        dQ = Q_spec - S.imag
        F = np.r_[dP[pvpq], dQ[pq]]
        mis = float(np.max(np.abs(F)))
        if mis < tol:
            break
        # Jacobian via complex derivatives (Zimmerman, MATPOWER dSbus_dV)
        Ibus = Y @ V
        dS_dVm = np.diag(V) @ np.conj(Y @ np.diag(V / np.abs(V))) + np.diag(np.conj(Ibus) * V / np.abs(V))
        dS_dVa = 1j * np.diag(V) @ np.conj(np.diag(Ibus) - Y @ np.diag(V))
        J = np.block([
            [dS_dVa.real[np.ix_(pvpq, pvpq)], dS_dVm.real[np.ix_(pvpq, pq)]],
            [dS_dVa.imag[np.ix_(pq, pvpq)], dS_dVm.imag[np.ix_(pq, pq)]],
        ])
        dx = np.linalg.solve(J, F)
        Va[pvpq] += dx[: len(pvpq)]
        Vm[pq] += dx[len(pvpq):]
    else:
        it = max_iter
    V = Vm * np.exp(1j * Va)
    S = V * np.conj(Y @ V)
    S_gen = {}
    for bus in case.v_set:
        i = bus - 1
        S_gen[bus] = complex(S[i] + loads.get(bus, 0))
    return PFResult(V=V, S_gen=S_gen, iterations=it, mismatch=mis)
