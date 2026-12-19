"""S07: frequency-domain check of the STATCOM control loops.

1. Loop gains, crossover, phase/gain margins and closed-loop bandwidth (python-control).
2. Weak-grid sensitivity: AC-voltage loop crossover/phase margin vs grid Thevenin reactance.
3. Time-domain checks against the linear models:
   a. inner current loop step on a stiff grid vs the designed first-order response (tau_i),
   b. small-signal sinusoidal injection on the STATCOM voltage reference in the full nonlinear
      9-bus simulation; measured |Vm/Vref| and phase vs the linear closed loop (stiff-grid model).
"""

from __future__ import annotations

import control as ct
import matplotlib.pyplot as plt
import numpy as np
from common import C_ACC, C_BASE, C_MAIN, r, save_json, savefig

from gridprot.power import loops
from gridprot.power.simulator import Sim
from gridprot.power.statcom import StatcomParams, stiff_grid_step

FREQS = [2.0, 5.0, 10.0, 20.0, 40.0]
AMP = 0.005


def injection(f: float, p: StatcomParams):
    sim = Sim(statcom=p)
    v0 = sim.v_ref_sc
    t_settle = 0.2
    n_cyc = max(3, int(np.ceil(0.4 * f)))
    t_end = t_settle + n_cyc / f
    sim.step_hooks.append(lambda s: setattr(s, "v_ref_sc", v0 + AMP * np.sin(2 * np.pi * f * s.t)))
    sim.run(t_end)
    t = sim.trace.arrays()["t"]
    vm = sim.trace.arrays()["st_vm"]
    m = t >= t_end - n_cyc / f
    tt, yy = t[m], vm[m] - np.mean(vm[m])
    # single-bin DFT over an integer number of cycles; the input AMP*sin(wt) has phasor AMP*e^{-j pi/2}
    y = 2 * np.mean(yy * np.exp(-1j * 2 * np.pi * f * tt))
    u = AMP * np.exp(-1j * np.pi / 2)
    return y / u


def main():
    p = StatcomParams()
    out = {"gains": {"kp_i": r(p.kp_i, 5), "ki_i": r(p.ki_i, 4), "ki_v": r(p.ki_v, 2), "kp_dc": r(p.kp_dc, 4),
                     "ki_dc": r(p.ki_dc, 3), "kp_pll": r(p.kp_pll, 2), "ki_pll": r(p.ki_pll, 1)}}
    out["margins"] = [{"loop": m.name, "crossover_hz": r(m.fc_hz, 2), "phase_margin_deg": r(m.pm_deg, 1),
                       "gain_margin_db": (r(m.gm_db, 1) if np.isfinite(m.gm_db) else "inf"),
                       "closed_loop_bw_hz": r(m.bw_hz, 2)} for m in loops.all_margins(p)]
    sweep = []
    for xth in [0.05, 0.08, 0.107, 0.15, 0.2, 0.3]:
        m = loops.margins("v", loops.voltage_loop(p, x_th=xth))
        sweep.append({"x_th_pu": xth, "scr": r(1 / xth, 2), "crossover_hz": r(m.fc_hz, 2), "phase_margin_deg": r(m.pm_deg, 1)})
    out["voltage_loop_vs_grid_strength"] = sweep

    # 3a inner loop step
    t, iq = stiff_grid_step(p, 0.5)
    i63 = np.argmax(iq >= 0.5 * (1 - np.exp(-1)))
    i90 = np.argmax(iq >= 0.45)
    out["inner_step_stiff_grid"] = {"iq_step_pu": 0.5, "t63_ms": r(t[i63] * 1e3, 3), "t90_ms": r(t[i90] * 1e3, 3),
                                    "design_tau_i_ms": p.tau_i * 1e3,
                                    "linear_model_t63_ms": None}
    Ti = loops.inner_closed(p)
    tl = np.linspace(0, 0.05, 10001)
    _, yl = ct.step_response(Ti, tl)
    out["inner_step_stiff_grid"]["linear_model_t63_ms"] = r(tl[np.argmax(yl >= 1 - np.exp(-1))] * 1e3, 3)
    out["inner_step_stiff_grid"]["max_abs_diff_vs_linear_pu"] = r(np.max(np.abs(np.interp(tl, t, iq) / 0.5 - yl)), 4)

    # 3b injection in the full simulation
    Tv = loops.voltage_closed_vref(p, x_th=p.x_th)
    inj = []
    for f in FREQS:
        h = injection(f, p)
        hl = complex(Tv(1j * 2 * np.pi * f))
        inj.append({"f_hz": f, "sim_gain_db": r(20 * np.log10(abs(h)), 2), "sim_phase_deg": r(np.degrees(np.angle(h)), 1),
                    "linear_gain_db": r(20 * np.log10(abs(hl)), 2), "linear_phase_deg": r(np.degrees(np.angle(hl)), 1)})
        print(inj[-1])
    out["vref_injection_full_sim"] = inj
    save_json("control_loops.json", out)

    # plots: Bode of loop gains
    w = np.logspace(0, 4.5, 800)
    fig, ax = plt.subplots(2, 1, figsize=(7.5, 6), sharex=True)
    for name, L, c in (("inner current", loops.current_loop(p), C_MAIN), ("AC voltage", loops.voltage_loop(p), C_ACC),
                       ("DC voltage", loops.dc_loop(p), C_BASE), ("PLL", loops.pll_loop(p), "k")):
        h = L(1j * w)
        ax[0].semilogx(w / (2 * np.pi), 20 * np.log10(np.abs(h)), color=c, label=name)
        ax[1].semilogx(w / (2 * np.pi), np.degrees(np.unwrap(np.angle(h))), color=c)
    ax[0].axhline(0, color="k", lw=0.6)
    ax[1].axhline(-180, color="k", lw=0.6)
    ax[0].set_ylabel("|L(jw)| [dB]")
    ax[1].set_ylabel("phase [deg]")
    ax[1].set_xlabel("frequency [Hz]")
    ax[0].legend(fontsize=8)
    ax[0].set_title("STATCOM loop gains (linearised)")
    for a in ax:
        a.grid(alpha=0.3, which="both")
    savefig(fig, "control_loops_bode.png")

    fig, ax = plt.subplots(2, 1, figsize=(6.5, 5), sharex=True)
    ff = np.logspace(-0.3, 2, 300)
    hl = np.array([complex(Tv(1j * 2 * np.pi * f)) for f in ff])
    ax[0].semilogx(ff, 20 * np.log10(np.abs(hl)), color=C_MAIN, label="linear model (stiff grid)")
    ax[1].semilogx(ff, np.degrees(np.angle(hl)), color=C_MAIN)
    ax[0].semilogx([d["f_hz"] for d in inj], [d["sim_gain_db"] for d in inj], "o", color=C_ACC, label="full 9-bus simulation")
    ax[1].semilogx([d["f_hz"] for d in inj], [d["sim_phase_deg"] for d in inj], "o", color=C_ACC)
    ax[0].set_ylabel("|Vm/Vref| [dB]")
    ax[1].set_ylabel("phase [deg]")
    ax[1].set_xlabel("frequency [Hz]")
    ax[0].legend(fontsize=8)
    for a in ax:
        a.grid(alpha=0.3, which="both")
    savefig(fig, "control_loops_injection.png")
    print(out["margins"], out["inner_step_stiff_grid"], sweep)


if __name__ == "__main__":
    main()
