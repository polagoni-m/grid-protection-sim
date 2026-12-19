"""S10: MMS (libiec61850) read of measurements and trip status from two IED server processes.

IED_L57_B5 (line relay) and STATCOM_B5 run as separate libiec61850 MMS server processes on
127.0.0.1, replaying the S03 feed (with STATCOM) in real time. A client polls every 20 ms. Checks:
* the server's MMS directory (GetNameList) equals the SCD description of each IED,
* every value the client read equals a value the server published within the request window,
* how long after the trip the client first saw PTRC1.Tr.general = True.
"""

from __future__ import annotations

import multiprocessing as mp
import time

import numpy as np
from common import RES, r, save_json

from gridprot.comms.feed import load_feed
from gridprot.comms.iedspec import all_ieds
from gridprot.comms.mms.server import MmsClient, MmsIedServer
from gridprot.comms.scl import read_scd, write_scd

ROOT = RES.parent
PORTS = {"IED_L57_B5": 10102, "STATCOM_B5": 10103}
MAP = {
    "IED_L57_B5": {"floats": {"MMXU1.PhV.phsA.cVal.mag.f": "V5"}, "bools": {"PTRC1.Tr.general": "IED_L57_B5_Tr"},
                   "dbpos": {"XCBR1.Pos.stVal": "52_L57_B5"}},
    "STATCOM_B5": {"floats": {"MMXU1.TotVAr.mag.f": "st_q", "GGIO1.AnIn1.mag.f": "st_vdc"}, "bools": {}, "dbpos": {}},
}
POLL = 0.020


def server_proc(name: str, feed_path, start_at: float, q: mp.Queue, ready: mp.Event):
    feed = load_feed(feed_path)
    ied = next(i for i in all_ieds() if i.name == name)
    srv = MmsIedServer(ied)
    mp_ = MAP[name]

    def push(j):
        srv.update(floats={k: feed[v][j] for k, v in mp_["floats"].items()},
                   bools={k: feed[v][j] > 0.5 for k, v in mp_["bools"].items()},
                   dbpos={k: 2 if feed[v][j] > 0.5 else 1 for k, v in mp_["dbpos"].items()})

    push(0)
    log = [(time.monotonic(), 0)]
    srv.start(PORTS[name])
    ready.set()
    t = feed["t"]
    for j in range(len(t)):
        while time.monotonic() < start_at + t[j]:
            time.sleep(0.0005)
        push(j)
        log.append((time.monotonic(), j))
    time.sleep(0.3)
    srv.stop()
    q.put((name, log))


def main():
    scd = ROOT / "scl" / "grid_protection.scd"
    write_scd(scd)
    desc = read_scd(scd)
    feed_path = RES / "s03_scada_feed.csv"
    feed = load_feed(feed_path)
    start_at = time.monotonic() + 1.5
    q = mp.Queue()
    readies = {n: mp.Event() for n in PORTS}
    procs = [mp.Process(target=server_proc, args=(n, feed_path, start_at, q, readies[n])) for n in PORTS]
    for p in procs:
        p.start()
    for e in readies.values():
        e.wait(10)
    clients = {}
    for n, port in PORTS.items():
        c = MmsClient()
        c.connect(port)
        clients[n] = c
    dir_match = {}
    for n, c in clients.items():
        d = c.directory()[n + desc[n]["ld"]]
        dir_match[n] = {ln: sorted(dos) for ln, dos in d.items()} == {ln: sorted(dos) for ln, dos in desc[n]["lns"].items()}
    reads = []  # (ied, ref, feedcol, t_req, t_resp, value)
    t_stop = start_at + feed["t"][-1]
    while time.monotonic() < start_at:
        time.sleep(0.001)
    while time.monotonic() < t_stop:
        t_next = time.monotonic() + POLL
        for n, c in clients.items():
            pre = n + desc[n]["ld"] + "/"
            for ref, col in MAP[n]["floats"].items():
                t0 = time.monotonic()
                v = c.read_float(pre + ref)
                reads.append((n, ref, col, t0, time.monotonic(), v))
            for ref, col in MAP[n]["bools"].items():
                t0 = time.monotonic()
                v = c.read_bool(pre + ref)
                reads.append((n, ref, col, t0, time.monotonic(), float(v)))
        while time.monotonic() < t_next:
            time.sleep(0.0005)
    for c in clients.values():
        c.close()
    logs = dict(q.get(timeout=20) for _ in PORTS)
    for p in procs:
        p.join()

    ok = 0
    for n, ref, col, t0, t1, v in reads:
        lg = logs[n]
        ts = np.array([a for a, _ in lg])
        js = [j for a, j in lg if t0 - 0.005 <= a <= t1]
        k = np.searchsorted(ts, t0 - 0.005) - 1
        if k >= 0:
            js.append(lg[k][1])
        cand = np.float32(feed[col][js]) if col not in ("IED_L57_B5_Tr",) else (feed[col][js] > 0.5).astype(float)
        if np.any(np.abs(cand - v) <= 1e-6 * max(1.0, abs(v))):
            ok += 1
    rtt = [(t1 - t0) * 1e3 for *_, t0, t1, _ in reads]
    # time from the trip being written to the server until the client first read it
    lg = logs["IED_L57_B5"]
    j_trip = int(np.argmax(feed["IED_L57_B5_Tr"] > 0.5))
    t_written = next(a for a, j in lg if j >= j_trip)
    t_seen = next(t1 for n, ref, col, t0, t1, v in reads if col == "IED_L57_B5_Tr" and v > 0.5)
    out = {
        "library": "libiec61850 1.5.2 via pyiec61850 1.5.2a1 (SWIG bindings, PyPI wheel)",
        "transport": "MMS over TCP, 127.0.0.1, two server processes",
        "directory_matches_scd": dir_match,
        "reads": len(reads),
        "reads_consistent_with_feed": ok,
        "read_rtt_ms": {"median": r(np.median(rtt), 3), "p99": r(np.percentile(rtt, 99), 3), "max": r(max(rtt), 3)},
        "poll_period_ms": POLL * 1e3,
        "trip_visible_to_client_after_ms": r((t_seen - t_written) * 1e3, 2),
    }
    save_json("mms.json", out)
    print(out)


if __name__ == "__main__":
    main()
