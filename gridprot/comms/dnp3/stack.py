"""DNP3 outstation and master over TCP (IEEE 1815 subset), built on codec.py.

Outstation
* static database of binary inputs (g1v2) and analog inputs (g30v5)
* event detection: binary change -> class 1 (g2v2, ms timestamp); analog deadband -> class 2 or 3
  (g32v7) per point; event buffer per class, removed only after the master's application confirm
* IIN1: class 1/2/3 events available, device restart (cleared by WRITE g80v1 index 7)
* responses with events set CON; unsupported function codes answer IIN2.0
* corrupted frames and malformed requests are dropped without a response; the session stays open
* a lost connection ends its session; events that were not confirmed stay buffered for the next one

Master
* integrity poll (class 1, 2, 3, 0) at start, then periodic event polls (class 1, 2, 3)
* confirms event responses, clears the restart IIN, keeps a point database and an event log
"""

from __future__ import annotations

import socket
import threading
import time
from dataclasses import dataclass, field

from . import codec as c


@dataclass
class AnalogConfig:
    deadband: float
    cls: int  # 2 or 3


class Outstation:
    def __init__(self, address: int, n_bi: int, analog_cfg: list[AnalogConfig]):
        self.address = address
        self.bi = [c.BinaryPoint(k, False) for k in range(n_bi)]
        self.ai = [c.AnalogPoint(k, 0.0) for k in range(len(analog_cfg))]
        self.acfg = analog_cfg
        self.ai_last_reported = [0.0] * len(analog_cfg)
        self.events: dict[int, list[c.Event]] = {1: [], 2: [], 3: []}
        self._forget_responses()
        self.restart = True
        self.tx_seq = 0
        self.lock = threading.Lock()
        self.event_wall: dict[tuple[str, int, int], float] = {}  # (kind, index, t_ms) -> wall time queued
        self.stats = {"requests": 0, "responses": 0, "confirms": 0, "events_generated": 0}

    # ---------------------------------------------------------------- event confirmation
    # A confirm carries nothing but the sequence number of the response it answers. When several unconfirmed
    # responses carry the same number (repeated poll, or the 4-bit number wrapped), it may belong to any of
    # them, so it removes the events that all of them held. The others stay buffered and are sent again.
    def _forget_responses(self):
        self.pending_seq: int | None = None  # sequence number of the newest response with events
        self.pending: dict[int, tuple[int, list[c.Event]]] = {}  # seq -> (responses sent, events in all of them)
        self.late_confirms: dict[int, int] = {}  # seq -> confirms that may still come for older responses

    def _confirm(self, seq: int):
        if self.late_confirms.get(seq):
            self.late_confirms[seq] -= 1
            return
        if seq != self.pending_seq:
            return
        n, sent = self.pending[seq]
        done = {id(e) for e in sent}  # by identity: two events can be equal in every field
        for cls in (1, 2, 3):
            self.events[cls] = [e for e in self.events[cls] if id(e) not in done]
        late = self.late_confirms
        for s, (k, _) in self.pending.items():
            late[s] = late.get(s, 0) + k
        late[seq] -= 1
        self._forget_responses()
        if n > 1:  # with one candidate the client has read the newest response, so nothing older follows
            self.late_confirms = late
        self.stats["confirms"] += 1

    # ---------------------------------------------------------------- data updates
    def update_binary(self, idx: int, value: bool, t_ms: int):
        with self.lock:
            p = self.bi[idx]
            if p.value != value:
                p.value = value
                ev = c.Event("bi", idx, value, t_ms, 1)
                self.events[1].append(ev)
                self.event_wall[("bi", idx, t_ms)] = time.monotonic()
                self.stats["events_generated"] += 1

    def update_analog(self, idx: int, value: float, t_ms: int):
        with self.lock:
            self.ai[idx].value = value
            cfg = self.acfg[idx]
            if abs(value - self.ai_last_reported[idx]) > cfg.deadband:
                self.ai_last_reported[idx] = value
                ev = c.Event("ai", idx, value, t_ms, cfg.cls)
                self.events[cfg.cls].append(ev)
                self.event_wall[("ai", idx, t_ms)] = time.monotonic()
                self.stats["events_generated"] += 1

    def iin1(self) -> int:
        v = 0
        if self.events[1]:
            v |= c.IIN1_CLASS1
        if self.events[2]:
            v |= c.IIN1_CLASS2
        if self.events[3]:
            v |= c.IIN1_CLASS3
        if self.restart:
            v |= c.IIN1_DEVICE_RESTART
        return v

    # ---------------------------------------------------------------- application
    def handle_apdu(self, apdu: bytes) -> bytes | None:
        try:
            ac, fc, objs = c.parse_request(apdu)
        except ValueError:
            return None  # malformed request: drop it and keep the session
        seq = ac["seq"]
        with self.lock:
            self.stats["requests"] += 1
            if fc == c.FC_CONFIRM:
                self._confirm(seq)
                return None
            if fc == c.FC_WRITE:
                for g, v, q, rng in objs:
                    if g == 80 and rng[0] == 7 and rng[1] == 7 and (rng[2] & 1) == 0:
                        self.restart = False
                return c.response(seq, self.iin1(), 0, b"")
            if fc != c.FC_READ:
                return c.response(seq, self.iin1(), c.IIN2_NO_FUNC_CODE_SUPPORT, b"")
            classes = []
            for g, v, q, _ in objs:
                if g == 60:
                    classes.append({1: 0, 2: 1, 3: 2, 4: 3}[v])
            sent: list[c.Event] = []
            body = b""
            for cls in (1, 2, 3):
                if cls in classes:
                    sent += self.events[cls]
            # keep the APDU modest: at most 100 events per response, rest stays buffered
            sent = sorted(sent, key=lambda e: (e.t_ms, e.cls))[:100]
            body += c.encode_events(sent)
            if 0 in classes:
                body += c.encode_static(self.bi, self.ai)
            con = bool(sent)
            if con:
                n, common = self.pending.get(seq, (0, sent))
                ids = {id(e) for e in sent}
                self.pending_seq, self.pending[seq] = seq, (n + 1, [e for e in common if id(e) in ids])
            self.stats["responses"] += 1
            return c.response(seq, self.iin1(), 0, body, con=con)

    # ---------------------------------------------------------------- TCP server
    def serve(self, port: int, stop: threading.Event, host: str = "127.0.0.1"):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((host, port))
        srv.listen(1)
        srv.settimeout(0.2)
        while not stop.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            try:
                self._session(conn, stop)
            except OSError:
                pass  # connection lost (e.g. reset by the master): keep listening
            finally:
                conn.close()
        srv.close()

    def _session(self, conn: socket.socket, stop: threading.Event):
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        conn.settimeout(0.2)
        with self.lock:
            self._forget_responses()  # a confirm applies to this session's responses
        reader = c.LinkReader()
        trx = c.TransportRx()
        while not stop.is_set():
            try:
                data = conn.recv(4096)
            except socket.timeout:
                continue
            if not data:
                return
            for fr in reader.feed(data):
                if fr.dest != self.address:
                    continue
                apdu = trx.feed(fr.data)
                if apdu is None:
                    continue
                rsp = self.handle_apdu(apdu)
                if rsp is not None:
                    self._send(conn, rsp, fr.src)

    def _send(self, conn, apdu: bytes, master: int):
        out = b""
        for seg, self.tx_seq in c.transport_segments(apdu, self.tx_seq):
            out += c.link_encode(c.PRM | c.FC_UNCONFIRMED_USER_DATA, master, self.address, seg)
        conn.sendall(out)


