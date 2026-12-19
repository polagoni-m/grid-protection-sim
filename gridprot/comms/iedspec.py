"""Single description of the simulated IEDs' IEC 61850 data model.

It is used three ways: to write the SCL file (scl/grid_protection.scd), to build the libiec61850 MMS
server models, and in tests that check the three agree. Logical-node classes follow IEC 61850-7-4
(PDIS distance, PSCH scheme, PTOC time overcurrent, RBRF breaker failure, PTRC trip conditioning,
XCBR breaker, MMXU measurement, PTUV undervoltage, LPHD physical device, GGIO generic I/O).
The STATCOM controller uses GGIO for its DC-link voltage, because no FACTS-specific logical node is
modelled here.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..power.case9 import BRANCHES
from .goose.codec import goose_mac


@dataclass(frozen=True)
class DO:
    name: str
    cdc: str


@dataclass
class LN:
    prefix_inst: str  # e.g. "PDIS1"
    lnclass: str
    inst: str
    dos: list[DO]


@dataclass
class IED:
    name: str
    ld: str
    lns: list[LN]
    goose: dict | None = None  # appid, mac, members
    subscribes: list[str] = field(default_factory=list)


LLN0 = LN("LLN0", "LLN0", "", [DO("Mod", "ENS"), DO("Beh", "ENS"), DO("Health", "ENS")])
LPHD = LN("LPHD1", "LPHD", "1", [DO("PhyHealth", "ENS")])


def _ln(cls: str, inst: str, dos: list[tuple[str, str]]) -> LN:
    return LN(f"{cls}{inst}", cls, inst, [DO(n, c) for n, c in dos])


def line_ied(name: str) -> IED:
    return IED(name, "PROT", [
        LLN0, LPHD,
        _ln("PDIS", "1", [("Str", "ACD"), ("Op", "ACT")]),
        _ln("PDIS", "2", [("Str", "ACD"), ("Op", "ACT")]),
        _ln("PSCH", "1", [("ProTx", "SPS"), ("ProRx", "SPS"), ("Op", "ACT")]),
        _ln("PTOC", "1", [("Str", "ACD"), ("Op", "ACT")]),
        _ln("RBRF", "1", [("OpEx", "ACT")]),
        _ln("PTRC", "1", [("Tr", "ACT"), ("Op", "ACT")]),
        _ln("XCBR", "1", [("Pos", "DPS")]),
        _ln("MMXU", "1", [("PhV", "WYE"), ("A", "WYE"), ("TotW", "MV"), ("TotVAr", "MV")]),
    ])


def statcom_ied() -> IED:
    return IED("STATCOM_B5", "CTRL", [
        LLN0, LPHD,
        _ln("MMXU", "1", [("PhV", "WYE"), ("TotVAr", "MV")]),
        _ln("GGIO", "1", [("AnIn1", "MV"), ("Ind1", "SPS")]),
    ])


def uv_ied(bus: int) -> IED:
    return IED(f"IED_UV_B{bus}", "PROT", [LLN0, LPHD, _ln("PTUV", "1", [("Str", "ACD"), ("Op", "ACT")]),
                                          _ln("MMXU", "1", [("PhV", "WYE")])])


GOOSE_MEMBERS = ["PTRC1.Tr.general", "PTRC1.Tr.q", "PSCH1.ProTx.stVal", "PSCH1.ProTx.q",
                 "RBRF1.OpEx.general", "RBRF1.OpEx.q"]


def all_ieds() -> list[IED]:
    """Line IEDs in the same order (and so the same APPIDs/MACs) as protection.scheme.Scheme."""
    ieds = []
    k = 0
    lines = [b for b in BRANCHES if b.kind == "line"]
    for br in lines:
        for bus, rem in ((br.f, br.t), (br.t, br.f)):
            name = f"IED_{br.name}_B{bus}"
            ied = line_ied(name)
            ied.goose = {"appid": 0x3000 + k, "mac": goose_mac(0x3000 + k),
                         "src_mac": bytes([0x02, 0, 0, 0, 0, k + 1]), "members": GOOSE_MEMBERS}
            ied.subscribes = [f"IED_{br.name}_B{rem}"] + [
                f"IED_{b2.name}_B{bus}" for b2 in lines if b2.name != br.name and bus in (b2.f, b2.t)]
            ieds.append(ied)
            k += 1
    ieds.append(uv_ied(5))
    ieds.append(statcom_ied())
    return ieds
