"""S06: 27 undervoltage load shedding at bus 5 after the S03 fault (L57 3-phase, relay-cleared).

Setting used in this study: 27 pickup 0.90 pu (minimum phase voltage), definite time 0.40 s (a setting
chosen for the study, within the range used for undervoltage load shedding). Without the STATCOM the
post-clearing voltage at bus 5 stays below 0.90 pu long enough to shed the 125 MW load; with the
STATCOM the element does not pick up after clearing."""

from __future__ import annotations

import matplotlib.pyplot as plt
from common import C_BASE, C_MAIN, RES, r, save_json, savefig

from gridprot.power.network import Fault
from gridprot.study import run_case

T_F = 0.1
UV = {5: (0.90, 0.40)}


def main():
    out = {"uv_setting": {"bus": 5, "pickup_pu": 0.90, "delay_s": 0.40}}
    fig, ax = plt.subplots(figsize=(7.5, 3.4))
    for k in (False, True):
        run = run_case(2.0, statcom=k, fault=Fault("3ph", branch="L57", m=0.3), t_fault=T_F, uv=UV)
        soe = run.scheme.soe
        soe.to_csv(RES / ("s06_soe_statcom.csv" if k else "s06_soe_nostatcom.csv"))
        picks = [row for row in soe.rows if row[1] == "IED_UV_B5"]
        t_trip = soe.first("IED_UV_B5", "27 trip")
        # last pickup -> dropout interval that starts after the line has been cleared
        t_clear = soe.first("52_L57_B5", "open")
        post = [row for row in picks if row[0] > t_clear]
        out["with_statcom" if k else "without_statcom"] = {
            "uv_events": [(r(row[0] * 1e3, 2), row[2], row[3]) for row in picks],
            "uv_trip": t_trip is not None,
            "uv_trip_ms_after_fault": r((t_trip - T_F) * 1e3, 2) if t_trip else None,
            "uv_pickups_after_clearing": sum(1 for row in post if row[2] == "27 pickup"),
            "load_shed_mw": 125.0 if t_trip else 0.0,
        }
        ax.plot(run.tr["t"], run.tr["v"][:, 4], color=C_MAIN if k else C_BASE,
                label=("with STATCOM" if k else "without STATCOM") + (" (27 trips, load shed)" if t_trip else ""))
    ax.axhline(0.9, color="k", lw=0.6, ls=":", label="27 pickup 0.90 pu")
    ax.set_xlabel("time [s]")
    ax.set_ylabel("|V| bus 5 [pu]")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    ax.set_title("27 undervoltage load shedding after a relay-cleared fault (simulation)")
    savefig(fig, "undervoltage_27.png")
    save_json("undervoltage_27.json", out)
    print(out)


if __name__ == "__main__":
    main()
