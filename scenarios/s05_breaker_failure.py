"""S05: breaker failure. SLG fault on L78 at 10 % from bus 8 with breaker 52_L78_B8 stuck.
The bus-8 relay's 50BF element operates and its GOOSE message trips the other breaker on bus 8
(52_L89_B8); the remote end (bus 7) is opened by its own zone-1/POTT trip."""

from __future__ import annotations

from common import RES, r, save_json

from gridprot.power.network import Fault
from gridprot.study import run_case

T_F = 0.1


def main():
    f = Fault("slg", branch="L78", m=0.9)  # L78 runs 7 -> 8, so m = 0.9 is 10 % from bus 8
    run = run_case(1.0, statcom=False, fault=f, t_fault=T_F, stuck={("L78", 8)}, pcap=RES / "s05_bf_goose.pcap")
    soe = run.scheme.soe
    soe.to_csv(RES / "s05_soe_breaker_failure.csv")
    ev = lambda src, e: soe.first(src, e)  # noqa: E731
    t_trip = ev("IED_L78_B8", "trip")
    t_bf = ev("IED_L78_B8", "50BF operate")
    t_rx = ev("IED_L89_B8", "GOOSE rx bus 50BF")
    t_open89 = ev("52_L89_B8", "open")
    t_open7 = ev("52_L78_B7", "open")
    out = {
        "fault": "SLG phase A, L78, 10 % from bus 8; 52_L78_B8 stuck",
        "trip_B8_ms": r((t_trip - T_F) * 1e3, 2),
        "bf_operate_ms": r((t_bf - T_F) * 1e3, 2),
        "bf_goose_rx_at_L89_B8_ms": r((t_rx - T_F) * 1e3, 2),
        "open_52_L89_B8_ms": r((t_open89 - T_F) * 1e3, 2),
        "open_52_L78_B7_ms": r((t_open7 - T_F) * 1e3, 2),
        "fault_isolated_ms": r((max(t_open89, t_open7) - T_F) * 1e3, 2),
        "stuck_breaker_opened": soe.first("52_L78_B8", "open") is not None,
        "goose_frames": run.scheme.goose.n_frames,
    }
    out["v8_final_pu"] = r(run.tr["v"][-1, 7])
    save_json("breaker_failure.json", out)
    print(out)


if __name__ == "__main__":
    main()
