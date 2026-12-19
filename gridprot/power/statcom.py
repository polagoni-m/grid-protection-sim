"""Averaged (phasor-domain) model of a VSC-based STATCOM with dq control.

Structure follows A. Yazdani and R. Iravani, "Voltage-Sourced Converters in Power Systems",
Wiley/IEEE, 2010, Ch. 8 (current-controlled VSC) and Ch. 12 (STATCOM):

* SRF-PLL aligns the d axis with the PCC voltage phasor,
* inner dq current loops: PI with dq decoupling and PCC-voltage feed-forward, tuned by pole-zero
  cancellation of the coupling-reactor pole (kp = L/tau_i, ki = R/tau_i, closed loop ~ 1/(tau_i s + 1)),
* outer AC-voltage loop: integral control with a 3 % droop (slope) on the reactive current,
* outer DC-voltage loop: PI on the DC-link voltage that sets the active current,
* converter: average model with a first-order delay T_d standing in for sampling + PWM.

Per unit on the system base (100 MVA); the STATCOM is rated 100 MVA, so 1 pu current = rated current.
Sign convention: iq > 0 is capacitive (injects reactive power into the grid).

The coupling reactance, losses, DC-link energy and control time constants are ASSUMPTIONS (typical
values from the reference above), listed in the README.
"""

from __future__ import annotations

from dataclasses import dataclass

import cmath
import math

import numpy as np

W0 = 2 * np.pi * 60.0


@dataclass
class StatcomParams:
    bus: int = 5
    x: float = 0.15  # coupling transformer + reactor reactance [pu]
    r: float = 0.005  # [pu]
    i_max: float = 1.0  # current limit [pu] (= 100 MVA rating)
    h_dc: float = 0.010  # DC-link stored energy / rating [s]
    p_loss_dc: float = 0.005  # converter losses at nominal Vdc [pu]
    vac_per_vdc: float = 1.2  # max AC voltage per pu DC voltage (modulation headroom)
    t_d: float = 200e-6  # sampling + PWM delay [s]
    tau_i: float = 4e-3  # inner current loop closed-loop time constant [s]
    t_meas: float = 4e-3  # voltage-magnitude measurement filter [s]
    droop: float = 0.03  # slope [pu V / pu I]
    wc_v: float = 60.0  # AC-voltage loop crossover target [rad/s]
    wc_dc: float = 60.0  # DC-voltage loop crossover target [rad/s]
    pll_wn: float = 2 * np.pi * 20.0  # PLL natural frequency [rad/s]
    pll_zeta: float = 0.707
    x_th: float = 0.107  # Thevenin reactance at bus 5 behind X'd (computed, see results/system.json) [pu]
    enabled: bool = True
    iq_ref_fixed: float | None = None  # open the voltage loop and command iq directly (tests)

    # derived gains -------------------------------------------------------
    @property
    def L(self) -> float:
        return self.x / W0

    @property
    def kp_i(self) -> float:
        return self.L / self.tau_i

    @property
    def ki_i(self) -> float:
        return self.r / self.tau_i

    @property
    def ki_v(self) -> float:
        return self.wc_v / (self.x_th + self.droop)

    @property
    def kp_dc(self) -> float:
        return self.wc_dc * 2 * self.h_dc

    @property
    def ki_dc(self) -> float:
        return self.kp_dc * self.wc_dc / 5.0

    @property
    def kp_pll(self) -> float:
        return 2 * self.pll_zeta * self.pll_wn

    @property
    def ki_pll(self) -> float:
        return self.pll_wn**2


# state indices
I_R, I_I, XI_R, XI_I, VC_R, VC_I, TH, XPLL, VM, XVAC, VDC, XDC = range(12)
N_STATES = 12


def init_states(p: StatcomParams, v_pcc: complex) -> tuple[np.ndarray, float]:
    """Steady state with zero reactive current; returns (states, v_ref)."""
    x = np.zeros(N_STATES)
    th = np.angle(v_pcc)
    # small active current to cover losses at Vdc = 1 (absorbed from the grid)
    vdc = 1.0
    p_loss = p.p_loss_dc * vdc**2
    # P absorbed = p_loss + R*i^2 ; i is (almost) in phase with V and negative
    id_ = -p_loss / abs(v_pcc)
    i_pll = complex(id_, 0.0)
    i = i_pll * np.exp(1j * th)
    vc = v_pcc + complex(p.r, p.x) * i
    vc_pll = vc * np.exp(-1j * th)
    # PI integrator holds the part of vc not covered by the feed-forward + decoupling
    xi = vc_pll - abs(v_pcc) - 1j * p.x * i_pll  # v_pll = |v_pcc| at alignment
    x[[I_R, I_I]] = i.real, i.imag
    x[[XI_R, XI_I]] = xi.real, xi.imag
    x[[VC_R, VC_I]] = vc.real, vc.imag
    x[TH] = th
    x[VM] = abs(v_pcc)
    x[VDC] = vdc
    x[XDC] = -id_  # id_ref = -(kp e + x_dc) with e = 0
    x[XVAC] = 0.0
    return x, abs(v_pcc)


