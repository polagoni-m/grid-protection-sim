"""S03: three-phase fault on line 5-7 at 30 % from bus 5, cleared by the line relays (zone 1 + POTT),
with and without the STATCOM. Shows the voltage sag, the post-clearing voltage at the weak bus
(now fed radially from bus 4) and the STATCOM's reactive current and DC-link response."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
from common import C_BASE, C_MAIN, RES, r, save_json, savefig

from gridprot.comms.feed import build_feed, save_feed
from gridprot.power.network import Fault
from gridprot.study import run_case

T_F = 0.1
FAULT = Fault("3ph", branch="L57", m=0.3)


def time_below(t, v, thr, t_from):
    m = t >= t_from
    dt = np.diff(t[m], append=t[m][-1])
    return float(np.sum(dt[v[m] < thr]))


def main():
    out = {"fault": "3ph, L57, 30 % from bus 5, Rf = 0.001 pu", "t_fault_s": T_F}
    runs = {}
    for k in (False, True):
        run = run_case(3.0, statcom=k, fault=FAULT, t_fault=T_F,
                       pcap=RES / ("s03_goose.pcap" if k else "s03_goose_nostatcom.pcap"))
        runs[k] = run
        t, v = run.tr["t"], run.tr["v"]
        soe = run.scheme.soe
        t_open = max(soe.first("52_L57_B5", "open"), soe.first("52_L57_B7", "open"))
        post = t >= t_open
        d = {
            "trip_B5_ms": r((soe.first("IED_L57_B5", "trip") - T_F) * 1e3, 2),
            "trip_B7_ms": r((soe.first("IED_L57_B7", "trip") - T_F) * 1e3, 2),
            "cleared_ms": r((t_open - T_F) * 1e3, 2),
            "v5_during_fault_min": r(v[(t > T_F) & (t < t_open), 4].min()),
            "v5_post_clear_min": r(v[post, 4].min()),
            "v5_post_clear_max": r(v[post, 4].max()),
            "v5_post_clear_at_0p5s": r(v[np.searchsorted(t, t_open + 0.5), 4]),
            "v5_final_3s": r(v[-1, 4]),
            "v5_time_below_0p9_after_clear_ms": r(time_below(t, v[:, 4], 0.9, t_open) * 1e3, 1),
            "max_rotor_angle_spread_deg": r(np.degrees(np.max(np.abs(run.tr["delta"] - run.tr["delta"][:, :1]))), 2),
            "other_ieds_tripped": sorted({row[1] for row in soe.rows if row[2] == "trip"} - {"IED_L57_B5", "IED_L57_B7"}),
            "goose_frames": run.scheme.goose.n_frames,
        }
        if k:
            iq = run.tr["st_iq"]
            d["iq_max_pu"] = r(iq.max(), 3)
            d["statcom_q_max_pu"] = r(run.tr["st_q"].max(), 3)
            i_f = np.argmax(t >= T_F)
            d["iq_time_to_0p9pu_after_fault_ms"] = r((t[i_f + np.argmax(iq[i_f:] >= 0.9)] - T_F) * 1e3, 2)
            d["vdc_min"] = r(run.tr["st_vdc"].min())
            d["vdc_max"] = r(run.tr["st_vdc"].max())
        soe.to_csv(RES / ("s03_soe_statcom.csv" if k else "s03_soe_nostatcom.csv"))
        if k:  # data feed for the DNP3 / MMS demos
            save_feed(build_feed(run), RES / "s03_scada_feed.csv")
        out["with_statcom" if k else "without_statcom"] = d
    save_json("fault_voltage_support.json", out)

    fig, ax = plt.subplots(3, 1, figsize=(7.5, 8), sharex=True)
    for k, run in runs.items():
        t = run.tr["t"]
        ax[0].plot(t, run.tr["v"][:, 4], color=C_MAIN if k else C_BASE, label="with STATCOM" if k else "without")
        ax[1].plot(t, np.degrees(run.tr["delta"][:, 1] - run.tr["delta"][:, 0]), color=C_MAIN if k else C_BASE)
    ax[0].axhline(0.9, color="k", lw=0.6, ls=":")
    ax[0].set_ylabel("|V| bus 5 [pu]")
    ax[0].legend()
    ax[0].set_title("3-phase fault L5-7 (30 %), relay-cleared (simulation)")
    ax[1].set_ylabel("rotor angle G2-G1 [deg]")
    run = runs[True]
    t = run.tr["t"]
    ax[2].plot(t, run.tr["st_iq"], color=C_MAIN, label="iq")
    ax[2].plot(t, run.tr["st_vdc"], color="k", lw=0.8, label="Vdc")
    ax[2].set_ylabel("STATCOM [pu]")
    ax[2].set_xlabel("time [s]")
    ax[2].legend()
    for a in ax:
        a.grid(alpha=0.3)
    savefig(fig, "fault_voltage_support.png")
    print(out)


if __name__ == "__main__":
    main()
