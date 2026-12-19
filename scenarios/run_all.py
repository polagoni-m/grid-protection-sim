"""Run every study in order and regenerate results/ (about 5-8 minutes on one desktop CPU core)."""

from __future__ import annotations

import importlib
import sys
import time

STUDIES = ["s01_powerflow", "s02_statcom_loadstep", "s03_fault_voltage_support", "s04_pott_and_security",
           "s05_breaker_failure", "s06_undervoltage", "s07_control_loops", "s08_reach_coordination",
           "s09_goose_live", "s10_mms", "s11_dnp3_scada", "s12_animation"]

if __name__ == "__main__":
    only = sys.argv[1:] or STUDIES
    for name in STUDIES:
        if name not in only:
            continue
        t0 = time.time()
        importlib.import_module(name).main()
        print(f"== {name} done in {time.time() - t0:.1f} s", flush=True)
