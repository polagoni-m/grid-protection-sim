"""S01: steady-state power flow vs the published Anderson & Fouad solution and vs PYPOWER."""

from __future__ import annotations

import numpy as np
from common import r, save_json
from pypower.api import ppoption, runpf

from gridprot.power.case9 import PUBLISHED_GEN, PUBLISHED_PF, wscc9
from gridprot.power.powerflow import solve
from gridprot.power.simulator import Sim


def pypower_case(case):
    bus = []
    for i in range(1, case.n_bus + 1):
        typ = 3 if i == case.slack else (2 if i in case.gen_p else 1)
        s = case.load.get(i, 0j) * 100
        bus.append([i, typ, s.real, s.imag, 0, 0, 1, case.v_set.get(i, 1.0), 0, 230, 1, 1.1, 0.9])
    gen = []
    for g in (1, 2, 3):
        gen.append([g, case.gen_p.get(g, 0) * 100, 0, 300, -300, case.v_set[g], 100, 1, 300, 10] + [0] * 11)
    branch = [[b.f, b.t, b.r, b.x, b.b, 250, 250, 250, 0, 0, 1, -360, 360] for b in case.branches]
    return {"version": "2", "baseMVA": 100.0, "bus": np.array(bus, float), "gen": np.array(gen, float),
            "branch": np.array(branch, float)}


def main():
    case = wscc9()
    pf = solve(case)
    res, ok = runpf(pypower_case(case), ppoption(VERBOSE=0, OUT_ALL=0))
    vm_pp = res["bus"][:, 7]
    va_pp = res["bus"][:, 8]
    rows = []
    max_dv_pub = max_da_pub = max_dv_pp = max_da_pp = 0.0
    for i in range(case.n_bus):
        vm, va = abs(pf.V[i]), np.degrees(np.angle(pf.V[i]))
        pv, pa = PUBLISHED_PF[i + 1]
        rows.append({"bus": i + 1, "vm": r(vm, 4), "va_deg": r(va, 3), "vm_published": pv, "va_published": pa,
                     "vm_pypower": r(vm_pp[i], 4), "va_pypower": r(va_pp[i], 3)})
        max_dv_pub = max(max_dv_pub, abs(vm - pv))
        max_da_pub = max(max_da_pub, abs(va - pa))
        max_dv_pp = max(max_dv_pp, abs(vm - vm_pp[i]))
        max_da_pp = max(max_da_pp, abs(va - va_pp[i]))
    gens = {str(b): {"p": r(s.real, 4), "q": r(s.imag, 4), "p_published": PUBLISHED_GEN[b][0],
                     "q_published": PUBLISHED_GEN[b][1]} for b, s in pf.S_gen.items()}
    sim = Sim()
    zth = {str(b + 1): r(abs(sim.net.thevenin1(b, sim.gen_buses, [m.xdp for m in case.machines])), 4)
           for b in range(case.n_bus)}
    out = {
        "nr_iterations": pf.iterations,
        "nr_mismatch": float(pf.mismatch),
        "pypower_converged": bool(ok),
        "max_abs_dv_vs_published_pu": r(max_dv_pub, 4),
        "max_abs_dangle_vs_published_deg": r(max_da_pub, 3),
        "max_abs_dv_vs_pypower_pu": float(f"{max_dv_pp:.2e}"),
        "max_abs_dangle_vs_pypower_deg": float(f"{max_da_pp:.2e}"),
        "buses": rows,
        "generators": gens,
        "thevenin_z_behind_xdp_pu": zth,
        "bus5_short_circuit_mva": r(100 / zth["5"], 1),
        "bus5_scr_vs_100mva_statcom": r(1 / zth["5"], 2),
    }
    save_json("powerflow.json", out)
    print(out["max_abs_dv_vs_published_pu"], out["max_abs_dangle_vs_published_deg"], out["max_abs_dv_vs_pypower_pu"])


if __name__ == "__main__":
    main()
