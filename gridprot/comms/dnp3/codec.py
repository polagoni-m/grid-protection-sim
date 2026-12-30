"""DNP3 (IEEE 1815-2012) link, transport and application-layer codec, subset for a SCADA poll.

Link layer (IEEE 1815 Sec. 9): 0x05 0x64 | LEN | CTRL | DEST (LE) | SRC (LE) | CRC, then user data in
blocks of up to 16 octets, each followed by its own CRC. LEN counts CTRL + addresses + user data.
CRC: CRC-16/DNP (poly 0x3D65, reflected, init 0, final XOR 0xFFFF), sent low byte first.

Transport (Sec. 8): one header octet FIN | FIR | SEQ(6); at most 249 application octets per frame.

Application (Sec. 4): request = AC | FC | objects; response = AC | FC | IIN1 | IIN2 | objects.
Objects supported: g1v2 binary input + flags, g30v5 analog input float + flag, g2v2 binary event
with absolute time, g32v7 analog event float with time, g60v1..v4 class data, g80v1 IIN (write).
Events carry an index in front of each object: qualifier 0x17 (1-octet count and index), or 0x28 (2-octet
count and index) when an index is above 255.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

# ----------------------------------------------------------------------------- CRC
_POLY_REFLECTED = 0xA6BC  # 0x3D65 bit-reversed


def _table():
    t = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ _POLY_REFLECTED if c & 1 else c >> 1
        t.append(c)
    return t


_T = _table()


def crc_dnp(data: bytes) -> int:
    crc = 0
    for b in data:
        crc = (crc >> 8) ^ _T[(crc ^ b) & 0xFF]
    return (~crc) & 0xFFFF


def _block(b: bytes) -> bytes:
    return b + struct.pack("<H", crc_dnp(b))


# ----------------------------------------------------------------------------- link layer
FC_UNCONFIRMED_USER_DATA = 4
DIR = 0x80
PRM = 0x40


class LinkError(ValueError):
    pass


@dataclass
class LinkFrame:
    ctrl: int
    dest: int
    src: int
    data: bytes


def link_encode(ctrl: int, dest: int, src: int, data: bytes = b"") -> bytes:
    if len(data) > 250:
        raise LinkError("link user data > 250 octets")
    hdr = struct.pack("<BBBBHH", 0x05, 0x64, 5 + len(data), ctrl, dest, src)
    out = _block(hdr)
    for k in range(0, len(data), 16):
        out += _block(data[k:k + 16])
    return out


def link_frame_size(length_field: int) -> int:
    n_user = length_field - 5
    return 10 + n_user + 2 * ((n_user + 15) // 16)


def link_header(raw: bytes) -> tuple[int, int, int, int]:
    """Check the 10-octet header block; returns (LEN, CTRL, DEST, SRC)."""
    if len(raw) < 10 or raw[0] != 0x05 or raw[1] != 0x64:
        raise LinkError("bad start octets")
    if crc_dnp(raw[:8]) != struct.unpack("<H", raw[8:10])[0]:
        raise LinkError("header CRC")
    ln, ctrl, dest, src = raw[2], raw[3], *struct.unpack("<HH", raw[4:8])
    if ln < 5:
        raise LinkError("LEN < 5")
    return ln, ctrl, dest, src


def link_decode(raw: bytes) -> LinkFrame:
    ln, ctrl, dest, src = link_header(raw)
    n_user = ln - 5
    if len(raw) != link_frame_size(ln):
        raise LinkError("frame size mismatch")
    data = b""
    pos = 10
    while n_user > 0:
        k = min(16, n_user)
        blk = raw[pos:pos + k]
        if crc_dnp(blk) != struct.unpack("<H", raw[pos + k:pos + k + 2])[0]:
            raise LinkError("data block CRC")
        data += blk
        pos += k + 2
        n_user -= k
    return LinkFrame(ctrl, dest, src, data)


class LinkReader:
    """Reassembles link frames from a byte stream (TCP).

    A frame with a CRC or length error is dropped: the search for the next frame restarts after its start
    octets, so an intact frame that follows it is still found. The header CRC is checked before LEN is
    used, so a corrupted LEN cannot make the reader wait for octets that never come.
    """

    def __init__(self):
        self.buf = b""

    def feed(self, data: bytes) -> list[LinkFrame]:
        self.buf += data
        out = []
        while True:
            i = self.buf.find(b"\x05\x64")
            if i < 0:
                self.buf = self.buf[-1:]
                return out
            self.buf = self.buf[i:]
            if len(self.buf) < 10:
                return out
            try:
                size = link_frame_size(link_header(self.buf)[0])
                if len(self.buf) < size:
                    return out
                out.append(link_decode(self.buf[:size]))
            except LinkError:
                self.buf = self.buf[2:]
                continue
            self.buf = self.buf[size:]


# ----------------------------------------------------------------------------- transport
MAX_TPDU = 249


def transport_segments(apdu: bytes, seq: int) -> list[tuple[bytes, int]]:
    """Split an APDU into transport segments; returns (segment, next_seq) pairs."""
    chunks = [apdu[k:k + MAX_TPDU] for k in range(0, len(apdu), MAX_TPDU)] or [b""]
    out = []
    for k, c in enumerate(chunks):
        hdr = (0x80 if k == len(chunks) - 1 else 0) | (0x40 if k == 0 else 0) | (seq & 0x3F)
        out.append((bytes([hdr]) + c, (seq + 1) & 0x3F))
        seq = (seq + 1) & 0x3F
    return out


class TransportRx:
    def __init__(self):
        self.parts: list[bytes] = []
        self.seq: int | None = None

    def feed(self, tpdu: bytes) -> bytes | None:
        if not tpdu:
            return None  # link frame without user data
        hdr = tpdu[0]
        fir, fin, seq = bool(hdr & 0x40), bool(hdr & 0x80), hdr & 0x3F
        if fir:
            self.parts = []
        elif self.seq is None or seq != (self.seq + 1) & 0x3F:
            self.parts = []  # out of sequence: discard
            self.seq = None
            return None
        self.seq = seq
        self.parts.append(tpdu[1:])
        if fin:
            apdu = b"".join(self.parts)
            self.parts = []
            self.seq = None
            return apdu
        return None


# ----------------------------------------------------------------------------- application
FC_CONFIRM = 0x00
FC_READ = 0x01
FC_WRITE = 0x02
FC_RESPONSE = 0x81
FC_UNSOLICITED = 0x82

# IIN bits
IIN1_CLASS1 = 0x02
IIN1_CLASS2 = 0x04
IIN1_CLASS3 = 0x08
IIN1_DEVICE_RESTART = 0x80
IIN2_NO_FUNC_CODE_SUPPORT = 0x01

FLAG_ONLINE = 0x01
BI_STATE = 0x80


def app_control(seq: int, fir=True, fin=True, con=False, uns=False) -> int:
    return (0x80 if fir else 0) | (0x40 if fin else 0) | (0x20 if con else 0) | (0x10 if uns else 0) | (seq & 0x0F)


def parse_ac(ac: int) -> dict:
    return {"fir": bool(ac & 0x80), "fin": bool(ac & 0x40), "con": bool(ac & 0x20), "uns": bool(ac & 0x10),
            "seq": ac & 0x0F}


def time48(ms: int) -> bytes:
    return int(ms).to_bytes(6, "little")


def class_read(seq: int, classes: tuple[int, ...]) -> bytes:
    """READ request for event classes (1, 2, 3) and/or static class 0, qualifier 0x06 (all)."""
    var = {0: 1, 1: 2, 2: 3, 3: 4}
    body = b"".join(bytes([60, var[c], 0x06]) for c in classes)
    return bytes([app_control(seq), FC_READ]) + body


def confirm(seq: int, uns: bool = False) -> bytes:
    return bytes([app_control(seq, con=False, uns=uns), FC_CONFIRM])


def clear_restart(seq: int) -> bytes:
    # WRITE g80v1, qualifier 0x00 start=7 stop=7, packed bit value 0
    return bytes([app_control(seq), FC_WRITE, 80, 1, 0x00, 7, 7, 0x00])


@dataclass
class BinaryPoint:
    index: int
    value: bool
    flags: int = FLAG_ONLINE

    def flag_byte(self) -> int:
        return (self.flags & 0x7F) | (BI_STATE if self.value else 0)


@dataclass
class AnalogPoint:
    index: int
    value: float
    flags: int = FLAG_ONLINE


@dataclass
class Event:
    kind: str  # "bi" or "ai"
    index: int
    value: float | bool
    t_ms: int
    cls: int
    flags: int = FLAG_ONLINE


def _range_header(group: int, var: int, start: int, stop: int) -> bytes:
    if stop <= 0xFF:
        return bytes([group, var, 0x00, start, stop])
    return bytes([group, var, 0x01]) + struct.pack("<HH", start, stop)


def encode_static(bi: list[BinaryPoint], ai: list[AnalogPoint]) -> bytes:
    out = b""
    if bi:
        out += _range_header(1, 2, bi[0].index, bi[-1].index) + bytes(p.flag_byte() for p in bi)
    if ai:
        out += _range_header(30, 5, ai[0].index, ai[-1].index)
        out += b"".join(bytes([p.flags]) + struct.pack("<f", p.value) for p in ai)
    return out


def _index_format(events: list[Event]) -> tuple[bytes, str]:
    """(qualifier + count, struct format of the index prefix) for objects with an index in front of each."""
    if max(e.index for e in events) <= 0xFF:
        return struct.pack("<BB", 0x17, len(events)), "<B"
    return struct.pack("<BH", 0x28, len(events)), "<H"


def encode_events(events: list[Event]) -> bytes:
    out = b""
    bis = [e for e in events if e.kind == "bi"]
    ais = [e for e in events if e.kind == "ai"]
    for k in range(0, len(bis), 255):
        chunk = bis[k:k + 255]
        header, prefix = _index_format(chunk)
        out += bytes([2, 2]) + header
        for e in chunk:
            out += struct.pack(prefix, e.index) + bytes([(e.flags & 0x7F) | (BI_STATE if e.value else 0)]) + time48(e.t_ms)
    for k in range(0, len(ais), 255):
        chunk = ais[k:k + 255]
        header, prefix = _index_format(chunk)
        out += bytes([32, 7]) + header
        for e in chunk:
            out += struct.pack(prefix, e.index) + bytes([e.flags]) + struct.pack("<f", float(e.value)) + time48(e.t_ms)
    return out


def response(seq: int, iin1: int, iin2: int, objects: bytes, con: bool = False, fir=True, fin=True,
             fc: int = FC_RESPONSE) -> bytes:
    return bytes([app_control(seq, fir=fir, fin=fin, con=con, uns=(fc == FC_UNSOLICITED)), fc, iin1, iin2]) + objects


@dataclass
class ParsedResponse:
    ac: dict
    fc: int
    iin1: int
    iin2: int
    static_bi: dict
    static_ai: dict
    events: list


def parse_response(apdu: bytes) -> ParsedResponse:
    ac, fc, iin1, iin2 = apdu[0], apdu[1], apdu[2], apdu[3]
    pos = 4
    sbi, sai, ev = {}, {}, []
    while pos < len(apdu):
        g, v, q = apdu[pos], apdu[pos + 1], apdu[pos + 2]
        pos += 3
        if q == 0x00:
            start, stop = apdu[pos], apdu[pos + 1]
            pos += 2
            idxs = list(range(start, stop + 1))
        elif q == 0x01:
            start, stop = struct.unpack("<HH", apdu[pos:pos + 4])
            pos += 4
            idxs = list(range(start, stop + 1))
        elif q == 0x17:
            count = apdu[pos]
            pos += 1
            idxs = [None] * count
        elif q == 0x28:
            count = struct.unpack("<H", apdu[pos:pos + 2])[0]
            pos += 2
            idxs = [None] * count
        else:
            raise ValueError(f"unsupported qualifier 0x{q:02x}")
        for k in range(len(idxs)):
            if q == 0x17:
                idx = apdu[pos]
                pos += 1
            elif q == 0x28:
                idx = struct.unpack("<H", apdu[pos:pos + 2])[0]
                pos += 2
            else:
                idx = idxs[k]
            if (g, v) == (1, 2):
                f = apdu[pos]
                pos += 1
                sbi[idx] = (bool(f & BI_STATE), f & 0x7F)
            elif (g, v) == (30, 5):
                f = apdu[pos]
                val = struct.unpack("<f", apdu[pos + 1:pos + 5])[0]
                pos += 5
                sai[idx] = (val, f)
            elif (g, v) == (2, 2):
                f = apdu[pos]
                t = int.from_bytes(apdu[pos + 1:pos + 7], "little")
                pos += 7
                ev.append(Event("bi", idx, bool(f & BI_STATE), t, 1, f & 0x7F))
            elif (g, v) == (32, 7):
                f = apdu[pos]
                val = struct.unpack("<f", apdu[pos + 1:pos + 5])[0]
                t = int.from_bytes(apdu[pos + 5:pos + 11], "little")
                pos += 11
                ev.append(Event("ai", idx, val, t, 0, f))
            else:
                raise ValueError(f"unsupported object g{g}v{v}")
    return ParsedResponse(parse_ac(ac), fc, iin1, iin2, sbi, sai, ev)


def parse_request(apdu: bytes) -> tuple[dict, int, list[tuple[int, int, int, bytes]]]:
    """Return (AC, FC, [(group, var, qualifier, range bytes)]); ValueError if the request is malformed."""
    if len(apdu) < 2:
        raise ValueError("request shorter than AC + FC")
    ac, fc = parse_ac(apdu[0]), apdu[1]
    pos = 2
    objs = []
    while pos < len(apdu):
        if pos + 3 > len(apdu):
            raise ValueError("truncated object header")
        g, v, q = apdu[pos], apdu[pos + 1], apdu[pos + 2]
        pos += 3
        if g == 60 and v not in (1, 2, 3, 4):
            raise ValueError(f"unsupported object g60v{v}")
        if g == 80 and q != 0x00:
            raise ValueError(f"unsupported g80 qualifier 0x{q:02x}")
        if q == 0x06:
            objs.append((g, v, q, b""))
        elif q == 0x00:
            rng = apdu[pos:pos + 2]
            pos += 2
            if len(rng) < 2 or rng[1] < rng[0]:
                raise ValueError("bad start-stop range")
            if g == 80:
                n_bits = rng[1] - rng[0] + 1
                nb = (n_bits + 7) // 8
                if pos + nb > len(apdu):
                    raise ValueError("truncated object data")
                rng += apdu[pos:pos + nb]
                pos += nb
            objs.append((g, v, q, rng))
        else:
            raise ValueError(f"unsupported request qualifier 0x{q:02x}")
    return ac, fc, objs
