"""Writes an IEC 61850-6 SCL (SCD) file for the simulated IEDs from iedspec.py, and reads it back.

The file follows the SCL 2007 B structure (Header, Communication with GSE addresses, IED sections
with DataSet/GSEControl/ExtRef, DataTypeTemplates). It is checked for internal consistency by the
tests; it does not yet pass the 2007B schema: in LN0, Inputs must come before GSEControl.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from .iedspec import IED, all_ieds

NS = "http://www.iec.ch/61850/2003/SCL"

# DO types: cdc -> list of (DA name, fc, bType, type)
DO_TYPES = {
    "ACT": [("general", "ST", "BOOLEAN", None), ("q", "ST", "Quality", None), ("t", "ST", "Timestamp", None)],
    "ACD": [("general", "ST", "BOOLEAN", None), ("dirGeneral", "ST", "Enum", "FaultDirectionKind"),
            ("q", "ST", "Quality", None), ("t", "ST", "Timestamp", None)],
    "SPS": [("stVal", "ST", "BOOLEAN", None), ("q", "ST", "Quality", None), ("t", "ST", "Timestamp", None)],
    "DPS": [("stVal", "ST", "Dbpos", None), ("q", "ST", "Quality", None), ("t", "ST", "Timestamp", None)],
    "ENS": [("stVal", "ST", "Enum", "BehaviourModeKind"), ("q", "ST", "Quality", None), ("t", "ST", "Timestamp", None)],
    "MV": [("mag", "MX", "Struct", "AnalogueValue"), ("q", "MX", "Quality", None), ("t", "MX", "Timestamp", None)],
    "CMV": [("cVal", "MX", "Struct", "Vector"), ("q", "MX", "Quality", None), ("t", "MX", "Timestamp", None)],
}
ENUMS = {
    "BehaviourModeKind": ["on", "on-blocked", "test", "test/blocked", "off"],
    "FaultDirectionKind": ["unknown", "forward", "backward", "both"],
}


def _sub(parent, tag, **attrs):
    return ET.SubElement(parent, f"{{{NS}}}{tag}", {k: str(v) for k, v in attrs.items()})


def lntype_id(ln) -> str:
    return f"{ln.lnclass}_" + "_".join(d.name for d in ln.dos)


def build_scd(ieds: list[IED] | None = None) -> ET.ElementTree:
    ET.register_namespace("", NS)
    ieds = ieds or all_ieds()
    root = ET.Element(f"{{{NS}}}SCL", {"version": "2007", "revision": "B"})
    _sub(root, "Header", id="grid-protection-sim", version="1", revision="A", toolID="gridprot.comms.scl",
         nameStructure="IEDName")
    comm = _sub(root, "Communication")
    sn = _sub(comm, "SubNetwork", name="StationBus", type="8-MMS")
    for k, ied in enumerate(ieds):
        cap = _sub(sn, "ConnectedAP", iedName=ied.name, apName="AP1")
        addr = _sub(cap, "Address")
        _sub(addr, "P", type="IP").text = "127.0.0.1"
        _sub(addr, "P", type="OSI-TSEL").text = "0001"
        if ied.goose:
            gse = _sub(cap, "GSE", ldInst=ied.ld, cbName="gcbTrip")
            ga = _sub(gse, "Address")
            _sub(ga, "P", type="MAC-Address").text = "-".join(f"{b:02X}" for b in ied.goose["mac"])
            _sub(ga, "P", type="APPID").text = f"{ied.goose['appid']:04X}"
            _sub(ga, "P", type="VLAN-PRIORITY").text = "4"
            _sub(ga, "P", type="VLAN-ID").text = "000"
            _sub(gse, "MinTime", unit="s", multiplier="m").text = "2"
            _sub(gse, "MaxTime", unit="s", multiplier="m").text = "1000"
    lntypes = {}
    for ied in ieds:
        e = _sub(root, "IED", name=ied.name, manufacturer="gridprot (simulation)", type="SimIED", configVersion="1")
        ap = _sub(e, "AccessPoint", name="AP1")
        srv = _sub(ap, "Server")
        _sub(srv, "Authentication")
        ld = _sub(srv, "LDevice", inst=ied.ld)
        for ln in ied.lns:
            lntypes[lntype_id(ln)] = ln
            if ln.lnclass == "LLN0":
                ln0 = _sub(ld, "LN0", lnClass="LLN0", inst="", lnType=lntype_id(ln))
                if ied.goose:
                    ds = _sub(ln0, "DataSet", name="dsTrip")
                    for mem in ied.goose["members"]:
                        lnname, do, da = mem.split(".")
                        cls, inst = lnname[:4], lnname[4:]
                        _sub(ds, "FCDA", ldInst=ied.ld, prefix="", lnClass=cls, lnInst=inst, doName=do, daName=da, fc="ST")
                    _sub(ln0, "GSEControl", name="gcbTrip", datSet="dsTrip", appID=ied.name, confRev="1", type="GOOSE")
                if ied.subscribes:
                    inp = _sub(ln0, "Inputs")
                    for src in ied.subscribes:
                        for mem in ("PSCH1.ProTx.stVal", "RBRF1.OpEx.general"):
                            lnname, do, da = mem.split(".")
                            _sub(inp, "ExtRef", iedName=src, ldInst="PROT", prefix="", lnClass=lnname[:4],
                                 lnInst=lnname[4:], doName=do, daName=da, serviceType="GOOSE",
                                 srcCBName="gcbTrip", srcLDInst="PROT")
            else:
                _sub(ld, "LN", prefix="", lnClass=ln.lnclass, inst=ln.inst, lnType=lntype_id(ln))
    dtt = _sub(root, "DataTypeTemplates")
    for tid, ln in sorted(lntypes.items()):
        lt = _sub(dtt, "LNodeType", id=tid, lnClass=ln.lnclass)
        for d in ln.dos:
            _sub(lt, "DO", name=d.name, type=d.cdc)
    for cdc in sorted(set(DO_TYPES) | {"WYE"}):
        dt = _sub(dtt, "DOType", id=cdc, cdc=cdc)
        if cdc == "WYE":
            for ph in ("phsA", "phsB", "phsC"):
                _sub(dt, "SDO", name=ph, type="CMV")
            continue
        for name, fc, btype, typ in DO_TYPES[cdc]:
            attrs = {"name": name, "fc": fc, "bType": btype}
            if typ:
                attrs["type"] = typ
            _sub(dt, "DA", **attrs)
    av = _sub(dtt, "DAType", id="AnalogueValue")
    _sub(av, "BDA", name="f", bType="FLOAT32")
    vec = _sub(dtt, "DAType", id="Vector")
    _sub(vec, "BDA", name="mag", bType="Struct", type="AnalogueValue")
    for eid, vals in ENUMS.items():
        et = _sub(dtt, "EnumType", id=eid)
        for k, v in enumerate(vals, start=1):
            _sub(et, "EnumVal", ord=k).text = v
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    return tree


def write_scd(path: str | Path):
    build_scd().write(path, encoding="utf-8", xml_declaration=True)


def read_scd(path: str | Path) -> dict:
    """Parse an SCD into {ied: {"ld": ..., "lns": {ln: [do,...]}, "goose": {...}, "extrefs": [...]}}."""
    ns = {"s": NS}
    root = ET.parse(path).getroot()
    lntypes = {lt.get("id"): [d.get("name") for d in lt.findall("s:DO", ns)]
               for lt in root.findall("s:DataTypeTemplates/s:LNodeType", ns)}
    gse = {}
    for cap in root.findall("s:Communication/s:SubNetwork/s:ConnectedAP", ns):
        g = cap.find("s:GSE", ns)
        if g is not None:
            ps = {p.get("type"): p.text for p in g.findall("s:Address/s:P", ns)}
            gse[cap.get("iedName")] = {"mac": ps["MAC-Address"], "appid": int(ps["APPID"], 16),
                                       "min_ms": int(g.find("s:MinTime", ns).text),
                                       "max_ms": int(g.find("s:MaxTime", ns).text)}
    out = {}
    for ied in root.findall("s:IED", ns):
        ld = ied.find("s:AccessPoint/s:Server/s:LDevice", ns)
        lns = {}
        ln0 = ld.find("s:LN0", ns)
        lns["LLN0"] = lntypes[ln0.get("lnType")]
        for ln in ld.findall("s:LN", ns):
            lns[ln.get("lnClass") + ln.get("inst")] = lntypes[ln.get("lnType")]
        ds = [f"{f.get('lnClass')}{f.get('lnInst')}.{f.get('doName')}.{f.get('daName')}"
              for f in ln0.findall("s:DataSet/s:FCDA", ns)]
        ext = [(x.get("iedName"), x.get("srcCBName")) for x in ln0.findall("s:Inputs/s:ExtRef", ns)]
        out[ied.get("name")] = {"ld": ld.get("inst"), "lns": lns, "dataset": ds, "goose": gse.get(ied.get("name")),
                                "extrefs": ext}
    return out
