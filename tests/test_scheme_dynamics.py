"""Dynamic regression tests that re-run short simulations instead of reading committed results:
POTT vs step-distance timing, the GOOSE transfer delay, breaker-failure timing and the STATCOM
steady state (droop law, PLL alignment)."""

import importlib
from pathlib import Path

import numpy as np
import pytest

from gridprot.comms.goose.codec import decode_frame
from gridprot.comms.goose.pcap import read_pcap
from gridprot.comms.goose.publisher import GoosePublisher
from gridprot.power import statcom as st
from gridprot.power.network import Fault
from gridprot.power.simulator import Sim
from gridprot.protection.scheme import Q_GOOD, LineSettings, Scheme
from gridprot.study import run_case

ROOT = Path(__file__).resolve().parents[1]
T_F = 0.1
F90 = Fault("slg", branch="L57", m=0.9)  # zone 2 for the bus-5 relay, zone 1 for the bus-7 relay


def _trip(soe, ied):
    row = next(r for r in soe.rows if r[1] == ied and r[2] == "trip")
    return row[0] - T_F, row[3]


def test_pott_trips_on_permissive_after_goose_delay():
    run = run_case(0.12, statcom=False, fault=F90, t_fault=T_F)
    soe = run.scheme.soe
    t5, why5 = _trip(soe, "IED_L57_B5")
    t7, why7 = _trip(soe, "IED_L57_B7")
    assert "zone 1" in why7 and "POTT" in why5
    assert t5 == pytest.approx(0.01354, abs=2e-4)
    # permissive keyed by the bus-7 relay arrives exactly one GOOSE transfer delay (3 ms) later
    t_tx = next(r[0] for r in soe.rows if r[1] == "IED_L57_B7" and r[2] == "GOOSE publish" and "ProTx=True" in r[3])
    t_rx = next(r[0] for r in soe.rows if r[1] == "IED_L57_B5" and r[2] == "GOOSE rx permissive" and r[3].startswith("True"))
    assert t_rx - t_tx == pytest.approx(0.003, abs=1e-4)
    assert t5 + T_F >= t_rx - 1e-9  # the POTT trip never precedes the permissive
    assert {r[1] for r in soe.rows if r[2] == "trip"} == {"IED_L57_B5", "IED_L57_B7"}


def test_without_pott_bus5_waits_for_zone2_timer():
    run = run_case(0.45, statcom=False, fault=F90, t_fault=T_F, settings=LineSettings(pott=False))
    t5, why5 = _trip(run.scheme.soe, "IED_L57_B5")
    assert "zone 2" in why5
    assert t5 == pytest.approx(0.01354 + 0.300, abs=2e-4)


def test_breaker_failure_timer_and_goose_transfer():
    run = run_case(0.33, statcom=False, fault=Fault("slg", branch="L78", m=0.9), t_fault=T_F, stuck={("L78", 8)})
    soe = run.scheme.soe
    t_trip = soe.first("IED_L78_B8", "trip")
    t_bf = soe.first("IED_L78_B8", "50BF operate")
    t_rx = soe.first("IED_L89_B8", "GOOSE rx bus 50BF")
    assert t_bf - t_trip == pytest.approx(0.150, abs=2e-4)
    assert t_rx - t_bf == pytest.approx(0.003, abs=1e-4)
    assert soe.first("52_L89_B8", "open") - t_rx == pytest.approx(0.050, abs=1e-6)
    assert soe.first("52_L78_B8", "open") is None


def _permissive_then_silence(t_tx, t_back=None):
    """The bus-7 relay sends one permissive frame at t_tx (TAL 4 ms) and then goes silent until t_back."""
    sim = Sim()
    sch = Scheme(sim)
    ied7, net = sch.ied("L57", 7), sch.goose
    pub = ied7.pub

    def cut():
        pub.update(sim.t, [False, Q_GOOD, True, Q_GOOD, False, Q_GOOD])
        ied7.pub = None
        net.pubs.remove(pub)

    sim.schedule(t_tx, cut)
    if t_back is not None:
        sim.schedule(t_back, lambda: net.pubs.append(pub))  # retransmissions of the same state resume
    return sim, sch


def test_permissive_is_released_when_goose_validity_expires():
    sim, sch = _permissive_then_silence(0.05)
    ied5 = sch.ied("L57", 5)
    sim.run(0.0565)  # received at 53 ms, valid for timeAllowedToLive = 4 ms
    assert ied5.permissive_rx
    sim.run(0.0585)  # first relay sample after 57 ms
    assert not ied5.permissive_rx
    rows = [(r[2], r[3]) for r in sch.soe.rows if r[1] == "IED_L57_B5"]
    assert rows == [("GOOSE rx permissive", "True (stNum=2)"), ("GOOSE TAL expired", ""),
                    ("GOOSE rx permissive", "False (TAL expired)")]


