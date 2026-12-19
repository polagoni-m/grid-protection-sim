"""Linearised STATCOM control loops for frequency-domain checks (python-control).

Each loop is cut at the controller output. The converter delay is modelled as in the time-domain
model (first-order lag T_d), and a second variant uses a 2nd-order Pade approximation of a pure
delay 1.5 T_d, which is the more pessimistic textbook choice for a sampled PWM converter.
"""

from __future__ import annotations

from dataclasses import dataclass

import control as ct
import numpy as np

from .statcom import StatcomParams


@dataclass
class Margins:
    name: str
    wc: float  # gain crossover [rad/s]
    fc_hz: float
    pm_deg: float
    gm_db: float
    bw_hz: float  # closed-loop -3 dB bandwidth


def _delay(p: StatcomParams, pade: bool):
    if pade:
        num, den = ct.pade(1.5 * p.t_d, 2)
        return ct.tf(num, den)
    return ct.tf([1], [p.t_d, 1])


def current_loop(p: StatcomParams, pade: bool = False):
    s = ct.tf("s")
    pi = p.kp_i + p.ki_i / s
    plant = 1 / (p.L * s + p.r)
    return pi * _delay(p, pade) * plant


def inner_closed(p: StatcomParams, pade: bool = False):
    L = current_loop(p, pade)
    return ct.feedback(L, 1)


def voltage_loop(p: StatcomParams, x_th: float | None = None, pade: bool = False):
    """AC-voltage loop: integral controller, droop and grid reactance in the loop."""
    s = ct.tf("s")
    x_th = p.x_th if x_th is None else x_th
    meas = 1 / (p.t_meas * s + 1)
    gi = inner_closed(p, pade)
    # e = Vref - Vm - droop*iq ; iq_ref = ki/s * e ; V = Vgrid + x_th*iq ; Vm = meas(V)
    return p.ki_v / s * gi * (x_th * meas + p.droop)


def dc_loop(p: StatcomParams, pade: bool = False):
    s = ct.tf("s")
    pi = p.kp_dc + p.ki_dc / s
    gi = inner_closed(p, pade)
    return pi * gi / (2 * p.h_dc * s)


def pll_loop(p: StatcomParams, v: float = 1.0):
    s = ct.tf("s")
    return (p.kp_pll * s + p.ki_pll) * v / s**2


def margins(name: str, L) -> Margins:
    gm, pm, wpc, wgc = ct.margin(L)
    T = ct.feedback(L, 1)
    w = np.logspace(-1, 5, 4000)
    mag = np.abs(T(1j * w))
    dc = mag[0]
    idx = np.where(mag < dc / np.sqrt(2))[0]
    bw = w[idx[0]] / (2 * np.pi) if len(idx) else float("nan")
    gm_db = 20 * np.log10(gm) if np.isfinite(gm) and gm > 0 else float("inf")
    return Margins(name, float(wgc), float(wgc) / (2 * np.pi), float(pm), float(gm_db), float(bw))


def all_margins(p: StatcomParams) -> list[Margins]:
    return [
        margins("inner current (lag delay)", current_loop(p)),
        margins("inner current (Pade 1.5 Td)", current_loop(p, pade=True)),
        margins("AC voltage (design X_th)", voltage_loop(p)),
        margins("AC voltage (Pade 1.5 Td)", voltage_loop(p, pade=True)),
        margins("DC voltage", dc_loop(p)),
        margins("PLL", pll_loop(p)),
    ]


def voltage_closed_vref(p: StatcomParams, x_th: float | None = None):
    """Closed-loop transfer Vref -> Vm (small signal, stiff grid behind x_th)."""
    s = ct.tf("s")
    x_th = p.x_th if x_th is None else x_th
    meas = 1 / (p.t_meas * s + 1)
    gi = inner_closed(p)
    fwd = p.ki_v / s * gi
    # Vm = meas*x_th*iq ; iq = fwd*(Vref - Vm - droop*iq)
    # iq = fwd*Vref / (1 + fwd*(x_th*meas + droop))
    iq = fwd / (1 + fwd * (x_th * meas + p.droop))
    return ct.minreal(iq * x_th * meas, verbose=False)
