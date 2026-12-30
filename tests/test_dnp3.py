import socket
import struct
import threading

import pytest

from gridprot.comms.dnp3 import codec as c
from gridprot.comms.dnp3.stack import AnalogConfig, Master, Outstation


def test_crc_catalogue_check_value():
    # CRC-16/DNP check value for ASCII "123456789"
    assert c.crc_dnp(b"123456789") == 0xEA82


def test_known_link_header():
    # widely published DNP3 example header: 05 64 05 C0 01 00 00 04 E9 21
    assert c.link_encode(0xC0, 1, 0x0400) == bytes.fromhex("056405c001000004e921")


@pytest.mark.parametrize("n", [0, 1, 15, 16, 17, 32, 250])
def test_link_round_trip_block_crcs(n):
    data = bytes((7 * k) & 0xFF for k in range(n))
    raw = c.link_encode(0xC4, 10, 1, data)
    assert len(raw) == 10 + n + 2 * ((n + 15) // 16)
    fr = c.link_decode(raw)
    assert (fr.ctrl, fr.dest, fr.src, fr.data) == (0xC4, 10, 1, data)


def test_every_single_bit_error_is_detected():
    raw = c.link_encode(0xC4, 10, 1, bytes(range(40)))
    for byte in range(len(raw)):
        if byte < 3:
            continue  # start octets / length change the framing itself
        for bit in range(8):
            bad = bytearray(raw)
            bad[byte] ^= 1 << bit
            with pytest.raises(c.LinkError):
                c.link_decode(bytes(bad))


def test_stream_reader_handles_fragments_and_garbage():
    a = c.link_encode(0xC4, 10, 1, b"hello world, dnp3")
    b = c.link_encode(0x44, 1, 10, bytes(100))
    stream = b"\x00\xff" + a + b
    rd = c.LinkReader()
    got = []
    for k in range(0, len(stream), 7):
        got += rd.feed(stream[k:k + 7])
    assert [g.data for g in got] == [b"hello world, dnp3", bytes(100)]


def test_transport_segmentation_and_reassembly():
    apdu = bytes(range(256)) * 3
    segs = c.transport_segments(apdu, 62)
    assert len(segs) == 4
    assert segs[0][0][0] & 0x40 and not segs[0][0][0] & 0x80
    assert segs[-1][0][0] & 0x80
    assert [s[0][0] & 0x3F for s in segs] == [62, 63, 0, 1]  # sequence wraps at 64
    rx = c.TransportRx()
    out = [rx.feed(s) for s, _ in segs]
    assert out[:-1] == [None] * 3 and out[-1] == apdu


def test_transport_drops_out_of_sequence():
    segs = c.transport_segments(bytes(600), 0)
    rx = c.TransportRx()
    rx.feed(segs[0][0])
    assert rx.feed(segs[2][0]) is None  # skipped one segment
    assert rx.feed(segs[1][0]) is None


def test_class_read_bytes():
    assert c.class_read(3, (1, 2, 3, 0)) == bytes([0xC3, 0x01, 60, 2, 6, 60, 3, 6, 60, 4, 6, 60, 1, 6])


def test_outstation_events_confirm_and_restart():
    os_ = Outstation(10, 3, [AnalogConfig(0.01, 2), AnalogConfig(0.05, 3)])
    os_.update_binary(1, True, 1000)
    os_.update_analog(0, 0.005, 1001)  # inside deadband: no event
    os_.update_analog(0, 0.02, 1002)
    os_.update_analog(1, 0.2, 1003)
    rsp = c.parse_response(os_.handle_apdu(c.class_read(0, (1, 2, 3, 0))))
    assert rsp.iin1 & c.IIN1_CLASS1 and rsp.iin1 & c.IIN1_CLASS2 and rsp.iin1 & c.IIN1_CLASS3
    assert rsp.iin1 & c.IIN1_DEVICE_RESTART
    assert rsp.ac["con"]
    ev = sorted((e.kind, e.index, round(float(e.value), 4), e.t_ms) for e in rsp.events)
    assert ev == [("ai", 0, 0.02, 1002), ("ai", 1, 0.2, 1003), ("bi", 1, 1.0, 1000)]
    assert rsp.static_bi[1] == (True, c.FLAG_ONLINE)
    assert rsp.static_ai[0][0] == pytest.approx(0.02)
    # without the application confirm the events stay buffered
    again = c.parse_response(os_.handle_apdu(c.class_read(1, (1,))))
    assert len(again.events) == 1
    os_.handle_apdu(c.confirm(1))
    empty = c.parse_response(os_.handle_apdu(c.class_read(2, (1, 2, 3))))
    assert len(empty.events) == 2  # class 2/3 events were not confirmed yet (seq 0 response)
    os_.handle_apdu(c.confirm(2))
    done = c.parse_response(os_.handle_apdu(c.class_read(3, (1, 2, 3))))
    assert done.events == [] and not done.iin1 & 0x0E
    os_.handle_apdu(c.clear_restart(4))
    assert not c.parse_response(os_.handle_apdu(c.class_read(5, (0,)))).iin1 & c.IIN1_DEVICE_RESTART


def _events(os_, seq, classes=(1, 2, 3)):
    return [(e.index, e.value) for e in c.parse_response(os_.handle_apdu(c.class_read(seq, classes))).events]


def test_confirm_removes_events_by_identity():
    os_ = Outstation(10, 1, [])
    os_.update_binary(0, True, 5)
    assert _events(os_, 1) == [(0, True)]
    os_.update_binary(0, False, 5)
    os_.update_binary(0, True, 5)  # equal in every field to the event sent above
    os_.handle_apdu(c.confirm(1))
    assert _events(os_, 2) == [(0, False), (0, True)]


def test_one_confirm_after_a_repeated_poll_keeps_the_newer_event():
    os_ = Outstation(10, 2, [])
    os_.update_binary(0, True, 5)
    assert _events(os_, 1) == [(0, True)]  # the client reads this answer
    os_.update_binary(1, True, 6)
    again = _events(os_, 1)  # it never reads this one, which carries the same sequence number
    os_.handle_apdu(c.confirm(1))
    assert _events(os_, 2) == [(1, True)]
    assert again == [(0, True), (1, True)]


def test_repeated_sequence_number_with_other_classes_deletes_what_both_answers_held():
    os_ = Outstation(10, 1, [AnalogConfig(0.01, 2)])
    os_.update_binary(0, True, 5)
    os_.update_analog(0, 1.0, 6)
    assert _events(os_, 1, (1, 2)) == [(0, True), (0, 1.0)]
    assert _events(os_, 1, (2,)) == [(0, 1.0)]
    os_.handle_apdu(c.confirm(1))
    assert _events(os_, 2) == [(0, True)]


def test_confirm_after_the_sequence_number_has_wrapped():
    os_ = Outstation(10, 2, [])
    os_.update_binary(0, True, 5)
    for k in range(16):  # polls sent ahead, none confirmed yet
        assert _events(os_, (1 + k) & 0x0F) == [(0, True)]
    os_.update_binary(1, True, 6)
    _events(os_, 1)
    os_.handle_apdu(c.confirm(1))  # may belong to the very first answer
    assert _events(os_, 2) == [(1, True)]


def test_second_confirm_of_a_repeated_poll_does_not_reach_a_later_answer():
    os_ = Outstation(10, 2, [])
    os_.update_binary(0, True, 5)
    _events(os_, 1)
    _events(os_, 1)
    os_.handle_apdu(c.confirm(1))
    os_.update_binary(1, True, 6)
    assert _events(os_, 1) == [(1, True)]
    os_.handle_apdu(c.confirm(1))  # for the second answer, which did not hold the new event
    assert _events(os_, 1) == [(1, True)]
    os_.handle_apdu(c.confirm(1))
    assert _events(os_, 1) == []


def test_unsupported_function_sets_iin2():
    os_ = Outstation(10, 1, [])
    rsp = c.parse_response(os_.handle_apdu(bytes([0xC0, 0x0D])))  # cold restart: not supported
    assert rsp.iin2 & c.IIN2_NO_FUNC_CODE_SUPPORT


# ----------------------------------------------------------------------------- bad frames
def _flip(raw: bytes, pos: int, mask: int = 0x01) -> bytes:
    return raw[:pos] + bytes([raw[pos] ^ mask]) + raw[pos + 1:]


def _request(apdu: bytes) -> bytes:
    return c.link_encode(c.DIR | c.PRM | c.FC_UNCONFIRMED_USER_DATA, 10, 1, b"\xc0" + apdu)


POLL = _request(c.class_read(0, (1, 2, 3)))
BAD_FRAMES = {
    "data CRC": _flip(POLL, 14),
    "header CRC": _flip(POLL, 4),
    "LEN too long": _flip(POLL, 2, 0xF0),
    "LEN below 5": _flip(POLL, 2, POLL[2] ^ 0x02),
    "no user data": c.link_encode(c.DIR | c.PRM | c.FC_UNCONFIRMED_USER_DATA, 10, 1),
    "empty APDU": _request(b""),
    "truncated object header": _request(bytes([0xC0, c.FC_READ, 60, 2])),
    "unsupported qualifier": _request(bytes([0xC0, c.FC_READ, 60, 2, 0x5B])),
    "unknown class variation": _request(bytes([0xC0, c.FC_READ, 60, 9, 0x06])),
    "write without range": _request(bytes([0xC0, c.FC_WRITE, 80, 1, 0x06])),
    "write without value": _request(bytes([0xC0, c.FC_WRITE, 80, 1, 0x00, 7, 7])),
    "reversed range": _request(bytes([0xC0, c.FC_WRITE, 80, 1, 0x00, 48, 0])),
}


@pytest.mark.parametrize("name", ["data CRC", "header CRC", "LEN too long", "LEN below 5"])
def test_stream_reader_drops_a_corrupted_frame_and_resynchronises(name):
    good = c.link_encode(0xC4, 10, 1, b"next frame")
    rd = c.LinkReader()
    got = rd.feed(BAD_FRAMES[name] + good)
    assert [g.data for g in got] == [b"next frame"]
    assert [g.data for g in rd.feed(good)] == [b"next frame"]


@pytest.fixture
def served():
    """An outstation with one queued event, served in a thread on a free loopback port."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    os_ = Outstation(10, 2, [AnalogConfig(0.01, 2)])
    os_.update_binary(1, True, 1000)
    stop = threading.Event()
    th = threading.Thread(target=os_.serve, args=(port, stop), daemon=True)
    th.start()
    th.request_stop = stop.set
    yield os_, port, th
    stop.set()
    th.join(5)
    assert not th.is_alive()


@pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")
@pytest.mark.parametrize("name", BAD_FRAMES)
def test_server_drops_a_bad_frame_and_keeps_serving(served, name):
    os_, port, th = served
    m = Master(1, 10)
    m.connect(port)
    m.sock.sendall(BAD_FRAMES[name])
    rsp = m.event_poll()  # same session
    assert [(e.kind, e.index, e.value) for e in rsp.events] == [("bi", 1, True)]
    m.close()
    m2 = Master(1, 10)  # the listener accepts the next session
    m2.connect(port)
    assert m2.integrity_poll().static_bi[1][0] is True
    m2.close()
    assert th.is_alive()


def _reset(m: Master):
    """Close the master's connection with a TCP reset instead of an orderly shutdown."""
    m.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    m.close()


def _next_session_gets_the_event(port: int, th: threading.Thread):
    m = Master(1, 10)
    m.connect(port)
    assert [(e.kind, e.index, e.value) for e in m.event_poll().events] == [("bi", 1, True)]
    m.close()
    assert th.is_alive()


@pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")
def test_client_reset_while_the_server_receives_ends_that_session_alone(served):
    os_, port, th = served
    m = Master(1, 10)
    m.connect(port)
    m.request(lambda s: c.class_read(s, (0,)), "static")  # the session is up, no event read yet
    _reset(m)
    _next_session_gets_the_event(port, th)


@pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")
def test_client_reset_before_the_response_is_sent_ends_that_session_alone(served, monkeypatch):
    os_, port, th = served
    m = Master(1, 10)
    m.connect(port)
    handle, send, send_errors = os_.handle_apdu, os_._send, []

    def handle_then_reset(apdu):
        monkeypatch.setattr(os_, "handle_apdu", handle)
        rsp = handle(apdu)
        _reset(m)
        return rsp

    def recording_send(*args):
        try:
            send(*args)
        except OSError as e:
            send_errors.append(e)
            raise

    monkeypatch.setattr(os_, "handle_apdu", handle_then_reset)
    monkeypatch.setattr(os_, "_send", recording_send)
    m._send(c.class_read(0, (1, 2, 3)))
    _next_session_gets_the_event(port, th)  # not confirmed, so still buffered
    assert len(send_errors) == 1 and isinstance(send_errors[0], ConnectionError)


def test_a_confirm_does_not_apply_to_a_response_of_an_earlier_session(served):
    os_, port, th = served
    m = Master(1, 10)
    m.connect(port)
    m._send(c.class_read(3, (1, 2, 3)))
    assert c.parse_response(m._recv_apdu()).ac["con"]
    _reset(m)  # the response was not confirmed
    m2 = Master(1, 10)
    m2.connect(port)
    m2._send(c.confirm(3))
    m2._send(c.class_read(4, (1, 2, 3)))
    assert [(e.kind, e.index) for e in c.parse_response(m2._recv_apdu()).events] == [("bi", 1)]
    m2.close()


@pytest.mark.parametrize("session", ["none", "open", "after a reset"])
def test_stop_ends_the_server_thread_and_frees_the_port(served, session):
    os_, port, th = served
    m = Master(1, 10)
    if session != "none":
        m.connect(port)
        m.event_poll()
    if session == "after a reset":
        _reset(m)
    th.request_stop()
    th.join(5)
    assert not th.is_alive()
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=1.0)
    m.close()


