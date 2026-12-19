"""IEC 61850-8-1 GOOSE frame encoder/decoder (ASN.1 BER), written from the standard's PDU definition.

Frame layout (IEC 61850-8-1 Annex A / C):
    dst MAC (6) | src MAC (6) | [802.1Q tag 0x8100 + TCI] | EtherType 0x88B8 |
    APPID (2) | Length (2) | Reserved1 (2) | Reserved2 (2) | goosePdu (BER, tag 0x61)

goosePdu ::= [APPLICATION 1] IMPLICIT SEQUENCE {
    gocbRef [0] VisibleString, timeAllowedtoLive [1] INTEGER, datSet [2] VisibleString,
    goID [3] VisibleString OPTIONAL, t [4] UtcTime, stNum [5] INTEGER, sqNum [6] INTEGER,
    simulation [7] BOOLEAN, confRev [8] INTEGER, ndsCom [9] BOOLEAN,
    numDatSetEntries [10] INTEGER, allData [11] SEQUENCE OF Data }

Supported Data members: boolean [3], bit-string [4] (used for quality), integer [5], unsigned [6],
floating-point [7] (32-bit), utc-time [17].
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

ETHERTYPE_GOOSE = 0x88B8
ETHERTYPE_VLAN = 0x8100


# ----------------------------------------------------------------------------- BER primitives
def ber_len(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    body = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(body)]) + body


def ber_tlv(tag: int, value: bytes) -> bytes:
    return bytes([tag]) + ber_len(len(value)) + value


def ber_int(v: int) -> bytes:
    """Minimal two's-complement INTEGER contents."""
    n = 1
    while True:
        try:
            return v.to_bytes(n, "big", signed=True)
        except OverflowError:
            n += 1


def ber_uint(v: int) -> bytes:
    """Unsigned value encoded as a non-negative INTEGER (leading 0x00 if the top bit is set)."""
    if v < 0:
        raise ValueError("unsigned value must be >= 0")
    return ber_int(v)


def parse_tlv(buf: bytes, pos: int) -> tuple[int, int, int]:
    """Return (tag, value_start, value_end)."""
    tag = buf[pos]
    pos += 1
    ln = buf[pos]
    pos += 1
    if ln & 0x80:
        nb = ln & 0x7F
        if nb == 0 or nb > 4:
            raise ValueError("unsupported BER length form")
        ln = int.from_bytes(buf[pos:pos + nb], "big")
        pos += nb
    end = pos + ln
    if end > len(buf):
        raise ValueError("BER length exceeds buffer")
    return tag, pos, end


def utc_time(seconds: float, quality: int = 0x0A) -> bytes:
    """IEC 61850 UtcTime: 4 bytes seconds, 3 bytes binary fraction, 1 byte time quality.

    Default quality 0x0A = 10 bits of fraction accuracy, clock not synchronised flags clear.
    """
    sec = int(seconds)
    frac = int(round((seconds - sec) * (1 << 24)))
    if frac >= 1 << 24:
        sec, frac = sec + 1, 0
    return sec.to_bytes(4, "big") + frac.to_bytes(3, "big") + bytes([quality])


def parse_utc_time(b: bytes) -> float:
    return int.from_bytes(b[0:4], "big") + int.from_bytes(b[4:7], "big") / (1 << 24)


# ----------------------------------------------------------------------------- Data values
@dataclass(frozen=True)
class Quality:
    """IEC 61850-7-3 quality, 13 bits: validity (2) + detail (8) + source, test, operatorBlocked."""

    bits: int = 0  # 0 = good

    def encode(self) -> bytes:
        # 13 bits padded to 16: 3 unused bits
        v = (self.bits & 0x1FFF) << 3
        return ber_tlv(0x84, bytes([3]) + v.to_bytes(2, "big"))


def encode_data(v) -> bytes:
    if isinstance(v, bool):
        return ber_tlv(0x83, b"\xff" if v else b"\x00")
    if isinstance(v, Quality):
        return v.encode()
    if isinstance(v, int):
        return ber_tlv(0x85, ber_int(v))
    if isinstance(v, float):
        return ber_tlv(0x87, b"\x08" + struct.pack(">f", v))
    raise TypeError(f"unsupported GOOSE data type {type(v)}")


def decode_data(tag: int, b: bytes):
    if tag == 0x83:
        if len(b) != 1:
            raise ValueError("boolean length")
        return b[0] != 0
    if tag == 0x84:
        unused = b[0]
        v = int.from_bytes(b[1:], "big") >> unused
        return Quality(v)
    if tag == 0x85:
        return int.from_bytes(b, "big", signed=True)
    if tag == 0x86:
        return int.from_bytes(b, "big", signed=False)
    if tag == 0x87:
        if b[0] != 0x08 or len(b) != 5:
            raise ValueError("only 32-bit floats supported")
        return struct.unpack(">f", b[1:])[0]
    if tag == 0x91:
        return parse_utc_time(b)
    raise ValueError(f"unsupported Data tag 0x{tag:02x}")


