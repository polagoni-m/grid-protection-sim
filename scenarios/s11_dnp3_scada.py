"""S11: DNP3 SCADA poll of the S03 fault (with STATCOM), over TCP on 127.0.0.1.

An outstation process replays the simulated feed in real time (simulation time = wall time) and
maps it to DNP3 points; the master (this process) does an integrity poll, then class 1/2/3 event
polls every 50 ms. Afterwards every binary transition in the feed must have arrived at the master as
a class-1 event with the right value and millisecond timestamp, and the final static values must match.

Points: BI 0-11 breaker closed (52_*), BI 12-23 line IED trip (PTRC.Tr);
AI 0-8 bus |V| (class 2, deadband 0.01 pu), AI 9 STATCOM Q, AI 10 Vdc, AI 11 iq (class 3, deadband 0.02 pu).
"""

from __future__ import annotations

import multiprocessing as mp
import threading
import time

import numpy as np
from common import RES, r, save_json

from gridprot.comms.dnp3.stack import AnalogConfig, Master, Outstation
from gridprot.comms.feed import EPOCH_MS, load_feed

PORT = 20020
POLL = 0.050
OUT_ADDR, MASTER_ADDR = 10, 1


def point_map(feed):
    bi = [k for k in feed if k.startswith("52_")] + [k for k in feed if k.endswith("_Tr")]
    ai = [f"V{b}" for b in range(1, 10)] + ["st_q", "st_vdc", "st_iq"]
    acfg = [AnalogConfig(0.01, 2)] * 9 + [AnalogConfig(0.02, 3)] * 3
    return bi, ai, acfg


def outstation_proc(feed_path, q: mp.Queue, ready: mp.Event):
    feed = load_feed(feed_path)
    bi, ai, acfg = point_map(feed)
    os_ = Outstation(OUT_ADDR, len(bi), acfg)
    # initial values without events (device restart state)
    for k, name in enumerate(bi):
        os_.bi[k].value = bool(feed[name][0])
    for k, name in enumerate(ai):
        os_.ai[k].value = float(feed[name][0])
        os_.ai_last_reported[k] = float(feed[name][0])
    stop = threading.Event()
    th = threading.Thread(target=os_.serve, args=(PORT, stop), daemon=True)
    th.start()
    ready.wait()
    t = feed["t"]
    t0 = time.monotonic() + 0.3  # give the master time for its integrity poll
    for j in range(len(t)):
        while time.monotonic() < t0 + t[j]:
            time.sleep(0.0005)
        t_ms = EPOCH_MS + int(round(t[j] * 1000))
        for k, name in enumerate(bi):
            os_.update_binary(k, bool(feed[name][j]), t_ms)
        for k, name in enumerate(ai):
            os_.update_analog(k, float(feed[name][j]), t_ms)
    time.sleep(0.6)
    stop.set()
    th.join()
    q.put({"event_wall": os_.event_wall, "stats": os_.stats, "final_bi": [p.value for p in os_.bi],
           "final_ai": [p.value for p in os_.ai]})


def main():
    feed_path = RES / "s03_scada_feed.csv"
    feed = load_feed(feed_path)
    bi, ai, _ = point_map(feed)
    q, ready = mp.Queue(), mp.Event()
    p = mp.Process(target=outstation_proc, args=(feed_path, q, ready))
    p.start()
    m = Master(MASTER_ADDR, OUT_ADDR)
    m.connect(PORT)
    m.integrity_poll()
    ready.set()
    t_end = time.monotonic() + 0.3 + feed["t"][-1] + 0.4
    while time.monotonic() < t_end:
        t_next = time.monotonic() + POLL
        m.event_poll()
        while time.monotonic() < t_next:
            time.sleep(0.001)
    m.integrity_poll()
    m.close()
    res = q.get(timeout=10)
    p.join()

    # expected binary transitions from the feed
    t = feed["t"]
    expected = []
    for k, name in enumerate(bi):
        v = feed[name]
        for j in np.where(np.diff(v) != 0)[0] + 1:
            expected.append((k, bool(v[j]), EPOCH_MS + int(round(t[j] * 1000))))
    got_bi = [(e.index, e.value, e.t_ms) for _, e in m.log.events if e.kind == "bi"]
    lat_bi = [(rx - res["event_wall"][("bi", e.index, e.t_ms)]) * 1e3 for rx, e in m.log.events if e.kind == "bi"]
    lat_ai = [(rx - res["event_wall"][("ai", e.index, e.t_ms)]) * 1e3 for rx, e in m.log.events if e.kind == "ai"]
    n_ai_gen = sum(1 for key in res["event_wall"] if key[0] == "ai")
    static_ok = all(m.bi[k] == res["final_bi"][k] for k in range(len(bi))) and \
        all(abs(m.ai[k] - res["final_ai"][k]) < 1e-6 for k in range(len(ai)))
    rtt = [(rx - tx) * 1e3 for tx, rx, kind in m.log.polls if kind == "event"]
    out = {
        "transport": "TCP 127.0.0.1, outstation and master in separate processes",
        "points": {"binary_inputs": len(bi), "analog_inputs": len(ai)},
        "event_poll_period_ms": POLL * 1e3,
        "binary_transitions_in_feed": len(expected),
        "binary_events_received": len(got_bi),
        "binary_events_match_feed_exactly": sorted(got_bi) == sorted(expected),
        "analog_events_generated": n_ai_gen,
        "analog_events_received": len(lat_ai),
        "final_static_values_match": bool(static_ok),
        "event_polls": len(rtt),
        "poll_rtt_ms": {"median": r(np.median(rtt), 3), "p99": r(np.percentile(rtt, 99), 3), "max": r(max(rtt), 3)},
        "event_latency_bi_ms": {"median": r(np.median(lat_bi), 2), "max": r(max(lat_bi), 2)},
        "event_latency_ai_ms": {"median": r(np.median(lat_ai), 2), "max": r(max(lat_ai), 2)},
        "outstation_stats": res["stats"],
        "restart_iin_cleared": not (m.log.iin[-1][1] & 0x80),
    }
    save_json("dnp3_scada.json", out)
    print(out)


if __name__ == "__main__":
    main()
