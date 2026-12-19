"""Protection elements: phasor estimation, mho distance (21), IEC inverse-time overcurrent (51/51N),
instantaneous overcurrent (50), undervoltage (27) and breaker failure (50BF).

References
* IEC 60255-151:2009, inverse-time characteristics t = TMS * k / ((I/Is)^alpha - 1).
* G. Ziegler, "Numerical Distance Protection", 4th ed., Publicis, 2011 (mho comparators,
  zero-sequence compensation k0 = (Z0 - Z1) / (3 Z1), memory polarisation).
* IEEE C37.113-2015, Guide for protective relay applications to transmission lines (zone settings).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

A = np.exp(2j * np.pi / 3)

# IEC 60255-151 curve constants (k, alpha)
IEC_CURVES = {
    "SI": (0.14, 0.02),  # standard inverse
    "VI": (13.5, 1.0),  # very inverse
    "EI": (80.0, 2.0),  # extremely inverse
    "LTI": (120.0, 1.0),  # long-time inverse
}


def iec_trip_time(curve: str, multiple: float | np.ndarray, tms: float) -> float | np.ndarray:
    """Operate time [s] for a constant current at ``multiple`` x pickup; inf at or below pickup."""
    k, alpha = IEC_CURVES[curve]
    m = np.asarray(multiple, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(m > 1.0, tms * k / (m**alpha - 1.0), np.inf)
    return t if t.ndim else float(t)


class DftEstimator:
    """Full-cycle DFT phasor estimator on N samples/cycle for many channels at once.

    Waveform samples are synthesised from the simulator's phasors, x(t) = sqrt(2) Re(X e^{j w t}), so
    the estimator reproduces the one-cycle transient response of a real numerical relay's filter.
    """

    def __init__(self, n_channels: int, n: int = 16):
        self.n = n
        self.buf = np.zeros((n_channels, n))
        self.coef = np.sqrt(2) / n * np.exp(-2j * np.pi * np.arange(n) / n)
        self.k = 0

    def push(self, samples: np.ndarray) -> np.ndarray:
        self.buf[:, self.k % self.n] = samples
        self.k += 1
        return self.buf @ self.coef

    def prefill(self, phasors: np.ndarray):
        for _ in range(self.n):
            self.push(synth(phasors, self.k, self.n))


def synth(phasors: np.ndarray, k: int, n: int = 16) -> np.ndarray:
    """Instantaneous samples at sample index k (16/cycle) for RMS phasors."""
    return np.sqrt(2) * (phasors * np.exp(2j * np.pi * k / n)).real


@dataclass
class MhoZone:
    reach: complex  # Zr (secondary-free, pu on system base)


def mho_operates(z_reach: complex, v: complex, i: complex, v_pol: complex) -> bool:
    """Phase comparator: operate when angle(Zr I - V, V_pol) is within +-90 degrees."""
    s_op = z_reach * i - v
    return (s_op * np.conj(v_pol)).real > 0.0


def loop_quantities(va, vb, vc, ia, ib, ic, k0):
    """Six measuring loops: AG, BG, CG (with residual compensation), AB, BC, CA."""
    i_res = ia + ib + ic
    return (
        (va, ia + k0 * i_res),
        (vb, ib + k0 * i_res),
        (vc, ic + k0 * i_res),
        (va - vb, ia - ib),
        (vb - vc, ib - ic),
        (vc - va, ic - ia),
    )


POL_ROT = np.array([1.0, A * A, A, 1 - A * A, A * A - A, A - 1])  # rotate V1 memory to each loop


class InverseTimeOC:
    """IEC inverse-time element integrated sample by sample (instantaneous reset)."""

    def __init__(self, pickup: float, curve: str = "SI", tms: float = 0.1):
        self.pickup = pickup
        self.curve = curve
        self.tms = tms
        self.acc = 0.0

    def update(self, i_mag: float, dt: float) -> bool:
        m = i_mag / self.pickup
        if m <= 1.0:
            self.acc = 0.0
            return False
        self.acc += dt / iec_trip_time(self.curve, m, self.tms)
        return self.acc >= 1.0


class DefiniteTimer:
    """Pickup timer: output after the input has been continuously true for ``delay`` seconds."""

    def __init__(self, delay: float):
        self.delay = delay
        self.t_start: float | None = None

    def update(self, inp: bool, t: float) -> bool:
        if not inp:
            self.t_start = None
            return False
        if self.t_start is None:
            self.t_start = t
        return t - self.t_start >= self.delay - 1e-9


class Undervoltage27:
    def __init__(self, pickup: float, delay: float):
        self.pickup = pickup
        self.timer = DefiniteTimer(delay)

    def update(self, v_min: float, t: float) -> tuple[bool, bool]:
        pick = v_min < self.pickup
        return pick, self.timer.update(pick, t)


class BreakerFailure50BF:
    """Started by a trip; operates if current is still above the detector level after ``delay``."""

    def __init__(self, i_det: float = 0.1, delay: float = 0.15):
        self.i_det = i_det
        self.delay = delay
        self.t_start: float | None = None

    def start(self, t: float):
        if self.t_start is None:
            self.t_start = t

    def update(self, i_max: float, t: float) -> bool:
        if self.t_start is None:
            return False
        if i_max < self.i_det:
            self.t_start = None  # breaker opened: reset
            return False
        return t - self.t_start >= self.delay - 1e-9
