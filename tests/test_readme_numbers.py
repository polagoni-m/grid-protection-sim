"""Every number in the README's headline and Results section must equal the committed result it comes from.

Each statement is rebuilt from ``results/`` with its surrounding words, so a value counts where it is
quoted and not anywhere else in the file. A number that no rebuilt statement covers fails the test too.
"""

import csv
import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np

from gridprot.comms.feed import load_feed
from gridprot.comms.goose.pcap import read_pcap
from gridprot.power.case9 import wscc9
from gridprot.power.statcom import StatcomParams
from gridprot.protection.scheme import LineSettings

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
README = (ROOT / "README.md").read_text(encoding="utf-8")


def J(name):
    return json.loads((RES / name).read_text(encoding="utf-8"))


def plain(md: str) -> str:
    """Markdown without images, bold marks, code spans and line breaks."""
    md = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", md)
    md = re.sub(r"`[^`]*`", " ", md).replace("**", "")
    return " ".join(md.replace("IEC 61850", "").split())


def quoted_sections(readme: str) -> str:
    headline = readme[readme.index("Headline results:"):readme.index("## Architecture")]
    return plain(headline + readme[readme.index("## Results"):readme.index("## How to run")])


def distinct_captures() -> tuple[int, int, int]:
    """(distinct pcap files, frames in them, frames in all pcap files)."""
    files = sorted(RES.glob("s0*goose*.pcap"))
    distinct = {f.read_bytes(): f for f in files}
    return len(distinct), sum(len(read_pcap(f)) for f in distinct.values()), sum(len(read_pcap(f)) for f in files)


