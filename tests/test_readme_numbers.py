"""Every quoted README number must equal the committed result it comes from."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text()


def J(name):
    return json.loads((ROOT / "results" / name).read_text())


def test_readme_numbers_match_results():
    pf, ls, fv = J("powerflow.json"), J("statcom_loadstep.json"), J("fault_voltage_support.json")
    cl, pt, bf, rc = J("control_loops.json"), J("pott_and_security.json"), J("breaker_failure.json"), J("reach_coordination.json")
    gl, mms, dnp, uv = J("goose_live.json"), J("mms.json"), J("dnp3_scada.json"), J("undervoltage_27.json")
    w, wo = fv["with_statcom"], fv["without_statcom"]
    subs = list(gl["per_subscriber"].values())
    vals = [
        pf["max_abs_dv_vs_published_pu"], pf["max_abs_dangle_vs_published_deg"], pf["thevenin_z_behind_xdp_pu"]["5"],
        pf["bus5_short_circuit_mva"], pf["bus5_scr_vs_100mva_statcom"],
        ls["without_statcom"]["v5_at_0p5s_after"], ls["with_statcom"]["v5_at_0p5s_after"],
        ls["without_statcom"]["v5_final_2s"], ls["with_statcom"]["v5_final_2s"],
        ls["with_statcom"]["iq_response"]["t10_ms"], ls["with_statcom"]["iq_response"]["t90_ms"],
        ls["with_statcom"]["iq_response"]["overshoot_pct"], ls["with_statcom"]["iq_response"]["settle_ms"],
        wo["v5_post_clear_min"], w["v5_post_clear_min"], wo["v5_time_below_0p9_after_clear_ms"],
        w["iq_time_to_0p9pu_after_fault_ms"], w["vdc_min"], w["vdc_max"], w["v5_post_clear_max"], w["iq_max_pu"],
        uv["without_statcom"]["uv_trip_ms_after_fault"],
        cl["inner_step_stiff_grid"]["t63_ms"],
        cl["voltage_loop_vs_grid_strength"][0]["phase_margin_deg"], cl["voltage_loop_vs_grid_strength"][-1]["phase_margin_deg"],
        pt["slg_L57_90pct_pott"]["cleared_ms"], pt["slg_L57_90pct_step_distance"]["cleared_ms"],
        bf["bf_operate_ms"], bf["bf_goose_rx_at_L89_B8_ms"], bf["fault_isolated_ms"],
        rc["security_relay_evaluations"], rc["load_encroachment"]["load_x1.5"]["min_ratio_zload_to_zone2_reach"],
        rc["coordination_51N"]["backup"]["tms_selected"], rc["coordination_51N"]["min_cti_s"],
        gl["libiec61850_check"]["frames"], subs[0]["latency_ms"]["median"], subs[1]["latency_ms"]["median"],
        subs[0]["latency_ms"]["p99"], subs[1]["latency_ms"]["p99"],
        mms["reads"], mms["reads_consistent_with_feed"], mms["read_rtt_ms"]["median"],
        dnp["analog_events_received"], dnp["binary_events_received"],
    ]
    for m in cl["margins"]:
        vals += [m["crossover_hz"], m["phase_margin_deg"]]
    missing = [v for v in vals if str(v) not in README]
    assert not missing, missing
    lo, hi = rc["zone1_reach_bolted_min_max_pct"]
    assert f"{lo:.0f}-{hi:.0f} %" in README
    lo, hi = rc["zone1_reach_10ohm_min_max_pct"]
    assert f"{lo:.0f}-{hi:.0f} %" in README
    assert ", ".join(str(g) for g in subs[0]["retx_gaps_ms_after_last_event"]) in README
