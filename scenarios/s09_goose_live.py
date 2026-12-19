"""S09: GOOSE between IED processes on one PC, plus an independent decode of every simulated frame.

Part A (live, wall clock): a publisher process ("IED_L57_B5", trip data set) toggles PTRC.Tr 400 times
every 25 ms and then holds its state for 2.5 s. Two subscriber processes decode every frame. Raw
Ethernet needs CAP_NET_RAW (root), so the complete GOOSE Ethernet frames are carried as UDP payloads on
127.0.0.1 instead of being sent on an Ethernet interface. Measured: event-to-decode latency (state
change in the publisher to decoded frame in the subscriber, same monotonic clock) and the
retransmission schedule seen by the subscribers.

Part B: every frame written to the simulation pcaps (S03-S05) is decoded by our codec and by
libiec61850's GOOSE parser (via ctypes), and the fields are compared.
"""

from __future__ import annotations

import glob
import multiprocessing as mp
import socket
import time

import numpy as np
from common import RES, r, save_json

from gridprot.comms.goose.codec import Quality, decode_frame
from gridprot.comms.goose.pcap import read_pcap
from gridprot.comms.goose.publisher import GooseConfig, GoosePublisher

PORTS = (30101, 30102)
N_EVENTS = 400
GAP = 0.025
HOLD = 2.5
GOCB = "IED_L57_B5PROT/LLN0$GO$gcbTrip"


def subscriber(port: int, q: mp.Queue, ready: mp.Event, stop_after: float):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", port))
    s.settimeout(0.5)
    ready.set()
    log = []
    t_end = time.monotonic() + stop_after
    while time.monotonic() < t_end:
        try:
            raw = s.recv(2048)
        except socket.timeout:
            continue
        p = decode_frame(raw).pdu
        log.append((time.monotonic_ns(), p.st_num, p.sq_num, p.tal_ms, bool(p.data[0])))
    q.put((port, log))


def main():
    total = 1.0 + N_EVENTS * GAP + HOLD + 1.0
    q = mp.Queue()
    readies = [mp.Event() for _ in PORTS]
    procs = [mp.Process(target=subscriber, args=(pt, q, rd, total)) for pt, rd in zip(PORTS, readies)]
    for p in procs:
        p.start()
    for rd in readies:
        rd.wait(5)
    tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(raw: bytes, now: float):
        for pt in PORTS:
            tx.sendto(raw, ("127.0.0.1", pt))

    cfg = GooseConfig(GOCB, "IED_L57_B5PROT/LLN0$dsTrip", "IED_L57_B5", 0x3004, bytes.fromhex("020000000005"))
    clock = lambda: time.monotonic_ns() / 1e9  # noqa: E731
    pub = GoosePublisher(cfg, [False, Quality(0), False, Quality(0), False, Quality(0)], send)
    pub.start(clock())
    ev_times = {}
    t_next = clock() + 0.5
    state = False
    for k in range(N_EVENTS):
        while clock() < t_next:
            pub.tick(clock())
            time.sleep(0.0001)
        state = not state
        now = clock()
        pub.update(now, [state, Quality(0), False, Quality(0), False, Quality(0)])
        ev_times[pub.st_num] = now
        t_next += GAP
    t_hold_end = clock() + HOLD
    while clock() < t_hold_end:
        pub.tick(clock())
        time.sleep(0.0002)
    logs = dict(q.get(timeout=total + 10) for _ in PORTS)
    for p in procs:
        p.join()

    out = {"transport": "GOOSE Ethernet frames as UDP payloads on 127.0.0.1 (no raw Ethernet without root)",
           "events": N_EVENTS, "event_spacing_ms": GAP * 1e3, "subscribers": len(PORTS)}
    last_st = pub.st_num
    per_sub = {}
    for port, log in logs.items():
        lat = [(t_ns / 1e9 - ev_times[st]) * 1e3 for t_ns, st, sq, tal, v in log if sq == 0 and st in ev_times]
        seen = {(st, sq) for _, st, sq, _, _ in log}
        sent = {(s, sq) for (_, s, sq, _) in pub.log}
        ts_last = [t_ns / 1e9 for t_ns, st, sq, tal, v in log if st == last_st]
        gaps = [r((b - a) * 1e3, 2) for a, b in zip(ts_last, ts_last[1:])]
        per_sub[str(port)] = {
            "frames_received": len(log), "frames_sent": len(pub.log), "frames_lost": len(sent - seen),
            "state_changes_decoded": len(lat),
            "latency_ms": {"median": r(np.median(lat), 3), "p99": r(np.percentile(lat, 99), 3), "max": r(max(lat), 3)},
            "retx_gaps_ms_after_last_event": gaps,
        }
    out["per_subscriber"] = per_sub
    nominal = []
    g = cfg.t1
    while sum(nominal) / 1e3 < HOLD - 1.0:
        nominal.append(r(g * 1e3, 1))
        g = min(2 * g, cfg.t0)
    out["nominal_gaps_ms"] = nominal
    tal = [t for (_, s, sq, t) in pub.log if s == last_st]
    out["tal_ms_after_last_event"] = tal[:len(nominal) + 1]

    # Part B: libiec61850 decode of the simulation pcaps
    try:
        from gridprot.comms.goose.libiec_check import libiec_decode

        n = agree = 0
        files = sorted(glob.glob(str(RES / "s0*_goose*.pcap")) + glob.glob(str(RES / "s0*_bf_goose.pcap")))
        files = sorted(set(files))
        for fpath in files:
            for _, raw in read_pcap(fpath):
                n += 1
                ours = decode_frame(raw).pdu
                lib = libiec_decode(raw, ours.gocb_ref)
                if lib and lib["stNum"] == ours.st_num and lib["sqNum"] == ours.sq_num and \
                        lib["tal_ms"] == ours.tal_ms and lib["confRev"] == ours.conf_rev and \
                        [d for d in lib["data"] if isinstance(d, bool)] == [d for d in ours.data if isinstance(d, bool)]:
                    agree += 1
        out["libiec61850_check"] = {"pcaps": [f.split("/")[-1] for f in files], "frames": n, "frames_agree": agree}
    except ImportError as e:
        out["libiec61850_check"] = {"skipped": str(e)}
    save_json("goose_live.json", out)
    print(out)


if __name__ == "__main__":
    main()
