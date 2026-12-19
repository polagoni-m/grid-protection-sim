import pytest

from gridprot.comms.goose.codec import (
    GooseFrame,
    GoosePdu,
    Quality,
    ber_int,
    ber_len,
    decode_frame,
    encode_frame,
    goose_mac,
    parse_tlv,
)
from gridprot.comms.goose.pcap import PcapWriter, read_pcap
from gridprot.comms.goose.publisher import GooseConfig, GoosePublisher, GooseSubscriber

DATA = [True, Quality(0), False, Quality(0x0040), 1.25, -7, 300]


def frame(**kw):
    p = GoosePdu("IED_L57_B5PROT/LLN0$GO$gcbTrip", 4, "IED_L57_B5PROT/LLN0$dsTrip", "IED_L57_B5", 12.5,
                 kw.get("st", 3), kw.get("sq", 0), data=list(DATA))
    return GooseFrame(goose_mac(0x3004), bytes.fromhex("020000000005"), 0x3004, p, vlan_prio=kw.get("prio", 4))


@pytest.mark.parametrize("n,enc", [(0, b"\x00"), (127, b"\x7f"), (128, b"\x81\x80"), (255, b"\x81\xff"),
                                   (256, b"\x82\x01\x00"), (65535, b"\x82\xff\xff")])
def test_ber_length_forms(n, enc):
    assert ber_len(n) == enc


@pytest.mark.parametrize("v,enc", [(0, b"\x00"), (127, b"\x7f"), (128, b"\x00\x80"), (-1, b"\xff"),
                                   (-129, b"\xff\x7f"), (65535, b"\x00\xff\xff")])
def test_ber_integer_twos_complement(v, enc):
    assert ber_int(v) == enc


def test_long_form_length_parses():
    buf = b"\x30\x82\x01\x00" + bytes(256)
    tag, s, e = parse_tlv(buf, 0)
    assert (tag, s, e) == (0x30, 4, 260)


@pytest.mark.parametrize("prio", [4, None])
@pytest.mark.parametrize("st,sq", [(1, 0), (200, 70000), (2**31, 2**32 - 1)])
def test_frame_round_trip(prio, st, sq):
    f = frame(st=st, sq=sq, prio=prio)
    raw = encode_frame(f)
    g = decode_frame(raw)
    assert g.pdu.st_num == st and g.pdu.sq_num == sq
    assert g.pdu.data[:4] == DATA[:4] and g.pdu.data[5:] == DATA[5:]
    assert g.pdu.data[4] == pytest.approx(1.25)
    assert g.appid == 0x3004 and g.vlan_prio == prio
    assert raw[12:14] == (b"\x81\x00" if prio is not None else b"\x88\xb8")


def test_length_field_and_mac():
    raw = encode_frame(frame())
    off = 18  # 12 MAC + 4 VLAN + 2 EtherType
    length = int.from_bytes(raw[off + 2:off + 4], "big")
    assert length == len(raw) - off
    assert goose_mac(0x3004) == bytes.fromhex("010ccd010004")


def test_rejects_non_goose_ethertype():
    raw = bytearray(encode_frame(frame(prio=None)))
    raw[12:14] = b"\x08\x00"
    with pytest.raises(ValueError):
        decode_frame(bytes(raw))


def test_retransmission_schedule_and_tal():
    sent = []
    cfg = GooseConfig("G", "DS", "ID", 0x3000, bytes(6), t1=0.002, t0=1.0)
    pub = GoosePublisher(cfg, [False], lambda raw, now: sent.append((now, decode_frame(raw).pdu)))
    pub.start(0.0)
    pub.update(0.5, [True])
    t = 0.5
    while t < 3.0:
        t = round(t + 0.0001, 6)
        pub.tick(t)
    after = [(now, p) for now, p in sent if p.st_num == 2]
    gaps = [round((b[0] - a[0]) * 1000, 1) for a, b in zip(after, after[1:])]
    assert gaps[:10] == [2.0, 4.0, 8.0, 16.0, 32.0, 64.0, 128.0, 256.0, 512.0, 1000.0]
    assert [p.sq_num for _, p in after[:4]] == [0, 1, 2, 3]
    assert [p.tal_ms for _, p in after[:3]] == [4, 8, 16]


def test_subscriber_new_state_and_tal_expiry():
    changes, timeouts = [], []
    sub = GooseSubscriber("G", lambda t, d, st: changes.append((t, d, st)), lambda t: timeouts.append(t))
    cfg = GooseConfig("G", "DS", "ID", 0x3000, bytes(6))
    pub = GoosePublisher(cfg, [False], lambda raw, now: sub.receive(raw, now))
    pub.start(0.0)
    pub.update(1.0, [True])
    pub.tick(1.002)  # retransmission: same stNum, no new change
    assert [c[2] for c in changes] == [1, 2]
    sub.supervise(1.002 + 0.0079)
    assert not timeouts
    sub.supervise(1.002 + 0.0081)  # TAL of that frame = 8 ms
    assert timeouts


def test_pcap_round_trip(tmp_path):
    raws = [encode_frame(frame(sq=k)) for k in range(3)]
    with PcapWriter(tmp_path / "x.pcap") as w:
        for k, r in enumerate(raws):
            w.write(0.1 * k + 1.000001, r)
    back = read_pcap(tmp_path / "x.pcap")
    assert [r for _, r in back] == raws
    assert back[1][0] == pytest.approx(1.100001, abs=1e-6)


def test_libiec61850_parses_our_frames():
    pytest.importorskip("pyiec61850")
    from gridprot.comms.goose.libiec_check import libiec_decode

    for prio in (4, None):
        f = frame(st=77, sq=1234, prio=prio)
        got = libiec_decode(encode_frame(f), f.pdu.gocb_ref)
        assert got is not None and got["parse_error"] == 0 and got["valid"]
        assert (got["stNum"], got["sqNum"], got["tal_ms"], got["confRev"]) == (77, 1234, 4, 1)
        assert got["data"][0] is True and got["data"][2] is False
        assert got["data"][1] == ("bits", 13, 0)
        assert got["data"][4] == pytest.approx(1.25)
        assert got["data"][5:] == [-7, 300]
        assert got["t_ms"] == 12500
    assert libiec_decode(encode_frame(frame()), "OTHER/LLN0$GO$x") is None


def test_committed_goose_results(results):
    d = results("goose_live.json")
    lib = d["libiec61850_check"]
    assert lib["frames"] > 100 and lib["frames_agree"] == lib["frames"]
    for s in d["per_subscriber"].values():
        assert s["frames_lost"] == 0 and s["state_changes_decoded"] == d["events"]
