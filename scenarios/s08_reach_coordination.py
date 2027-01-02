"""S08: static relay studies with the short-circuit model.

1. Zone-1 reach sweep for every line terminal, fault type and two fault resistances.
2. Security: zone 1 must not operate for faults on other lines (nominal load, 1 pu STATCOM infeed, 150 %
   load, 10 ohm fault resistance); zone 2 must see bolted faults at 99 % of the line.
3. Load encroachment margin at 100 % and 150 % load.
4. STATCOM infeed: how far the bus-4 relay of line 4-5 sees into line 5-7 (zone 2) with and without
   1 pu capacitive STATCOM current at bus 5.
5. 51N inverse-time coordination of the L46 (bus 6) primary and L69 (bus 9) backup relays, with a
   0.3 s coordination time interval (CTI), plus a step-distance diagram.
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
from common import C_ACC, C_BASE, C_MAIN, r, save_json, savefig

from gridprot.power.case9 import V_BASE_KV, wscc9
from gridprot.power.network import Fault
from gridprot.protection.elements import iec_trip_time
from gridprot.protection.scheme import LineIED, LineSettings
from gridprot.protection.shortcircuit import ShortCircuit, terminal

Z_BASE = V_BASE_KV**2 / 100.0  # ohm
I_BASE_A = 100e6 / (np.sqrt(3) * V_BASE_KV * 1e3)
RF_OHM = 10.0
KINDS = ("3ph", "slg", "ll")


def make_ieds(settings: LineSettings):
    case = wscc9()
    ieds = []
    for br in case.branches:
        if br.kind != "line":
            continue
        z = complex(br.r, br.x)
        for bus, rem in ((br.f, br.t), (br.t, br.f)):
            ieds.append((br, LineIED(None, br.name, bus, rem, z, settings)))
    return ieds


def line_m(br, bus, x):
    """Fraction along the branch (from its f end) for a fault at distance x from ``bus``."""
    return x if bus == br.f else 1.0 - x


def main():
    sc = ShortCircuit()
    settings = LineSettings()
    ieds = make_ieds(settings)
    out = {"z_base_ohm": r(Z_BASE, 2), "i_base_a": r(I_BASE_A, 1), "rf_ohm_high": RF_OHM}
    xs = np.round(np.arange(0.01, 1.0, 0.01), 2)

    # 1. zone-1 reach sweep ------------------------------------------------------
    reach = {}
    for br, ied in ieds:
        v1mem = sc.pf.V[ied.bus - 1]
        for kind in KINDS:
            for rf_name, rf in (("0", 0.001), ("10ohm", RF_OHM / Z_BASE)):
                if kind == "3ph" and rf_name != "0":
                    continue
                last = 0.0
                for x in xs:
                    fs = sc.solve(Fault(kind, branch=br.name, m=line_m(br, ied.bus, x), rf=rf))
                    v, i = terminal(fs, br.name, ied.bus)
                    z1, _, _ = ied.zones(v, i, v1mem)
                    if not z1:
                        break
                    last = x
                reach[f"{ied.name}|{kind}|{rf_name}"] = r(last * 100, 0)
    out["zone1_reach_pct"] = reach
    vals0 = [v for k, v in reach.items() if k.endswith("|0")]
    vals10 = [v for k, v in reach.items() if k.endswith("|10ohm")]
    out["zone1_reach_bolted_min_max_pct"] = [min(vals0), max(vals0)]
    out["zone1_reach_10ohm_min_max_pct"] = [min(vals10), max(vals10)]

    # 2. security: zone 1 for faults on other lines, zone 2 coverage of own line -------------
    # Only terminals of the other 5 lines are counted. Conditions: nominal load, 1 pu capacitive
    # STATCOM infeed at bus 5, 150 % load, and 10 ohm fault resistance.
    conditions = {
        "nominal": ({}, None),
        "statcom_1pu_infeed": ({"statcom_iq": 1.0}, None),
        "load_x1.5": ({"load_factor": 1.5}, None),
        "rf_10ohm": ({}, RF_OHM / Z_BASE),
    }
    z1_bad, z2_miss = [], []
    n_cases = 0
    n_by_cond = {}
    for cname, (kw, rf) in conditions.items():
        n_c = 0
        for brf, _ in ieds[::2]:
            for kind in KINDS:
                if kind == "3ph" and rf:
                    continue
                for m in (0.05, 0.25, 0.5, 0.75, 0.95):
                    fs = sc.solve(Fault(kind, branch=brf.name, m=m, **({"rf": rf} if rf else {})), **kw)
                    for br, ied in ieds:
                        if br.name == brf.name:
                            continue
                        v, i = terminal(fs, br.name, ied.bus)
                        z1, z2, _ = ied.zones(v, i, sc.pf.V[ied.bus - 1])
                        n_c += 1
                        if z1:
                            z1_bad.append(f"{ied.name} on {kind} {brf.name}@{m} ({cname})")
        n_by_cond[cname] = n_c
        n_cases += n_c
    for br, ied in ieds:
        for kind in KINDS:
            fs = sc.solve(Fault(kind, branch=br.name, m=line_m(br, ied.bus, 0.99)))
            v, i = terminal(fs, br.name, ied.bus)
            _, z2, _ = ied.zones(v, i, sc.pf.V[ied.bus - 1])
            if not z2:
                z2_miss.append(f"{ied.name} {kind}")
    out["security_relay_evaluations"] = n_cases
    out["security_evaluations_by_condition"] = n_by_cond
    out["zone1_operations_for_external_faults"] = z1_bad
    out["zone2_misses_at_99pct_of_own_line"] = z2_miss

    # 3. load encroachment -------------------------------------------------------
    enc = {}
    for lf in (1.0, 1.5):
        fs = sc.solve(None, load_factor=lf)
        ratios, operates = [], 0
        for br, ied in ieds:
            v, i = terminal(fs, br.name, ied.bus)
            z1, z2, _ = ied.zones(v, i, sc.pf.V[ied.bus - 1])
            operates += int(z2)
            if abs(i[0]) > 1e-6:
                ratios.append(abs(v[0] / i[0]) / abs(ied.zr2))
        enc[f"load_x{lf}"] = {"min_ratio_zload_to_zone2_reach": r(min(ratios), 2), "zone2_operations": operates}
    out["load_encroachment"] = enc

    # 4. STATCOM infeed on the bus-4 relay of L45 looking into L57 --------------------
    br45 = next(b for b, i in ieds if b.name == "L45")
    ied45 = next(i for b, i in ieds if i.name == "IED_L45_B4")
    infeed = {}
    for kind in ("3ph", "slg"):
        for iq in (0.0, 1.0):
            last = 0.0
            zapp = []
            for x in np.round(np.arange(0.0, 1.0, 0.02), 2):
                fs = sc.solve(Fault(kind, branch="L57", m=max(x, 0.001)), statcom_iq=iq)
                v, i = terminal(fs, "L45", 4)
                _, z2, loops = ied45.zones(v, i, sc.pf.V[3])
                vl, il = loops[0] if kind == "slg" else loops[3]
                zapp.append(vl / il)
                if z2:
                    last = x
            infeed[f"{kind}|iq={iq}"] = {"zone2_reach_into_L57_pct": r(last * 100, 0),
                                          "apparent_z_at_bus5_pu": [r(zapp[0].real, 4), r(zapp[0].imag, 4)]}
    out["statcom_infeed_L45_B4"] = infeed
    _ = br45

    # 5. 51N coordination: primary IED_L46_B6 (looks to bus 4), backup IED_L69_B9 (looks to bus 6) -----
    prim_pick, back_pick = 0.20, 0.20
    tms_p = 0.10
    x6 = np.round(np.arange(0.0, 1.0, 0.05), 2)
    i_p, i_b = [], []
    for x in x6:
        fs = sc.solve(Fault("slg", branch="L46", m=1.0 - max(x, 0.001)))  # L46 runs 4 -> 6
        _, ip = terminal(fs, "L46", 6)
        _, ib = terminal(fs, "L69", 9)
        i_p.append(abs(ip.sum()))
        i_b.append(abs(ib.sum()))
    i_p, i_b = np.array(i_p), np.array(i_b)
    t_p = iec_trip_time("SI", i_p / prim_pick, tms_p)
    tms_b = None
    for tms in np.round(np.arange(0.05, 1.01, 0.05), 2):
        t_b = iec_trip_time("SI", i_b / back_pick, tms)
        ok = np.all(t_b - t_p >= 0.3 - 1e-9)
        if ok:
            tms_b = float(tms)
            break
    t_b = iec_trip_time("SI", i_b / back_pick, tms_b)
    out["coordination_51N"] = {
        "curve": "IEC standard inverse",
        "primary": {"ied": "IED_L46_B6", "pickup_3i0_pu": prim_pick, "tms": tms_p},
        "backup": {"ied": "IED_L69_B9", "pickup_3i0_pu": back_pick, "tms_selected": tms_b},
        "cti_required_s": 0.3,
        "min_cti_s": r(np.min(t_b - t_p), 3),
        "primary_3i0_range_a": [r(i_p.min() * I_BASE_A, 0), r(i_p.max() * I_BASE_A, 0)],
        "backup_3i0_range_a": [r(i_b.min() * I_BASE_A, 0), r(i_b.max() * I_BASE_A, 0)],
        "primary_time_range_s": [r(t_p.min(), 3), r(t_p.max(), 3)],
        "backup_time_range_s": [r(t_b.min(), 3), r(t_b.max(), 3)],
    }
    save_json("reach_coordination.json", out)

    # ---- plots
    # TCC
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    I = np.logspace(np.log10(0.21), np.log10(30), 400)
    ax.loglog(I * I_BASE_A, iec_trip_time("SI", I / prim_pick, tms_p), color=C_MAIN, label=f"primary IED_L46_B6 (TMS {tms_p})")
    ax.loglog(I * I_BASE_A, iec_trip_time("SI", I / back_pick, tms_b), color=C_ACC, label=f"backup IED_L69_B9 (TMS {tms_b})")
    ax.loglog(i_p * I_BASE_A, t_p, "o", ms=3, color=C_MAIN)
    ax.loglog(i_b * I_BASE_A, t_b, "s", ms=3, color=C_ACC)
    ax.set_xlabel("3I0 [A primary, 230 kV]")
    ax.set_ylabel("operate time [s]")
    ax.set_title("51N coordination, SLG faults along L4-6 (markers)")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8)
    ax.set_ylim(0.05, 20)
    savefig(fig, "coordination_51N.png")

    # R-X diagram for IED_L57_B5
    ied = next(i for b, i in ieds if i.name == "IED_L57_B5")
    br = next(b for b, i in ieds if i.name == "IED_L57_B5")
    fig, ax = plt.subplots(figsize=(5.5, 5.5))
    th = np.linspace(0, 2 * np.pi, 300)
    for zr, lab, c in ((ied.zr1, "zone 1 (80 %)", C_MAIN), (ied.zr2, "zone 2 (120 %)", C_ACC)):
        circ = zr / 2 + abs(zr) / 2 * np.exp(1j * th)
        ax.plot(circ.real * Z_BASE, circ.imag * Z_BASE, color=c, label=lab)
    zl = complex(br.r, br.x)
    ax.plot([0, zl.real * Z_BASE], [0, zl.imag * Z_BASE], "k-", lw=1, label="line impedance")
    for kind, mk, li in (("3ph", "o", 3), ("slg", "s", 0)):
        pts = []
        for x in np.round(np.arange(0.1, 1.51, 0.1), 2):
            if x <= 1.0:
                fs = sc.solve(Fault(kind, branch="L57", m=x))
                v, i = terminal(fs, "L57", 5)
            else:  # beyond bus 7 on L78
                fs = sc.solve(Fault(kind, branch="L78", m=x - 1.0))
                v, i = terminal(fs, "L57", 5)
            loops = ied.zones(v, i, sc.pf.V[4])[2]
            vl, il = loops[li]
            pts.append(vl / il * Z_BASE)
        pts = np.array(pts)
        ax.plot(pts.real, pts.imag, mk + "--", ms=4, lw=0.7, label=f"{kind} fault 10-150 % ({'AB' if li == 3 else 'AG'} loop)")
    ax.set_xlabel("R [ohm primary]")
    ax.set_ylabel("X [ohm primary]")
    ax.set_title("IED_L57_B5 mho zones and fault trajectories")
    ax.axis("equal")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, loc="lower right")
    savefig(fig, "rx_IED_L57_B5.png")

    # step distance diagram along 9 -> 6 -> 4
    fig, ax = plt.subplots(figsize=(7, 3.2))
    z69 = abs(complex(0.039, 0.170)) * Z_BASE
    z46 = abs(complex(0.017, 0.092)) * Z_BASE
    ax.plot([0, 0.8 * z69], [0.0, 0.0], color=C_MAIN, lw=4)
    ax.plot([0.8 * z69, 1.2 * z69], [0.3, 0.3], color=C_MAIN, lw=4, label="IED_L69_B9 zones 1/2")
    ax.plot([z69, z69 + 0.8 * z46], [0.02, 0.02], color=C_ACC, lw=4)
    ax.plot([z69 + 0.8 * z46, z69 + 1.2 * z46], [0.32, 0.32], color=C_ACC, lw=4, label="IED_L46_B6 zones 1/2")
    for xb, lab in ((0, "bus 9"), (z69, "bus 6"), (z69 + z46, "bus 4")):
        ax.axvline(xb, color=C_BASE, lw=0.8)
        ax.text(xb, 0.42, lab, ha="center", fontsize=8)
    ax.set_ylim(-0.05, 0.5)
    ax.set_xlabel("impedance from bus 9 [ohm]")
    ax.set_ylabel("operate time [s]")
    ax.legend(fontsize=8, loc="center right")
    ax.grid(alpha=0.3)
    savefig(fig, "step_distance_9_6_4.png")
    print({k: v for k, v in out.items() if k != "zone1_reach_pct"})


if __name__ == "__main__":
    main()
