"""Protection scheme for the 9-bus system: one line IED per line terminal (12), undervoltage IEDs at
the load buses, breakers, a sequence-of-events (SOE) recorder and an in-simulation GOOSE network.

Line IED functions (logical nodes in brackets, see scl/grid_protection.scd):
* 21 mho distance, 6 loops, zone 1 (80 % of line, instantaneous) and zone 2 (120 %, 0.3 s) [PDIS]
* POTT teleprotection: zone 2 keys a permissive signal to the remote IED over GOOSE; zone 2 plus
  received permissive trips without the zone-2 delay; the received permissive is released when no
  message arrives within the timeAllowedToLive of the last one [PSCH]
* 51N residual inverse-time overcurrent backup (IEC SI) [PTOC]
* 50BF breaker failure: re-trip, then GOOSE trip to the other breakers on the same bus and a direct
  transfer trip to the remote end; resets when the current falls below the detector level and
  starts again if current returns while the trip is latched [RBRF]
* trip matrix [PTRC] -> breaker [XCBR], 3-cycle opening time (ASSUMPTION, 50 ms)

Load-bus IED: 27 undervoltage load shedding [PTUV].

GOOSE messages are real encoded frames (codec.py); they are written to a pcap with simulation-time
stamps and delivered to subscribers after a fixed transfer delay (default 3 ms, the IEC 61850-5
TT6 limit for trip messages; ASSUMPTION, not a measured network latency).
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..comms.goose.codec import Quality, decode_frame
from ..comms.goose.pcap import PcapWriter
from ..comms.goose.publisher import GooseConfig, GoosePublisher, GooseSubscriber
from ..power.case9 import Z0_OVER_Z1
from ..power.network import Network
from ..power.simulator import SAMPLES_PER_CYCLE, Sim, Snapshot
from .elements import (
    POL_ROT,
    BreakerFailure50BF,
    DefiniteTimer,
    DftEstimator,
    InverseTimeOC,
    Undervoltage27,
    loop_quantities,
    mho_operates,
    synth,
)

A = np.exp(2j * np.pi / 3)
TS = 1.0 / (60.0 * SAMPLES_PER_CYCLE)
Q_GOOD = Quality(0)


# ----------------------------------------------------------------------------- SOE
@dataclass
class SOE:
    rows: list[tuple[float, str, str, str]] = field(default_factory=list)

    def log(self, t: float, src: str, event: str, detail: str = ""):
        self.rows.append((t, src, event, detail))

    def first(self, src: str | None = None, event: str | None = None) -> float | None:
        for t, s, e, _ in self.rows:
            if (src is None or s == src) and (event is None or e == event):
                return t
        return None

    def to_csv(self, path: str | Path):
        with open(path, "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["t_ms", "source", "event", "detail"])
            for t, s, e, d in self.rows:
                w.writerow([f"{t * 1000:.3f}", s, e, d])


# ----------------------------------------------------------------------------- breaker
class Breaker:
    def __init__(self, sim: Sim, soe: SOE, branch: str, bus: int, op_time: float = 0.050, stuck: bool = False):
        self.sim, self.soe = sim, soe
        self.branch, self.bus = branch, bus
        self.name = f"52_{branch}_B{bus}"
        self.op_time = op_time
        self.stuck = stuck
        self.closed = True
        self.commanded = False

    def trip(self, t: float, by: str):
        if self.commanded or not self.closed:
            return
        self.commanded = True
        self.soe.log(t, self.name, "open command", by)
        if self.stuck:
            self.soe.log(t, self.name, "stuck (fails to open)", "test condition")
            return
        self.sim.schedule(t + self.op_time, self._open)

    def _open(self):
        self.closed = False
        self.sim.open_breaker(self.branch, self.bus)
        self.soe.log(self.sim.t, self.name, "open", "")


# ----------------------------------------------------------------------------- GOOSE network (in-sim)
class GooseNet:
    def __init__(self, sim: Sim, soe: SOE, delay: float = 0.003, pcap_path: str | Path | None = None):
        self.sim, self.soe = sim, soe
        self.delay = delay
        self.subs: dict[str, list[GooseSubscriber]] = {}
        self.pending: list[tuple[float, bytes]] = []
        self.pubs: list[GoosePublisher] = []
        self.pcap = PcapWriter(pcap_path) if pcap_path else None
        self.n_frames = 0
        self.delivery_log: list[tuple[str, int, int, float, float]] = []  # gocb, st, sq, t_tx, t_rx
        sim.step_hooks.append(self._tick)

    def publisher(self, cfg: GooseConfig, values: list) -> GoosePublisher:
        pub = GoosePublisher(cfg, values, self._send)
        self.pubs.append(pub)
        pub.start(self.sim.t)
        return pub

    def subscribe(self, sub: GooseSubscriber):
        self.subs.setdefault(sub.gocb_ref, []).append(sub)

    def _send(self, raw: bytes, now: float):
        self.n_frames += 1
        if self.pcap:
            self.pcap.write(now, raw)
        self.pending.append((now + self.delay, raw, now))

    def _tick(self, sim: Sim):
        now = sim.t
        for p in self.pubs:
            if now + 1e-9 >= p.next_tx:
                p.tick(now)
        if self.pending:
            due = [x for x in self.pending if x[0] <= now + 1e-12]
            if due:
                self.pending = [x for x in self.pending if x[0] > now + 1e-12]
                for t_rx, raw, t_tx in due:
                    ref = decode_frame(raw).pdu.gocb_ref
                    for s in self.subs.get(ref, []):
                        s.receive(raw, now)
                        self.delivery_log.append((ref, s.s.st_num, s.s.sq_num, t_tx, now))

    def close(self):
        if self.pcap:
            self.pcap.close()


# ----------------------------------------------------------------------------- IEDs
@dataclass
class LineSettings:
    z1_frac: float = 0.80
    z2_frac: float = 1.20
    t_z2: float = 0.30
    pott: bool = True
    i_sup_phase: float = 0.10  # loop current supervision [pu]
    i_sup_res: float = 0.10  # residual (3I0) supervision for ground loops [pu]
    n51_pickup: float = 0.20  # 51N pickup, 3I0 [pu]
    n51_curve: str = "SI"
    n51_tms: float = 0.30
    bf_delay: float = 0.150
    bf_idet: float = 0.10
    z1_count: int = 2  # consecutive samples for zone-1 security


class LineIED:
    def __init__(self, scheme: "Scheme", branch: str, bus: int, remote: int, z_line: complex,
                 settings: LineSettings):
        self.scheme = scheme
        self.branch, self.bus, self.remote = branch, bus, remote
        self.name = f"IED_{branch}_B{bus}"
        self.s = settings
        self.zr1 = settings.z1_frac * z_line
        self.zr2 = settings.z2_frac * z_line
        self.k0 = (Z0_OVER_Z1 * z_line - z_line) / (3 * z_line)
        self.z2_timer = DefiniteTimer(settings.t_z2)
        self.n51 = InverseTimeOC(settings.n51_pickup, settings.n51_curve, settings.n51_tms)
        self.bf = BreakerFailure50BF(settings.bf_idet, settings.bf_delay)
        self.z1_cnt = 0
        self.permissive_rx = False
        self.bf_rx: dict[str, tuple] = {}  # sender -> (stNum, event time) of the 50BF state acted on
        self.trip = False
        self.bf_op = False
        self.z2_pick = False
        self.pub: GoosePublisher | None = None
        self.apparent: list[tuple[float, complex]] = []

    @property
    def gocb(self) -> str:
        return f"{self.name}PROT/LLN0$GO$gcbTrip"

    def dataset(self) -> list:
        return [self.trip, Q_GOOD, self.z2_pick and self.s.pott, Q_GOOD, self.bf_op, Q_GOOD]

    def _issue_trip(self, t: float, why: str):
        if not self.trip:
            self.trip = True
            self.scheme.soe.log(t, self.name, "trip", why)
            self.scheme.breakers[(self.branch, self.bus)].trip(t, self.name + " " + why)
            self.bf.start(t)

    def zones(self, v: np.ndarray, i: np.ndarray, v1mem: complex) -> tuple[bool, bool, list]:
        """Stateless zone-1/zone-2 decision for phase voltages v, line currents i (pu phasors)."""
        loops = loop_quantities(v[0], v[1], v[2], i[0], i[1], i[2], self.k0)
        i_res = abs(i[0] + i[1] + i[2])
        z1 = z2 = False
        for k, (vl, il) in enumerate(loops):
            if abs(il) < self.s.i_sup_phase or (k < 3 and i_res < self.s.i_sup_res):
                continue
            pol = v1mem * POL_ROT[k]
            if mho_operates(self.zr2, vl, il, pol):
                z2 = True
                if mho_operates(self.zr1, vl, il, pol):
                    z1 = True
        return z1, z2, loops

    def process(self, t: float, v: np.ndarray, i: np.ndarray, v1mem: complex):
        sc = self.scheme
        z1, z2, loops = self.zones(v, i, v1mem)
        i_res = abs(i[0] + i[1] + i[2])
        # record AG / AB apparent impedance for plots
        vl, il = loops[0]
        if abs(il) > 1e-3:
            self.apparent.append((t, vl / il))
        if z2 != self.z2_pick:
            sc.soe.log(t, self.name, "Z2 pickup" if z2 else "Z2 dropout")
        self.z2_pick = z2
        self.z1_cnt = self.z1_cnt + 1 if z1 else 0
        if self.z1_cnt >= self.s.z1_count:
            self._issue_trip(t, "21 zone 1")
        if self.z2_timer.update(z2, t):
            self._issue_trip(t, "21 zone 2 (time-delayed)")
        if self.s.pott and z2 and self.permissive_rx:
            self._issue_trip(t, "21 POTT (zone 2 + permissive)")
        if self.n51.update(i_res, TS):
            self._issue_trip(t, "51N inverse-time")
        i_max = float(np.max(np.abs(i)))
        if self.trip and i_max >= self.s.bf_idet:
            self.bf.start(t)  # no effect while it runs; restarts it if current returns with the trip latched
        bf = self.bf.update(i_max, t)
        if bf != self.bf_op:
            self.bf_op = bf
            if bf:
                sc.soe.log(t, self.name, "50BF operate", "breaker failed to clear")
            else:
                sc.soe.log(t, self.name, "50BF reset", "current below detector")
        # reset trip latch once the breaker is open and current has gone
        brk = sc.breakers[(self.branch, self.bus)]
        if self.trip and not brk.closed and i_max < 0.02:
            self.trip = False
            sc.soe.log(t, self.name, "trip reset", "breaker open, no current")
        if self.pub is not None:
            if self.pub.update(t, self.dataset()):
                sc.soe.log(t, self.name, "GOOSE publish",
                           f"stNum={self.pub.st_num} Tr={self.trip} ProTx={self.z2_pick and self.s.pott} "
                           f"BF={self.bf_op}")

    # subscriber callbacks ------------------------------------------------------
    def on_remote(self, t: float, data: list, st: int, t_event: float | None = None):
        rx = bool(data[2])
        if rx != self.permissive_rx:
            self.scheme.soe.log(t, self.name, "GOOSE rx permissive", f"{rx} (stNum={st})")
        self.permissive_rx = rx
        if self._new_bf_state("remote end", data[4], st, t_event):
            self.scheme.soe.log(t, self.name, "GOOSE rx remote 50BF", f"stNum={st}")
            self._issue_trip(t, "direct transfer trip (remote 50BF)")

    def _new_bf_state(self, sender: str, on: bool, st: int, t_event: float | None) -> bool:
        """True for a 50BF state not acted on yet. The same state is reported again when lost messages resume.

        A restarted sender counts stNum from 1 again, so the event time is compared too, and a message
        with 50BF off clears the stored state.
        """
        if not on:
            self.bf_rx.pop(sender, None)
            return False
        new = self.bf_rx.get(sender) != (st, t_event)
        self.bf_rx[sender] = (st, t_event)
        return new

    def on_remote_timeout(self, t: float):
        self.scheme.soe.log(t, self.name, "GOOSE TAL expired")
        if self.permissive_rx:
            self.permissive_rx = False
            self.scheme.soe.log(t, self.name, "GOOSE rx permissive", "False (TAL expired)")

    def on_bus_neighbour(self, t: float, data: list, st: int, src: str, t_event: float | None = None):
        if self._new_bf_state(src, data[4], st, t_event):
            self.scheme.soe.log(t, self.name, "GOOSE rx bus 50BF", f"from {src} stNum={st}")
            self._issue_trip(t, f"50BF transfer from {src}")


class BusUVIED:
    def __init__(self, scheme: "Scheme", bus: int, pickup: float, delay: float):
        self.scheme, self.bus = scheme, bus
        self.name = f"IED_UV_B{bus}"
        self.el = Undervoltage27(pickup, delay)
        self.picked = False
        self.op = False

    def process(self, t: float, v: np.ndarray):
        vmin = float(np.min(np.abs(v)))
        pick, op = self.el.update(vmin, t)
        if pick != self.picked:
            self.scheme.soe.log(t, self.name, "27 pickup" if pick else "27 dropout", f"Vmin={vmin:.3f} pu")
        self.picked = pick
        if op and not self.op:
            self.op = True
            self.scheme.soe.log(t, self.name, "27 trip", "load shed")
            load = self.scheme.sim.case.load.get(self.bus, 0j) + self.scheme.sim.topo.load_scale.get(self.bus, 0j)
            self.scheme.sim.add_load(self.bus, -load)


# ----------------------------------------------------------------------------- scheme
class Scheme:
    def __init__(self, sim: Sim, settings: LineSettings | None = None, goose_delay: float = 0.003,
                 pcap_path: str | Path | None = None, uv: dict[int, tuple[float, float]] | None = None,
                 stuck: set[tuple[str, int]] | None = None, lines: list[str] | None = None,
                 goose: bool = True):
        self.sim = sim
        self.soe = SOE()
        self.settings = settings or LineSettings()
        self.breakers: dict[tuple[str, int], Breaker] = {}
        self.ieds: list[LineIED] = []
        case = sim.case
        stuck = stuck or set()
        for br in case.branches:
            if br.kind != "line" or (lines is not None and br.name not in lines):
                continue
            z = complex(br.r, br.x)
            for bus, rem in ((br.f, br.t), (br.t, br.f)):
                self.breakers[(br.name, bus)] = Breaker(sim, self.soe, br.name, bus, stuck=(br.name, bus) in stuck)
                self.ieds.append(LineIED(self, br.name, bus, rem, z, self.settings))
        self.uv_ieds = [BusUVIED(self, b, p, d) for b, (p, d) in (uv or {}).items()]
        self.v_buses = sorted({i.bus for i in self.ieds} | {u.bus for u in self.uv_ieds})
        nv = 3 * len(self.v_buses)
        self.n_ch = nv + 3 * len(self.ieds)
        self.dft = DftEstimator(self.n_ch, SAMPLES_PER_CYCLE)
        self.v1mem = {b: 0j for b in self.v_buses}
        self.mem_tau = 0.10
        self._map_net = None
        self.goose = GooseNet(sim, self.soe, goose_delay, pcap_path) if goose else None
        if self.goose:
            self._wire_goose()
        self.started = False
        self.phasor_log: list[tuple[float, np.ndarray]] = []
        sim.sample_hooks.append(self.on_sample)

    def _wire_goose(self):
        by_key = {(i.branch, i.bus): i for i in self.ieds}
        for k, ied in enumerate(self.ieds):
            cfg = GooseConfig(gocb_ref=ied.gocb, dat_set=f"{ied.name}PROT/LLN0$dsTrip", go_id=ied.name,
                              appid=0x3000 + k, src_mac=bytes([0x02, 0, 0, 0, 0, k + 1]))
            ied.pub = self.goose.publisher(cfg, ied.dataset())
        for ied in self.ieds:
            rem = by_key.get((ied.branch, ied.remote))
            if rem is not None:
                sub = GooseSubscriber(rem.gocb, None, ied.on_remote_timeout)
                sub.on_change = lambda t, d, st, me=ied, s=sub.s: me.on_remote(t, d, st, s.t_event)
                self.goose.subscribe(sub)
            for other in self.ieds:
                if other is not ied and other.bus == ied.bus:
                    sub = GooseSubscriber(other.gocb, None)
                    sub.on_change = lambda t, d, st, me=ied, src=other.name, s=sub.s: me.on_bus_neighbour(
                        t, d, st, src, s.t_event)
                    self.goose.subscribe(sub)

    # ------------------------------------------------------------------------
    def _terminal_sections(self, net: Network):
        out = []
        for ied in self.ieds:
            node = ied.bus - 1
            sec = None
            for s in net.sections:
                if s.branch == ied.branch and s.a != s.b and (s.a == node or s.b == node):
                    sec = s
                    break
            out.append(sec)
        return out

    def phasors(self, snap: Snapshot) -> np.ndarray:
        net = snap.net
        if self._map_net is not net:
            self._secs = self._terminal_sections(net)
            self._map_net = net
        V1, V2, V0 = snap.V1, snap.V2, snap.V0
        out = np.zeros(self.n_ch, complex)
        k = 0
        for b in self.v_buses:
            n = b - 1
            v1 = V1[n]
            v2 = V2[n] if V2 is not None else 0j
            v0 = V0[n] if V0 is not None else 0j
            out[k:k + 3] = (v0 + v1 + v2, v0 + A * A * v1 + A * v2, v0 + A * v1 + A * A * v2)
            k += 3
        for ied, sec in zip(self.ieds, self._secs):
            if sec is None:
                k += 3
                continue
            n = ied.bus - 1
            i1 = net.section_current(sec, V1, n, 1)
            i2 = net.section_current(sec, V2, n, 1) if V2 is not None else 0j
            i0 = net.section_current(sec, V0, n, 0) if V0 is not None else 0j
            out[k:k + 3] = (i0 + i1 + i2, i0 + A * A * i1 + A * i2, i0 + A * i1 + A * A * i2)
            k += 3
        return out

    def on_sample(self, snap: Snapshot):
        ph = self.phasors(snap)
        if not self.started:
            self.dft.prefill(ph)
            for j, b in enumerate(self.v_buses):
                self.v1mem[b] = ph[3 * j]
            self.started = True
        est = self.dft.push(synth(ph, self.dft.k, SAMPLES_PER_CYCLE))
        t = snap.t
        if self.goose:  # before the relays run, so none acts on an expired message
            for subs in self.goose.subs.values():
                for s in subs:
                    s.supervise(t)
        self.phasor_log.append((t, est))
        vb = {}
        for j, b in enumerate(self.v_buses):
            va, vb_, vc = est[3 * j:3 * j + 3]
            vb[b] = est[3 * j:3 * j + 3]
            v1 = (va + A * vb_ + A * A * vc) / 3
            self.v1mem[b] += (v1 - self.v1mem[b]) * (TS / self.mem_tau)
        base = 3 * len(self.v_buses)
        for k, ied in enumerate(self.ieds):
            ied.process(t, vb[ied.bus], est[base + 3 * k: base + 3 * k + 3], self.v1mem[ied.bus])
        for u in self.uv_ieds:
            u.process(t, vb[u.bus])

    def ied(self, branch: str, bus: int) -> LineIED:
        for i in self.ieds:
            if i.branch == branch and i.bus == bus:
                return i
        raise KeyError((branch, bus))
