"""MMS server and client for the simulated IEDs, using libiec61850 through its SWIG Python bindings
(PyPI wheel ``pyiec61850``; libiec61850 by MZ Automation, GPLv3).

The server model is built at run time from iedspec.py (the same description that produces the SCD
file), so the MMS object names match the SCL. MMS runs on a non-privileged TCP port on 127.0.0.1.
"""

from __future__ import annotations

from ..iedspec import IED

CDC_CREATE = {
    "ENS": lambda m, name, parent: m.CDC_ENS_create(name, parent, 0),
    "ACT": lambda m, name, parent: m.CDC_ACT_create(name, parent, 0),
    "ACD": lambda m, name, parent: m.CDC_ACD_create(name, parent, 0),
    "SPS": lambda m, name, parent: m.CDC_SPS_create(name, parent, 0),
    "DPS": lambda m, name, parent: m.CDC_DPS_create(name, parent, 0),
    "MV": lambda m, name, parent: m.CDC_MV_create(name, parent, 0, False),
    "WYE": lambda m, name, parent: m.CDC_WYE_create(name, parent, 0),
}


def _m():
    import pyiec61850.iec61850 as m

    return m


class MmsIedServer:
    def __init__(self, ied: IED):
        m = _m()
        self.m = m
        self.ied = ied
        self.model = m.IedModel_create(ied.name)
        ld = m.LogicalDevice_create(ied.ld, self.model)
        for ln in ied.lns:
            node = m.LogicalNode_create(ln.prefix_inst, ld)
            for do in ln.dos:
                CDC_CREATE[do.cdc](m, do.name, m.toModelNode(node))
        self.server = m.IedServer_create(self.model)
        self.prefix = f"{ied.name}{ied.ld}/"

    def start(self, port: int):
        self.m.IedServer_start(self.server, port)
        if not self.m.IedServer_isRunning(self.server):
            raise RuntimeError("MMS server did not start")

    def stop(self):
        self.m.IedServer_stop(self.server)
        self.m.IedServer_destroy(self.server)

    def _da(self, ref: str):
        node = self.m.IedModel_getModelNodeByObjectReference(self.model, self.prefix + ref)
        if node is None:
            raise KeyError(ref)
        return self.m.toDataAttribute(node)

    def update(self, floats: dict[str, float] | None = None, bools: dict[str, bool] | None = None,
               dbpos: dict[str, int] | None = None):
        m = self.m
        m.IedServer_lockDataModel(self.server)
        try:
            for ref, v in (floats or {}).items():
                m.IedServer_updateFloatAttributeValue(self.server, self._da(ref), float(v))
            for ref, v in (bools or {}).items():
                m.IedServer_updateBooleanAttributeValue(self.server, self._da(ref), bool(v))
            for ref, v in (dbpos or {}).items():
                m.IedServer_updateDbposValue(self.server, self._da(ref), int(v))
        finally:
            m.IedServer_unlockDataModel(self.server)


class MmsClient:
    def __init__(self):
        self.m = _m()
        self.con = self.m.IedConnection_create()

    def connect(self, port: int, host: str = "localhost"):
        err = self.m.IedConnection_connect(self.con, host, port)
        if err != 0:
            raise ConnectionError(f"MMS connect error {err}")

    def read_float(self, ref: str) -> float:
        v, err = self.m.IedConnection_readFloatValue(self.con, ref, self.m.IEC61850_FC_MX)
        if err != 0:
            raise IOError(f"read {ref}: {err}")
        return v

    def read_bool(self, ref: str) -> bool:
        v, err = self.m.IedConnection_readBooleanValue(self.con, ref, self.m.IEC61850_FC_ST)
        if err != 0:
            raise IOError(f"read {ref}: {err}")
        return v

    def _strings(self, lst) -> list[str]:
        out = []
        el = self.m.LinkedList_getNext(lst)
        while el:
            out.append(self.m.toCharP(el.data))
            el = self.m.LinkedList_getNext(el)
        self.m.LinkedList_destroy(lst)
        return out

    def directory(self) -> dict[str, dict[str, list[str]]]:
        """{logical device: {logical node: [data objects]}} from the server (MMS GetNameList)."""
        m = self.m
        lds, err = m.IedConnection_getLogicalDeviceList(self.con)
        if err != 0:
            raise IOError(err)
        out = {}
        for ld in self._strings(lds):
            lns, err = m.IedConnection_getLogicalDeviceDirectory(self.con, ld)
            out[ld] = {}
            for ln in self._strings(lns):
                dos, err = m.IedConnection_getLogicalNodeDirectory(self.con, f"{ld}/{ln}", m.ACSI_CLASS_DATA_OBJECT)
                out[ld][ln] = self._strings(dos)
        return out

    def close(self):
        self.m.IedConnection_close(self.con)
        self.m.IedConnection_destroy(self.con)
