"""Scenario helpers shared by the scenario scripts and the regression tests."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .power.network import Fault
from .power.simulator import Sim
from .power.statcom import StatcomParams
from .protection.scheme import LineSettings, Scheme


@dataclass
class Run:
    sim: Sim
    scheme: Scheme | None
    tr: dict


def run_case(t_end: float, statcom: bool, fault: Fault | None = None, t_fault: float = 0.1,
             load_step: tuple[int, complex] | None = None, t_load: float = 0.1, protection: bool = True,
             settings: LineSettings | None = None, stuck: set | None = None, uv: dict | None = None,
             pcap: str | Path | None = None, fault_clear_fixed: float | None = None) -> Run:
    sim = Sim(statcom=StatcomParams() if statcom else None)
    sch = Scheme(sim, settings=settings, stuck=stuck, uv=uv, pcap_path=pcap) if protection else None
    if fault is not None:
        sim.schedule(t_fault, lambda: sim.apply_fault(fault))
        if fault_clear_fixed is not None:
            sim.schedule(t_fault + fault_clear_fixed, sim.clear_fault)
    if load_step is not None:
        bus, s = load_step
        sim.schedule(t_load, lambda: sim.add_load(bus, s))
    sim.run(t_end)
    if sch is not None and sch.goose is not None:
        sch.goose.close()
    return Run(sim, sch, sim.trace.arrays())


def response_times(t: np.ndarray, y: np.ndarray, t0: float, window: float = 0.5, band: float = 0.02):
    """Step-response metrics of y after a disturbance at t0, evaluated over [t0, t0 + window].

    Final value = mean over the last 10 % of the window. Returns 10 %/90 % times, 10-90 % rise time,
    settling time into +-band x |step| and overshoot.
    """
    m = (t >= t0) & (t <= t0 + window)
    tt, yy = t[m] - t0, y[m]
    y0 = y[np.searchsorted(t, t0) - 1]
    yf = float(np.mean(yy[int(0.9 * len(yy)):]))
    dy = yf - y0
    if abs(dy) < 1e-9:
        return None
    frac = (yy - y0) / dy
    i10 = np.argmax(frac >= 0.1)
    i90 = np.argmax(frac >= 0.9)
    return {
        "y0": float(y0), "yf": yf,
        "t10_ms": float(tt[i10] * 1e3), "t90_ms": float(tt[i90] * 1e3),
        "rise_10_90_ms": float((tt[i90] - tt[i10]) * 1e3),
        "settle_ms": settle_time(tt, yy, yf, band * abs(dy)) * 1e3,
        "overshoot_pct": float(max(0.0, (np.max(frac) - 1.0) * 100)),
    }


def settle_time(tt: np.ndarray, yy: np.ndarray, yf: float, band_abs: float) -> float:
    """Time after which |y - yf| stays within band_abs (tt relative to the disturbance)."""
    out = np.where(np.abs(yy - yf) > band_abs)[0]
    if len(out) == 0:
        return 0.0
    k = out[-1] + 1
    return float(tt[min(k, len(tt) - 1)])
