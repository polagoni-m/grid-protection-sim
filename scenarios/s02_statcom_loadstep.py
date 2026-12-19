"""S02: load step at the weak bus 5 (+60 MW, +40 Mvar at t = 0.1 s), with and without the STATCOM."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
from common import C_BASE, C_MAIN, r, save_json, savefig

from gridprot.study import response_times, run_case, settle_time

T_STEP = 0.1
STEP = (5, 0.6 + 0.4j)


def main():
    runs = {k: run_case(2.0, statcom=k, load_step=STEP, t_load=T_STEP, protection=False) for k in (False, True)}
    out = {"load_step_pu": [STEP[1].real, STEP[1].imag], "t_step_s": T_STEP}
    for k, run in runs.items():
        t, v5 = run.tr["t"], run.tr["v"][:, 4]
        post = t >= T_STEP
        d = {
            "v5_pre": r(v5[0]), "v5_min": r(v5[post].min()),
            "v5_at_0p5s_after": r(v5[np.searchsorted(t, T_STEP + 0.5)]),
            "v5_final_2s": r(v5[-1]),
        }
            # voltage recovery: time until |V5| stays within 0.5 % (0.005 pu) of its value 0.5 s after the step
        if k:
            m = (t >= T_STEP) & (t <= T_STEP + 0.5)
            d["v5_recovery_0p5pct_ms"] = r(settle_time(t[m] - T_STEP, v5[m], v5[m][-1], 0.005) * 1e3, 1)
            iq = run.tr["st_iq"]
            d["iq_response"] = {kk: r(vv, 3) for kk, vv in response_times(t, iq, T_STEP).items()}
            d["iq_final_pu"] = r(iq[-1], 3)
            d["vdc_min"] = r(run.tr["st_vdc"].min())
            d["vdc_max"] = r(run.tr["st_vdc"].max())
        out["with_statcom" if k else "without_statcom"] = d
    save_json("statcom_loadstep.json", out)

    fig, ax = plt.subplots(3, 1, figsize=(7.5, 7.5), sharex=True)
    for k, run in runs.items():
        t = run.tr["t"]
        ax[0].plot(t, run.tr["v"][:, 4], color=C_MAIN if k else C_BASE, label="with STATCOM" if k else "without")
    ax[0].set_ylabel("|V| bus 5 [pu]")
    ax[0].legend()
    ax[0].set_title("Load step +60 MW / +40 Mvar at bus 5 (simulation)")
    run = runs[True]
    t = run.tr["t"]
    ax[1].plot(t, run.tr["st_iqref"], color="k", lw=0.8, ls="--", label="iq ref")
    ax[1].plot(t, run.tr["st_iq"], color=C_MAIN, label="iq (capacitive +)")
    ax[1].plot(t, run.tr["st_id"], color=C_BASE, label="id")
    ax[1].set_ylabel("STATCOM current [pu]")
    ax[1].legend()
    ax[2].plot(t, run.tr["st_vdc"], color=C_MAIN)
    ax[2].set_ylabel("Vdc [pu]")
    ax[2].set_xlabel("time [s]")
    for a in ax:
        a.grid(alpha=0.3)
    savefig(fig, "statcom_loadstep.png")

    fig, ax = plt.subplots(figsize=(6.5, 3.2))
    m = (t > 0.09) & (t < 0.25)
    ax.plot((t[m] - T_STEP) * 1e3, run.tr["st_iqref"][m], "k--", lw=0.8, label="iq ref")
    ax.plot((t[m] - T_STEP) * 1e3, run.tr["st_iq"][m], color=C_MAIN, label="iq")
    ax.set_xlabel("time after load step [ms]")
    ax.set_ylabel("iq [pu]")
    ax.grid(alpha=0.3)
    ax.legend()
    savefig(fig, "statcom_iq_zoom.png")
    print(out)


if __name__ == "__main__":
    main()