# ----------------------------------------------------------------------------- PDU
@dataclass
class GoosePdu:
    gocb_ref: str
    tal_ms: int
    dat_set: str
    go_id: str
    t: float
    st_num: int
    sq_num: int
    simulation: bool = False
    conf_rev: int = 1
    nds_com: bool = False
    data: list = field(default_factory=list)


@dataclass
class GooseFrame:
    dst: bytes
    src: bytes
    appid: int
    pdu: GoosePdu
    vlan_prio: int | None = 4
    vlan_id: int = 0


def encode_pdu(p: GoosePdu) -> bytes:
    all_data = b"".join(encode_data(v) for v in p.data)
    body = b"".join([
        ber_tlv(0x80, p.gocb_ref.encode("ascii")),
        ber_tlv(0x81, ber_uint(p.tal_ms)),
        ber_tlv(0x82, p.dat_set.encode("ascii")),
        ber_tlv(0x83, p.go_id.encode("ascii")),
        ber_tlv(0x84, utc_time(p.t)),
        ber_tlv(0x85, ber_uint(p.st_num)),
        ber_tlv(0x86, ber_uint(p.sq_num)),
        ber_tlv(0x87, b"\xff" if p.simulation else b"\x00"),
        ber_tlv(0x88, ber_uint(p.conf_rev)),
        ber_tlv(0x89, b"\xff" if p.nds_com else b"\x00"),
        ber_tlv(0x8A, ber_uint(len(p.data))),
        ber_tlv(0xAB, all_data),
    ])
    return ber_tlv(0x61, body)


def encode_frame(f: GooseFrame) -> bytes:
    apdu = encode_pdu(f.pdu)
    hdr = f.dst + f.src
    if f.vlan_prio is not None:
        tci = ((f.vlan_prio & 7) << 13) | (f.vlan_id & 0x0FFF)
        hdr += struct.pack(">HH", ETHERTYPE_VLAN, tci)
    hdr += struct.pack(">H", ETHERTYPE_GOOSE)
    length = 8 + len(apdu)
    return hdr + struct.pack(">HHHH", f.appid, length, 0, 0) + apdu


def decode_pdu(buf: bytes) -> GoosePdu:
    tag, s, e = parse_tlv(buf, 0)
    if tag != 0x61:
        raise ValueError("not a goosePdu")
    fields: dict[int, bytes] = {}
    pos = s
    while pos < e:
        t, vs, ve = parse_tlv(buf, pos)
        fields[t] = buf[vs:ve]
        pos = ve
    data = []
    raw = fields.get(0xAB, b"")
    pos = 0
    while pos < len(raw):
        t, vs, ve = parse_tlv(raw, pos)
        data.append(decode_data(t, raw[vs:ve]))
        pos = ve
    n_entries = int.from_bytes(fields[0x8A], "big")
    if n_entries != len(data):
        raise ValueError("numDatSetEntries does not match allData")
    return GoosePdu(
        gocb_ref=fields[0x80].decode("ascii"),
        tal_ms=int.from_bytes(fields[0x81], "big"),
        dat_set=fields[0x82].decode("ascii"),
        go_id=fields.get(0x83, b"").decode("ascii"),
        t=parse_utc_time(fields[0x84]),
        st_num=int.from_bytes(fields[0x85], "big"),
        sq_num=int.from_bytes(fields[0x86], "big"),
        simulation=fields[0x87] != b"\x00",
        conf_rev=int.from_bytes(fields[0x88], "big"),
        nds_com=fields[0x89] != b"\x00",
        data=data,
    )


def decode_frame(raw: bytes) -> GooseFrame:
    dst, src = raw[0:6], raw[6:12]
    pos = 12
    etype = struct.unpack(">H", raw[pos:pos + 2])[0]
    prio = None
    vid = 0
    if etype == ETHERTYPE_VLAN:
        tci = struct.unpack(">H", raw[pos + 2:pos + 4])[0]
        prio, vid = tci >> 13, tci & 0x0FFF
        pos += 4
        etype = struct.unpack(">H", raw[pos:pos + 2])[0]
    if etype != ETHERTYPE_GOOSE:
        raise ValueError(f"EtherType 0x{etype:04x} is not GOOSE")
    pos += 2
    appid, length, _r1, _r2 = struct.unpack(">HHHH", raw[pos:pos + 8])
    if pos + length > len(raw):
        raise ValueError("APDU length exceeds frame")
    pdu = decode_pdu(raw[pos + 8:pos + length])
    return GooseFrame(dst=dst, src=src, appid=appid, pdu=pdu, vlan_prio=prio, vlan_id=vid)


def goose_mac(appid: int) -> bytes:
    """Destination multicast address in the IEC 61850 GOOSE range 01-0C-CD-01-00-00..01-FF."""
    return bytes([0x01, 0x0C, 0xCD, 0x01, (appid >> 8) & 0x01, appid & 0xFF])