@dataclass
class MasterLog:
    events: list = field(default_factory=list)  # (wall_rx, Event)
    polls: list = field(default_factory=list)  # (wall_tx, wall_rx, kind)
    iin: list = field(default_factory=list)


class Master:
    def __init__(self, address: int, outstation: int):
        self.address = address
        self.outstation = outstation
        self.seq = 0
        self.tx_seq = 0
        self.bi: dict[int, bool] = {}
        self.ai: dict[int, float] = {}
        self.log = MasterLog()
        self.sock: socket.socket | None = None
        self.reader = c.LinkReader()
        self.trx = c.TransportRx()

    def connect(self, port: int, host: str = "127.0.0.1", timeout: float = 5.0):
        t0 = time.monotonic()
        while True:
            try:
                self.sock = socket.create_connection((host, port), timeout=1.0)
                break
            except OSError:
                if time.monotonic() - t0 > timeout:
                    raise
                time.sleep(0.05)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def _send(self, apdu: bytes):
        out = b""
        for seg, self.tx_seq in c.transport_segments(apdu, self.tx_seq):
            out += c.link_encode(c.DIR | c.PRM | c.FC_UNCONFIRMED_USER_DATA, self.outstation, self.address, seg)
        self.sock.sendall(out)

    def _recv_apdu(self, timeout: float = 2.0) -> bytes:
        self.sock.settimeout(timeout)
        while True:
            data = self.sock.recv(4096)
            if not data:
                raise ConnectionError("outstation closed")
            for fr in self.reader.feed(data):
                apdu = self.trx.feed(fr.data)
                if apdu is not None:
                    return apdu

    def request(self, apdu_fn, kind: str) -> c.ParsedResponse:
        seq = self.seq
        self.seq = (self.seq + 1) & 0x0F
        t_tx = time.monotonic()
        self._send(apdu_fn(seq))
        rsp = c.parse_response(self._recv_apdu())
        t_rx = time.monotonic()
        self.log.polls.append((t_tx, t_rx, kind))
        self.log.iin.append((t_rx, rsp.iin1, rsp.iin2))
        for k, (v, _f) in rsp.static_bi.items():
            self.bi[k] = v
        for k, (v, _f) in rsp.static_ai.items():
            self.ai[k] = v
        for e in rsp.events:
            self.log.events.append((t_rx, e))
            if e.kind == "bi":
                self.bi[e.index] = e.value
            else:
                self.ai[e.index] = e.value
        if rsp.ac["con"]:
            self._send(c.confirm(rsp.ac["seq"]))
        if rsp.iin1 & c.IIN1_DEVICE_RESTART:
            self.request(c.clear_restart, "clear restart")
        return rsp

    def integrity_poll(self):
        return self.request(lambda s: c.class_read(s, (1, 2, 3, 0)), "integrity")

    def event_poll(self):
        return self.request(lambda s: c.class_read(s, (1, 2, 3)), "event")

    def close(self):
        if self.sock:
            self.sock.close()
