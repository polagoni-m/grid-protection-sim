from pathlib import Path

import pytest

from gridprot.comms.iedspec import GOOSE_MEMBERS, all_ieds
from gridprot.comms.scl import build_scd, read_scd

ROOT = Path(__file__).resolve().parents[1]
SCD = ROOT / "scl" / "grid_protection.scd"


def test_committed_scd_is_up_to_date(tmp_path):
    p = tmp_path / "x.scd"
    build_scd().write(p, encoding="utf-8", xml_declaration=True)
    assert p.read_bytes() == SCD.read_bytes()


def test_scd_consistency():
    d = read_scd(SCD)
    gse = [v["goose"] for v in d.values() if v["goose"]]
    assert len({g["appid"] for g in gse}) == len(gse) == 12
    assert len({g["mac"] for g in gse}) == 12
    for g in gse:
        assert g["mac"].startswith("01-0C-CD-01-") and (g["min_ms"], g["max_ms"]) == (2, 1000)
    for name, v in d.items():
        for src, cb in v["extrefs"]:
            assert src in d and d[src]["goose"] is not None and cb == "gcbTrip", (name, src)
        if v["goose"]:
            assert v["dataset"] == GOOSE_MEMBERS


def test_scd_matches_simulation_goose_config():
    from gridprot.power.simulator import Sim
    from gridprot.protection.scheme import Scheme

    sch = Scheme(Sim())
    d = read_scd(SCD)
    for k, ied in enumerate(sch.ieds):
        g = d[ied.name]["goose"]
        assert g["appid"] == ied.pub.cfg.appid
        assert len(ied.dataset()) == len(d[ied.name]["dataset"])


def test_mms_directory_matches_scd():
    pytest.importorskip("pyiec61850")
    from gridprot.comms.mms.server import MmsClient, MmsIedServer

    d = read_scd(SCD)
    for ied, port in ((next(i for i in all_ieds() if i.name == "IED_L46_B6"), 10141),
                      (next(i for i in all_ieds() if i.name == "STATCOM_B5"), 10142)):
        srv = MmsIedServer(ied)
        srv.start(port)
        try:
            srv.update(floats={"MMXU1.PhV.phsA.cVal.mag.f": 0.987})
            cl = MmsClient()
            cl.connect(port)
            got = cl.directory()[ied.name + ied.ld]
            assert {k: sorted(v) for k, v in got.items()} == {k: sorted(v) for k, v in d[ied.name]["lns"].items()}
            assert cl.read_float(f"{ied.name}{ied.ld}/MMXU1.PhV.phsA.cVal.mag.f") == pytest.approx(0.987, abs=1e-6)
            cl.close()
        finally:
            srv.stop()


def test_committed_mms_results(results):
    d = results("mms.json")
    assert all(d["directory_matches_scd"].values())
    assert d["reads_consistent_with_feed"] >= 0.99 * d["reads"]