def test_committed_s05_files_are_what_the_scenario_produces(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scenarios"))
    common, s05 = importlib.import_module("common"), importlib.import_module("s05_breaker_failure")
    monkeypatch.setattr(common, "RES", tmp_path)
    monkeypatch.setattr(s05, "RES", tmp_path)
    s05.main()
    names = ["breaker_failure.json", "s05_bf_goose.pcap", "s05_soe_breaker_failure.csv"]
    assert sorted(p.name for p in tmp_path.iterdir()) == names
    for name in names:
        assert (tmp_path / name).read_bytes() == (ROOT / "results" / name).read_bytes(), name


def test_validity_is_checked_before_the_relays_act():
    sim, sch = _permissive_then_silence(0.05)
    ied5 = sch.ied("L57", 5)
    seen, process = [], ied5.process

    def recording_process(t, *args):
        seen.append((t, ied5.permissive_rx))
        process(t, *args)

    ied5.process = recording_process
    sim.run(0.062)
    t_rx = [d[4] for d in sch.goose.delivery_log if d[0] == sch.ied("L57", 7).gocb][-1]
    in_time = [rx for t, rx in seen if t_rx <= t <= t_rx + 0.004]
    expired = [rx for t, rx in seen if t > t_rx + 0.004]
    assert len(in_time) >= 3 and all(in_time)
    assert len(expired) >= 3 and not any(expired)  # from the first sample after expiry


def test_no_pott_trip_on_an_expired_permissive():
    sim, sch = _permissive_then_silence(0.05)
    sim.schedule(T_F, lambda: sim.apply_fault(F90))
    sim.run(0.45)
    t5, why5 = _trip(sch.soe, "IED_L57_B5")
    assert "zone 2" in why5 and "POTT" not in why5
    assert t5 == pytest.approx(0.01354 + 0.300, abs=2e-4)


def test_permissive_returns_when_goose_messages_resume():
    sim, sch = _permissive_then_silence(0.05, t_back=0.07)
    ied5 = sch.ied("L57", 5)
    sim.run(0.069)
    assert not ied5.permissive_rx
    sim.run(0.0745)  # next frame at 70 ms, received at 73 ms with the same stNum
    assert ied5.permissive_rx


def test_breaker_failure_flag_resets_when_the_fault_current_has_gone(tmp_path):
    pcap = tmp_path / "bf.pcap"
    run = run_case(0.4, statcom=False, fault=Fault("slg", branch="L78", m=0.9), t_fault=T_F, stuck={("L78", 8)},
                   pcap=pcap)
    soe, ied = run.scheme.soe, run.scheme.ied("L78", 8)
    t_open = soe.first("52_L89_B8", "open")
    t_reset = soe.first("IED_L78_B8", "50BF reset")
    assert t_reset is not None and not ied.bf_op
    assert 0 < t_reset - t_open < 0.020  # one DFT cycle after the last infeed is interrupted
    sent = [(t, decode_frame(raw).pdu) for t, raw in read_pcap(pcap)]
    bf = [(t, p.data[4]) for t, p in sent if p.go_id == "IED_L78_B8"]
    assert any(v for t, v in bf if t < t_reset - 1e-5) and not any(v for t, v in bf if t >= t_reset - 1e-5)
    # the reset state is published once and does not trip the neighbours again
    assert not [r for r in soe.rows if r[0] > t_reset and r[2] == "trip"]


def test_breaker_failure_timer_restarts_when_current_returns_with_the_trip_latched():
    """Stuck breaker, fault current on at 0.10 s, off at 0.20 s (before 50BF operates), on again at 0.25 s."""
    sim = Sim()
    sch = Scheme(sim, stuck={("L78", 8)})
    fault = Fault("slg", branch="L78", m=0.9)
    sim.schedule(T_F, lambda: sim.apply_fault(fault))
    sim.schedule(0.20, sim.clear_fault)
    sim.schedule(0.25, lambda: sim.apply_fault(fault))
    sim.run(0.50)
    soe = sch.soe
    # one trip that stays latched, because the breaker never opens
    assert [r[2] for r in soe.rows if r[1] == "IED_L78_B8" and r[2] in ("trip", "trip reset")] == ["trip"]
    t_bf = [r[0] for r in soe.rows if r[1] == "IED_L78_B8" and r[2] == "50BF operate"]
    # the full delay runs again from the return of the current, which the DFT sees within one cycle
    assert len(t_bf) == 1 and 0.25 + 0.150 <= t_bf[0] < 0.25 + 0.150 + 1 / 60
    assert soe.first("52_L89_B8", "open") == pytest.approx(t_bf[0] + 0.003 + 0.050, abs=2e-4)


def test_a_repeated_50bf_state_does_not_trip_again_after_lost_messages():
    """The stuck-breaker relay goes silent with its 50BF flag on and resumes with the same state number."""
    sim = Sim()
    sch = Scheme(sim, stuck={("L57", 7)})
    pub, net = sch.ied("L57", 7).pub, sch.goose
    sim.schedule(T_F, lambda: sim.apply_fault(Fault("ll", branch="L57", m=0.5)))
    sim.schedule(0.268, lambda: net.pubs.remove(pub))
    sim.schedule(0.35, lambda: net.pubs.append(pub))
    sim.run(0.36)
    assert pub.values[4] and net.delivery_log[-1][0] == pub.cfg.gocb_ref  # same state, received again
    for name, trips in (("IED_L57_B5", 2), ("IED_L78_B7", 1)):  # L57_B5 tripped for the fault first
        assert [r[2] for r in sch.soe.rows if r[1] == name].count("trip") == trips, name


def _bf_message(ied, how, src, st_num, on=True):
    data = [on, Q_GOOD, False, Q_GOOD, on, Q_GOOD]
    if how == "remote":
        ied.on_remote(0.0, data, st_num)
    else:
        ied.on_bus_neighbour(0.0, data, st_num, src)


@pytest.mark.parametrize("how", ["remote", "bus"])
@pytest.mark.parametrize("off_received", [True, False])
def test_a_second_50bf_with_a_new_state_number_trips(how, off_received):
    ied = Scheme(Sim()).ied("L78", 7)
    trips = []
    for st_num, on in ((4, True), (4, True), (5, False), (6, True)):
        if on or off_received:
            ied.trip = False
            _bf_message(ied, how, "IED_L57_B7", st_num, on)
            trips.append((st_num, ied.trip))
    assert [x for x in trips if x[0] != 5] == [(4, True), (4, False), (6, True)]


@pytest.mark.parametrize("how", ["remote", "bus"])
def test_a_50bf_off_message_clears_the_stored_state(how):
    ied = Scheme(Sim()).ied("L78", 7)
    trips = []
    for st_num, on in ((2, True), (3, False), (1, False), (2, True)):  # no event time: the number alone
        ied.trip = False
        _bf_message(ied, how, "IED_L57_B7", st_num, on)
        trips.append(ied.trip)
    assert trips == [True, False, False, True]


def _bf_link(how):
    """The bus-7 relay of L78 and its real subscription to the sender's GOOSE messages."""
    sch = Scheme(Sim())
    me, sender = sch.ied("L78", 7), sch.ied("L78", 8) if how == "remote" else sch.ied("L57", 7)
    subs = {id(s): s for s in sch.goose.subs[sender.gocb]}
    for key, s in list(subs.items()):  # keep the subscription that reaches this relay
        me.trip = False
        s.on_change(0.0, [True, Q_GOOD, False, Q_GOOD, True, Q_GOOD], 999)
        if not me.trip:
            del subs[key]
        s.on_change(0.0, [False, Q_GOOD, False, Q_GOOD, False, Q_GOOD], 1000)
    (link,) = subs.values()
    return me, link, sender.pub.cfg


@pytest.mark.parametrize("how", ["remote", "bus"])
@pytest.mark.parametrize("lost", [(), ("off", "restart")], ids=["all received", "off and restart lost"])
def test_a_second_50bf_with_the_same_state_number_after_a_sender_restart_trips(how, lost):
    me, link, cfg = _bf_link(how)
    frames = []

    def values(on):
        return [on, Q_GOOD, False, Q_GOOD, on, Q_GOOD]

    def deliver(step, t):
        me.trip = False
        if step not in lost:
            link.supervise(t)
            link.receive(frames[-1], t)
        return me.trip

    def new_publisher(t):
        pub = GoosePublisher(cfg, values(False), lambda raw, now: frames.append(raw))
        pub.start(t)
        return pub

    pub = new_publisher(1.0)
    deliver("start", 1.0)
    pub.update(2.0, values(True))
    assert pub.st_num == 2 and deliver("on", 2.0)
    pub.tick(2.002)
    assert not deliver("repeat", 2.002)
    pub.tick(2.006)
    assert not deliver("repeat after silence", 2.5)  # the same event: validity had expired
    pub.update(3.0, values(False))
    assert not deliver("off", 3.0)
    pub = new_publisher(10.0)
    assert not deliver("restart", 10.0)
    pub.update(11.0, values(True))
    assert pub.st_num == 2 and deliver("on again", 11.0)


def test_50bf_state_numbers_are_kept_per_sender():
    ied = Scheme(Sim()).ied("L78", 7)
    for how, src in (("remote", None), ("bus", "IED_L57_B7"), ("bus", "IED_OTHER_B7")):
        ied.trip = False
        _bf_message(ied, how, src, 4)
        assert ied.trip, (how, src)


def test_statcom_steady_state_droop_and_pll_alignment():
    run = run_case(0.8, statcom=True, load_step=(5, 0.6 + 0.4j), t_load=T_F, protection=False)
    sim, tr = run.sim, run.tr
    iq, vm = tr["st_iq"][-1], tr["st_vm"][-1]
    assert iq > 0.05  # capacitive support for the voltage dip
    # integral AC-voltage control with droop: v_ref - |V| - droop * iq -> 0
    assert sim.v_ref_sc - vm - sim.sc.droop * iq == pytest.approx(0.0, abs=2e-3)
    # the PLL angle follows the PCC voltage angle (which moved with the load step)
    V, _, _ = sim._f(sim.x_m, sim.x_sc, np.zeros_like(sim.x_m), np.zeros_like(sim.x_sc))
    err = (sim.x_sc[st.TH] - np.angle(V[4]) + np.pi) % (2 * np.pi) - np.pi
    assert abs(np.degrees(err)) < 0.5
