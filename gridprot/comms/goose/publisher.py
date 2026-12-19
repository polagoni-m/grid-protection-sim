"""GOOSE publisher retransmission state machine and subscriber supervision (IEC 61850-8-1 Sec. 18).

On a data-set change the publisher increments stNum, resets sqNum to 0 and sends immediately. It then
repeats the message with sqNum incrementing at intervals T1, 2*T1, 4*T1, ... until the interval reaches
the heartbeat time T0. Each message carries timeAllowedToLive (TAL) = 2 x the time to the next
message, so a subscriber that hears nothing for TAL can declare the stream lost.

The class is clock-agnostic: ``tick(now)`` is called with simulation time (inside the power-system
simulation) or with a wall clock (in the multi-process loopback demo).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from .codec import GooseFrame, GoosePdu, Quality, decode_frame, encode_frame, goose_mac


@dataclass
class GooseConfig:
    gocb_ref: str
    dat_set: str
    go_id: str
    appid: int
    src_mac: bytes
    t1: float = 0.002  # first retransmission interval [s]
    t0: float = 1.0  # heartbeat interval [s]
    conf_rev: int = 1


class GoosePublisher:
    def __init__(self, cfg: GooseConfig, values: list, send: Callable[[bytes, float], None]):
        self.cfg = cfg
        self.values = list(values)
        self.send = send
        self.st_num = 0
        self.sq_num = 0
        self.interval = cfg.t0
        self.next_tx = 0.0
        self.started = False
        self.log: list[tuple[float, int, int, int]] = []  # (t, stNum, sqNum, TAL ms)

    def _tx(self, now: float, t_event: float):
        gap = self.interval
        tal_ms = int(round(2 * gap * 1000))
        pdu = GoosePdu(gocb_ref=self.cfg.gocb_ref, tal_ms=tal_ms, dat_set=self.cfg.dat_set,
                       go_id=self.cfg.go_id, t=t_event, st_num=self.st_num, sq_num=self.sq_num,
                       conf_rev=self.cfg.conf_rev, data=list(self.values))
        frame = GooseFrame(dst=goose_mac(self.cfg.appid), src=self.cfg.src_mac, appid=self.cfg.appid, pdu=pdu)
        raw = encode_frame(frame)
        self.log.append((now, self.st_num, self.sq_num, tal_ms))
        self.send(raw, now)
        self.sq_num += 1
        self.next_tx = now + gap
        self.interval = min(2 * gap, self.cfg.t0)  # gaps after an event: T1, 2T1, 4T1, ... T0

    def start(self, now: float):
        self.started = True
        self.st_num = 1
        self.sq_num = 0
        self.interval = self.cfg.t0
        self.t_event = now
        self._tx(now, now)

    def update(self, now: float, values: list) -> bool:
        """Publish new values if they changed; returns True on a state change."""
        if values == self.values:
            return False
        self.values = list(values)
        self.st_num += 1
        self.sq_num = 0
        self.interval = self.cfg.t1
        self.t_event = now
        self._tx(now, now)
        return True

    def tick(self, now: float):
        if self.started and now + 1e-9 >= self.next_tx:
            self._tx(now, self.t_event)


@dataclass
class SubscriberState:
    st_num: int = -1
    sq_num: int = -1
    last_rx: float = -1.0
    tal: float = 0.0
    values: list = field(default_factory=list)
    valid: bool = False


class GooseSubscriber:
    """Decodes frames for one gocbRef, reports new states and TAL expiry."""

    def __init__(self, gocb_ref: str, on_change: Callable[[float, list, int], None],
                 on_timeout: Callable[[float], None] | None = None):
        self.gocb_ref = gocb_ref
        self.on_change = on_change
        self.on_timeout = on_timeout
        self.s = SubscriberState()
        self.rx_log: list[tuple[float, int, int]] = []

    def receive(self, raw: bytes, now: float) -> bool:
        f = decode_frame(raw)
        p = f.pdu
        if p.gocb_ref != self.gocb_ref:
            return False
        self.rx_log.append((now, p.st_num, p.sq_num))
        new = p.st_num != self.s.st_num
        self.s.st_num, self.s.sq_num = p.st_num, p.sq_num
        self.s.last_rx = now
        self.s.tal = p.tal_ms / 1000.0
        was_valid = self.s.valid
        self.s.valid = True
        if new or not was_valid:
            self.s.values = list(p.data)
            self.on_change(now, list(p.data), p.st_num)
        return True

    def supervise(self, now: float):
        if self.s.valid and now > self.s.last_rx + self.s.tal:
            self.s.valid = False
            if self.on_timeout:
                self.on_timeout(now)


GOOD = Quality(0)
