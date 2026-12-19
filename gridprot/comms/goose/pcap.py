"""Minimal libpcap file writer/reader (LINKTYPE_ETHERNET) so GOOSE frames can be opened in Wireshark."""

from __future__ import annotations

import struct
from pathlib import Path

MAGIC = 0xA1B2C3D4
LINKTYPE_ETHERNET = 1


class PcapWriter:
    def __init__(self, path: str | Path, snaplen: int = 65535):
        self.f = open(path, "wb")
        self.f.write(struct.pack("<IHHiIII", MAGIC, 2, 4, 0, 0, snaplen, LINKTYPE_ETHERNET))

    def write(self, t: float, frame: bytes):
        sec = int(t)
        usec = int(round((t - sec) * 1e6))
        if usec >= 1_000_000:
            sec, usec = sec + 1, usec - 1_000_000
        self.f.write(struct.pack("<IIII", sec, usec, len(frame), len(frame)))
        self.f.write(frame)

    def close(self):
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def read_pcap(path: str | Path) -> list[tuple[float, bytes]]:
    data = Path(path).read_bytes()
    magic, vmaj, vmin, _tz, _sig, _snap, link = struct.unpack("<IHHiIII", data[:24])
    if magic != MAGIC or link != LINKTYPE_ETHERNET:
        raise ValueError("not a little-endian Ethernet pcap")
    out = []
    pos = 24
    while pos < len(data):
        sec, usec, incl, _orig = struct.unpack("<IIII", data[pos:pos + 16])
        pos += 16
        out.append((sec + usec / 1e6, data[pos:pos + incl]))
        pos += incl
    return out