def feed_delay_ms() -> tuple[float, float]:
    """Shortest and longest time from an SOE breaker/trip entry to the feed sample that shows it."""
    feed = load_feed(RES / "s03_scada_feed.csv")
    with open(RES / "s03_soe_statcom.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    delays = []
    for r in rows:
        if (r["source"].startswith("52_") and r["event"] == "open") or r["event"] in ("trip", "trip reset"):
            v = feed[r["source"] if r["source"].startswith("52_") else r["source"] + "_Tr"]
            t = feed["t"][1:][np.diff(v) != 0] * 1e3 - float(r["t_ms"])
            delays.append(t[t >= 0].min())
    assert len(delays) == J("dnp3_scada.json")["binary_transitions_in_feed"]
    return min(delays), max(delays)


def study_settings_note() -> str:
    """The sentence that separates the 51N study settings from those of the simulated relays."""
    c51 = J("reach_coordination.json")["coordination_51N"]
    return (f"The 51N coordination study's time settings (TMS {c51['primary']['tms']:.2f} and "
            f"{c51['backup']['tms_selected']:.2f}) are separate from the simulated relays' setting "
            f"(TMS {LineSettings().n51_tms:.2f}).")


def bus_types_note() -> tuple[str, str]:
    """Where breaker failure can isolate a fault: buses with lines only, or also a step-up transformer."""
    branches = wscc9().branches
    lines, xfmrs = ({bus for b in branches if b.kind == kind for bus in (b.f, b.t)} for kind in ("line", "xfmr"))
    a, b, c = sorted(lines - xfmrs)
    d, e, f = sorted(lines & xfmrs)
    return (f"Buses {a}, {b} and {c} have only lines and loads",
            f"At buses {d}, {e} and {f} the generator step-up transformer also feeds the fault")


@lru_cache
def statements() -> list[str]:
    pf, ls, fv = J("powerflow.json"), J("statcom_loadstep.json"), J("fault_voltage_support.json")
    cl, pt, bf = J("control_loops.json"), J("pott_and_security.json"), J("breaker_failure.json")
    rc, uv = J("reach_coordination.json"), J("undervoltage_27.json")
    gl, mms, dnp = J("goose_live.json"), J("mms.json"), J("dnp3_scada.json")
    w, wo = fv["with_statcom"], fv["without_statcom"]
    lw, lo, iq = ls["with_statcom"], ls["without_statcom"], ls["with_statcom"]["iq_response"]
    s1, s2 = gl["per_subscriber"].values()
    pott, step = pt["slg_L57_90pct_pott"]["cleared_ms"], pt["slg_L57_90pct_step_distance"]["cleared_ms"]
    n_z1, n_eval = len(rc["zone1_operations_for_external_faults"]), rc["security_relay_evaluations"]
    by_cond = rc["security_evaluations_by_condition"]
    n_same = {by_cond[k] for k in ("nominal", "statcom_1pu_infeed", "load_x1.5")}
    assert len(n_same) == 1
    n_files, n_frames, n_all = distinct_captures()
    assert n_files == 3 and gl["libiec61850_check"]["frames"] == n_all
    assert rc["zone2_misses_at_99pct_of_own_line"] == [] and rc["load_encroachment"]["load_x1.5"]["zone2_operations"] == 0
    terminals = {k.split("|")[0] for k in rc["zone1_reach_pct"]}
    (r0, r1), (q0, q1) = rc["zone1_reach_bolted_min_max_pct"], rc["zone1_reach_10ohm_min_max_pct"]
    c51, inj, scr = rc["coordination_51N"], cl["vref_injection_full_sim"], cl["voltage_loop_vs_grid_strength"]
    d_gain = max(abs(p["sim_gain_db"] - p["linear_gain_db"]) for p in inj)
    d_phase = max(abs(p["sim_phase_deg"] - p["linear_phase_deg"]) for p in inj)
    uvs, st = uv["uv_setting"], uv["without_statcom"]
    d0, d1 = feed_delay_ms()
    gaps, nom = s1["retx_gaps_ms_after_last_event"], [f"{g:.0f}" for g in gl["nominal_gaps_ms"]]
    loops = ["inner current (delay as lag)", "inner current (Pade, 1.5 Td)", f"AC voltage (X_th {StatcomParams().x_th} pu)",
             "AC voltage (Pade, 1.5 Td)", "DC voltage", "PLL"]
    assert len(loops) == len(cl["margins"])
    out = [
        # headline
        f"clears a 90 % SLG fault in {pott} ms vs {step} ms with step distance",
        f"the STATCOM holds bus 5 at or above {w['v5_post_clear_min']} pu after a cleared three-phase fault "
        f"({wo['v5_post_clear_min']} pu without)",
        f"in three distinct captures ({n_frames} frames)",
        f"{n_z1} zone-1 operations in {n_eval} out-of-zone evaluations.",
        # power flow
        f"solution within {pf['max_abs_dv_vs_published_pu']} pu and {pf['max_abs_dangle_vs_published_deg']} deg "
        "(published values are rounded to 0.001 pu / 0.1 deg)",
        f"Bus 5 ({wscc9().load[5].real * 100:.0f} MW, the largest load, and the lowest voltage): Thevenin impedance behind X'd "
        f"{pf['thevenin_z_behind_xdp_pu']['5']} pu, {pf['bus5_short_circuit_mva']} MVA short-circuit level, "
        f"{pf['bus5_scr_vs_100mva_statcom']} times the 100 MVA STATCOM rating",
        # load step
        f"Load step +{ls['load_step_pu'][0] * 100:.0f} MW / +{ls['load_step_pu'][1] * 100:.0f} Mvar at bus 5",
        rf"| \|V5\| 0.5 s after the step | {lo['v5_at_0p5s_after']} pu | {lw['v5_at_0p5s_after']} pu |",
        rf"| \|V5\| at 2 s | {lo['v5_final_2s']} pu | {lw['v5_final_2s']} pu |",
        f"| reactive current 10 % / 90 % of final | - | {iq['t10_ms']} ms / {iq['t90_ms']} ms |",
        f"| iq overshoot / 2 % settling | - | {iq['overshoot_pct']} % / {iq['settle_ms']} ms |",
        # fault
        "Three-phase fault on line 5-7, 30 % from bus 5, cleared by the relays",
        "| relay trip, both ends / fault cleared | " + " | ".join(
            f"{k['trip_B5_ms']} ms / {k['cleared_ms']} ms" for k in (wo, w)) + " |",
        rf"| minimum \|V5\| after clearing | {wo['v5_post_clear_min']} pu | {w['v5_post_clear_min']} pu |",
        rf"| time with \|V5\| < 0.9 pu after clearing | {wo['v5_time_below_0p9_after_clear_ms']} ms | "
        f"{w['v5_time_below_0p9_after_clear_ms']} ms |",
        f"| reactive current reaches 0.9 pu | - | {w['iq_time_to_0p9pu_after_fault_ms']} ms after inception |",
        f"| DC-link range | - | {w['vdc_min']}-{w['vdc_max']} pu |",
        f"|V5| overshoots to {w['v5_post_clear_max']} pu at clearing",
        "No relay other than the two on line 5-7 tripped",
        f"27 undervoltage load shedding at bus {uvs['bus']} for the same fault (setting chosen for this study: "
        f"{uvs['pickup_pu']:.2f} pu, {uvs['delay_s']:.2f} s;",
        f"it trips {st['uv_trip_ms_after_fault']} ms after inception and sheds the {st['load_shed_mw']:.0f} MW load",
        # control loops
        *(f"| {name} | {m['crossover_hz']} Hz | {m['phase_margin_deg']} deg | "
          + ("inf |" if m["gain_margin_db"] == "inf" else f"{m['gain_margin_db']} dB |")
          for name, m in zip(loops, cl["margins"])),
        f"63 % rise in {cl['inner_step_stiff_grid']['t63_ms']} ms (design time constant "
        f"{cl['inner_step_stiff_grid']['design_tau_i_ms']:.0f} ms)",
        f"({inj[0]['f_hz']:.0f}-{inj[-1]['f_hz']:.0f} Hz) agrees with the linear closed-loop model within "
        f"{d_gain:.2f} dB and {d_phase:.1f} deg",
        f"phase margin falls from {scr[0]['phase_margin_deg']} deg at SCR {scr[0]['scr']:.0f} to "
        f"{scr[-1]['phase_margin_deg']} deg at SCR {scr[-1]['scr']}",
        # protection
        f"SLG fault at 90 % of line 5-7: cleared in {pott} ms with POTT over GOOSE vs {step} ms with step distance",
        f"Breaker failure (52_L78_B8 stuck): 50BF at {bf['bf_operate_ms']} ms, GOOSE received at the bus-8 neighbour at "
        f"{bf['bf_goose_rx_at_L89_B8_ms']} ms, fault isolated at {bf['fault_isolated_ms']} ms",
        *bus_types_note(),
        f"Static reach sweep, {len(terminals)} terminals x 3 fault types: bolted zone-1 reach {r0:.0f}-{r1:.0f} % "
        f"(setting {LineSettings().z1_frac * 100:.0f} %); {q0:.0f}-{q1:.0f} % with {rc['rf_ohm_high']:.0f} ohm fault resistance",
        f"{n_z1} zone-1 operations in {n_eval} evaluations of the {len(terminals) - 2} terminals of the other lines for "
        f"faults at 5-95 % of each line (static model; {n_same.pop()} each at nominal load, with 1 pu STATCOM infeed at bus 5 "
        f"and at 150 % load, plus {by_cond['rf_10ohm']} SLG/LL with {rc['rf_ohm_high']:.0f} ohm fault resistance); "
        "zone 2 covers 99 % of every line for bolted faults; no zone-2 operation at 150 % load (load impedance at least "
        f"{rc['load_encroachment']['load_x1.5']['min_ratio_zload_to_zone2_reach']} x zone-2 reach)",
        f"51N coordination (IEC SI; L4-6 primary TMS {c51['primary']['tms']}, L6-9 backup TMS {c51['backup']['tms_selected']}): "
        f"minimum coordination interval {c51['min_cti_s']} s (required {c51['cti_required_s']} s)",
        study_settings_note(),
        # GOOSE and MMS
        f"All {n_frames} simulated GOOSE frames in three distinct captures",
        f"lists {gl['libiec61850_check']['frames_agree']} of {gl['libiec61850_check']['frames']}, because",
        f"Live publisher + {gl['subscribers']} subscriber processes, {gl['events']} state changes, frames as UDP payloads on "
        f"127.0.0.1: {s1['frames_lost'] + s2['frames_lost']} lost; event-to-decode latency median "
        f"{s1['latency_ms']['median']} ms / {s2['latency_ms']['median']} ms, p99 {s1['latency_ms']['p99']} ms / "
        f"{s2['latency_ms']['p99']} ms (Python under WSL2)",
        f"gaps after an event: {', '.join(str(g) for g in gaps)} ms (nominal {', '.join(nom[:3])} ... {', '.join(nom[-2:])} ms)",
        f"{mms['reads_consistent_with_feed']} of {mms['reads']} reads returned a value the server published in the request "
        f"window ({mms['reads'] - mms['reads_consistent_with_feed']} fell just outside the 5 ms matching window); "
        f"read round trip median {mms['read_rtt_ms']['median']} ms",
        # DNP3
        f"replaying the fault ({dnp['points']['binary_inputs']} binary, {dnp['points']['analog_inputs']} analog points), "
        f"master polling class 1/2/3 every {dnp['event_poll_period_ms']:.0f} ms: all {dnp['binary_events_received']} "
        f"breaker/trip transitions arrived as class-1 events, time-stamped on the 2 ms feed ({d0:.1f} to {d1:.1f} ms after "
        "the relay SOE entry)",
        f"{dnp['analog_events_received']} of {dnp['analog_events_generated']} analog events were delivered",
    ]
    return out


def problems(readme: str) -> list[str]:
    """Statements that do not match the results, then numbers that no statement covers."""
    text = quoted_sections(readme)
    bad = []
    for s in statements():
        # as a whole: no sign, digit or decimal point runs into it from either side
        m = re.search(r"(?<![\w.,+\-\u2212\u2013])" + re.escape(s) + r"(?!\w|[.,]\d)", text)
        if m:
            text = text[:m.start()] + " # " + text[m.end():]
        else:
            bad.append(f"not in the README: {s}")
    for m in re.finditer(r"(?<![\w.])\d+(?:\.\d+)?", text):
        bad.append(f"not tied to a result: ...{text[max(0, m.start() - 50):m.end() + 20]}...")
    scope = plain(readme[readme.index("## Scope and limitations"):])
    iq_max = J("fault_voltage_support.json")["with_statcom"]["iq_max_pu"]
    if f"briefly reaches {iq_max} pu in the fault" not in scope:
        bad.append(f"not in the README scope section: iq max {iq_max} pu")
    return bad


def test_readme_numbers_match_results():
    bad = problems(README)
    assert not bad, "\n".join(bad)


def test_design_notes_separate_the_51n_study_from_the_simulated_relays():
    notes = " ".join((ROOT / "docs" / "DESIGN_NOTES.md").read_text(encoding="utf-8").split())
    assert study_settings_note() in notes


def test_a_wrong_number_anywhere_in_the_quoted_sections_is_reported():
    """Change each number in turn (last digit, a digit or minus sign in front, decimals behind) and expect a report every time."""
    a, b = README.index("Headline results:"), README.index("## How to run")
    arch = range(README.index("## Architecture"), README.index("## Results"))
    code = [range(*m.span()) for m in re.finditer(r"`[^`\n]*`|!\[[^\]]*\]\([^)]*\)|IEC 61850|#+ .*", README)]
    n, missed = 0, []
    for m in re.finditer(r"(?<![\w.])\d+(?:\.\d+)?", README[a:b]):
        pos, num = a + m.start(), m.group()
        if pos in arch or any(pos in c for c in code):
            continue
        n += 1
        for wrong in (num[:-1] + str((int(num[-1]) + 1) % 10), "1" + num, "-" + num,
                      num + ("5" if "." in num else ".5")):
            if not problems(README[:pos] + wrong + README[pos + len(num):]):
                missed.append((README[max(0, pos - 30):pos + 20], wrong))
    assert n > 150 and not missed, missed