@dataclass
class StatcomOut:
    i: complex
    iq_ref: float
    id_ref: float
    iq: float
    id: float
    q: float
    p: float
    vm: float
    vdc: float
    limited: bool


def deriv(p: StatcomParams, x: np.ndarray, v_pcc: complex, v_ref: float, dx: np.ndarray) -> StatcomOut:
    """Write the STATCOM state derivatives into dx and return its outputs."""
    i = complex(x[I_R], x[I_I])
    th = x[TH]
    rot = cmath.exp(-1j * th)
    v_pll = v_pcc * rot
    i_pll = i * rot
    vm = x[VM]
    vdc = x[VDC]
    # PLL (SRF): drive v_q to zero
    vq = v_pll.imag
    dw = p.kp_pll * vq + x[XPLL]
    dx[TH] = dw
    dx[XPLL] = p.ki_pll * vq
    # measurement filter
    dx[VM] = (abs(v_pcc) - vm) / p.t_meas
    iq = -i_pll.imag
    id_ = i_pll.real
    # AC voltage loop (integral + droop) with anti-windup clamp
    if p.enabled:
        e_v = v_ref - vm - p.droop * iq
        iq_ref = x[XVAC]
        dvac = p.ki_v * e_v
        if (iq_ref >= p.i_max and dvac > 0) or (iq_ref <= -p.i_max and dvac < 0):
            dvac = 0.0
        dx[XVAC] = dvac
    else:
        iq_ref = 0.0
        dx[XVAC] = 0.0
    if p.iq_ref_fixed is not None:
        iq_ref = p.iq_ref_fixed
        dx[XVAC] = 0.0
    iq_ref = min(max(iq_ref, -p.i_max), p.i_max)
    # DC voltage loop
    e_dc = 1.0 - vdc
    id_ref = -(p.kp_dc * e_dc + x[XDC])
    d_lim = math.sqrt(max(p.i_max**2 - iq_ref**2, 0.0))
    limited = abs(id_ref) > d_lim or abs(x[XVAC]) >= p.i_max
    ddc = p.ki_dc * e_dc
    if abs(id_ref) > d_lim and (-ddc > 0) == (id_ref > 0):
        ddc = 0.0
    dx[XDC] = ddc
    id_ref = min(max(id_ref, -d_lim), d_lim)
    # inner current loop (PLL frame)
    i_ref = complex(id_ref, -iq_ref)
    e_i = i_ref - i_pll
    # feed-forward of the full measured PCC voltage vector (d and q) makes phase jumps transparent
    v_cmd = v_pll + 1j * p.x * i_pll + p.kp_i * e_i + complex(x[XI_R], x[XI_I])
    v_lim = p.vac_per_vdc * max(vdc, 0.0)
    xi_dot = p.ki_i * e_i
    if abs(v_cmd) > v_lim:
        v_cmd = v_cmd / abs(v_cmd) * v_lim
        xi_dot = 0.0
        limited = True
    dx[XI_R], dx[XI_I] = xi_dot.real, xi_dot.imag
    v_cmd_net = v_cmd * cmath.exp(1j * th)
    vc = complex(x[VC_R], x[VC_I])
    dvc = (v_cmd_net - vc) / p.t_d
    dx[VC_R], dx[VC_I] = dvc.real, dvc.imag
    # coupling reactor (quasi-static phasor of the filter current)
    di = (vc - v_pcc - complex(p.r, p.x) * i) / p.L
    dx[I_R], dx[I_I] = di.real, di.imag
    # DC link: 2 H vdc dvdc/dt = -P_conv - P_loss
    p_conv = (vc * i.conjugate()).real
    p_loss = p.p_loss_dc * vdc**2
    dx[VDC] = (-p_conv - p_loss) / (2 * p.h_dc * max(vdc, 0.05))
    s = v_pcc * i.conjugate()
    return StatcomOut(i=i, iq_ref=iq_ref, id_ref=id_ref, iq=iq, id=id_, q=s.imag, p=s.real, vm=vm, vdc=vdc,
                      limited=bool(limited))


def stiff_grid_step(p: StatcomParams, iq_step: float, t_end: float = 0.05, dt: float = 5e-6,
                    v_grid: complex = 1.0 + 0j) -> tuple[np.ndarray, np.ndarray]:
    """Inner current loop alone on an ideal (stiff) grid: iq_ref steps from 0 to iq_step at t = 0."""
    x, _ = init_states(p, v_grid)
    q = StatcomParams(**{**p.__dict__, "iq_ref_fixed": iq_step})
    n = int(round(t_end / dt))
    t = np.arange(n) * dt
    iq = np.zeros(n)
    k1 = np.zeros_like(x)
    k2 = np.zeros_like(x)
    for k in range(n):
        out = deriv(q, x, v_grid, abs(v_grid), k1)
        iq[k] = out.iq
        deriv(q, x + dt * k1, v_grid, abs(v_grid), k2)
        x = x + 0.5 * dt * (k1 + k2)
    return t, iq
