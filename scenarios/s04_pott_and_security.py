"""S04: teleprotection and security.

* SLG fault on L57 at 90 % from bus 5 (zone 2 for the bus-5 relay): clearing with POTT over GOOSE vs
  step-distance only (zone-2 timer).
* Phase-to-phase fault on L57 at 50 %.
* Out-of-zone checks: SLG faults at 50 % of L78 and L46 must be cleared by their own relays only.
"""

from __future__ import annotations

import numpy as np
from common import RES, r, save_json

from gridprot.power.network import Fault
from gridprot.protection.scheme import LineSettings
from gridprot.study import run_case

T_F = 0.1


def clearing(run, branch, b1, b2):
    soe = run.scheme.soe
    o1, o2 = soe.first(f"52_{branch}_B{b1}", "open"), soe.first(f"52_{branch}_B{b2}", "open")
    trips = {row[1]: (r((row[0] - T_F) * 1e3, 2), row[3]) for row in soe.rows if row[2] == "trip"}
    return {
        "trips": trips,
        "open_ms": {f"B{b1}": r((o1 - T_F) * 1e3, 2) if o1 else None, f"B{b2}": r((o2 - T_F) * 1e3, 2) if o2 else None},
        "cleared_ms": r((max(o1, o2) - T_F) * 1e3, 2) if (o1 and o2) else None,
    }


def gaps_after_event(pub_log, st):
    ts = [t for (t, s, q, tal) in pub_log if s == st]
    tals = [tal for (t, s, q, tal) in pub_log if s == st]
    return [r((b - a) * 1e3, 3) for a, b in zip(ts, ts[1:])], tals


def main():
    out = {}
    f90 = Fault("slg", branch="L57", m=0.9)
    pott = run_case(0.8, statcom=False, fault=f90, t_fault=T_F, pcap=RES / "s04_pott_goose.pcap")
    step = run_case(0.8, statcom=False, fault=f90, t_fault=T_F, settings=LineSettings(pott=False))
    out["slg_L57_90pct_pott"] = clearing(pott, "L57", 5, 7)
    out["slg_L57_90pct_step_distance"] = clearing(step, "L57", 5, 7)
    out["pott_speedup_ms"] = r(out["slg_L57_90pct_step_distance"]["cleared_ms"] - out["slg_L57_90pct_pott"]["cleared_ms"], 2)
    pott.scheme.soe.to_csv(RES / "s04_soe_pott.csv")
    # GOOSE retransmission schedule (simulation time)
    # use the last state change of the bus-7 relay, which is followed by an undisturbed retransmission run
    ied7 = pott.scheme.ied("L57", 7)
    last_st = ied7.pub.st_num
    gaps, tals = gaps_after_event(ied7.pub.log, last_st)
    out["goose_retx_stnum"] = last_st
    out["goose_retx_gaps_ms_after_event"] = gaps
    out["goose_tal_ms_after_event"] = tals[: len(gaps) + 1]
    ll = run_case(0.6, statcom=False, fault=Fault("ll", branch="L57", m=0.5), t_fault=T_F)
    out["ll_L57_50pct"] = clearing(ll, "L57", 5, 7)
    for name, br, b1, b2 in (("slg_L78_50pct", "L78", 7, 8), ("slg_L46_50pct", "L46", 4, 6)):
        run = run_case(0.6, statcom=False, fault=Fault("slg", branch=br, m=0.5), t_fault=T_F)
        c = clearing(run, br, b1, b2)
        c["unwanted_trips"] = sorted(k for k in c["trips"] if not k.startswith(f"IED_{br}_"))
        c["z2_pickups_other_lines"] = sorted({row[1] for row in run.scheme.soe.rows
                                              if row[2] == "Z2 pickup" and not row[1].startswith(f"IED_{br}_")})
        out[name] = c
    save_json("pott_and_security.json", out)
    print(out)


if __name__ == "__main__":
    main()