def test_event_object_layout():
    e = c.Event("ai", 9, 1.5, 0x0102030405, 3)
    body = c.encode_events([e])
    assert body[:4] == bytes([32, 7, 0x17, 1])
    assert body[4] == 9 and body[5] == c.FLAG_ONLINE
    assert struct.unpack("<f", body[6:10])[0] == 1.5
    assert body[10:16] == bytes([5, 4, 3, 2, 1, 0])


def test_event_object_layout_above_index_255():
    """Qualifier 0x28: 2-octet count, then a 2-octet index in front of each object, low octet first."""
    bi, ai = c.Event("bi", 0x0102, True, 5, 1), c.Event("ai", 7, 1.5, 6, 2)
    wide_ai = c.Event("ai", 0xFFFF, -2.0, 7, 2)
    t = [bytes([k, 0, 0, 0, 0, 0]) for k in (5, 6, 7)]
    assert c.encode_events([bi]) == bytes([2, 2, 0x28, 1, 0, 0x02, 0x01, 0x81]) + t[0]
    assert c.encode_events([ai, wide_ai]) == (bytes([32, 7, 0x28, 2, 0, 7, 0, 1]) + struct.pack("<f", 1.5) + t[1]
                                              + bytes([0xFF, 0xFF, 1]) + struct.pack("<f", -2.0) + t[2])
    # up to 255 the 1-octet form stays
    assert c.encode_events([c.Event("bi", 255, True, 5, 1)]) == bytes([2, 2, 0x17, 1, 255, 0x81]) + t[0]


@pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")
def test_master_reads_events_and_static_values_above_index_255(served):
    os_, port, th = served
    big = Outstation(10, 301, [AnalogConfig(0.01, 2)] * 301)
    for name in ("bi", "ai", "acfg", "ai_last_reported"):
        setattr(os_, name, getattr(big, name))
    want = [("bi", 1, True), ("bi", 255, True), ("bi", 256, True), ("bi", 300, True), ("ai", 255, 1.5), ("ai", 300, 2.5)]
    for kind, k, v in want[1:]:
        (os_.update_binary if kind == "bi" else os_.update_analog)(k, v, 2000)
    m = Master(1, 10)
    m.connect(port)
    assert [(e.kind, e.index, e.value) for e in m.event_poll().events] == want
    assert m.event_poll().events == []
    rsp = m.integrity_poll()
    assert rsp.static_bi[300][0] is True and rsp.static_ai[300][0] == 2.5 and len(rsp.static_ai) == 301
    m.close()
    assert th.is_alive()


def test_committed_dnp3_results(results):
    d = results("dnp3_scada.json")
    assert d["binary_events_match_feed_exactly"] and d["final_static_values_match"]
    assert d["analog_events_received"] == d["analog_events_generated"]
    assert d["restart_iin_cleared"]
