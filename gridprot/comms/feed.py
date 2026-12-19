"""Turns a simulation run into a SCADA/IED data feed (time series of points) for the DNP3 and MMS demos."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

EPOCH_MS = 1_767_225_600_000  # 2026-01-01T00:00:00Z, fixed so DNP3 timestamps are reproducible


def build_feed(run, dt: float = 0.002) -> dict:
    tr = run.tr
    sch = run.scheme
    t = np.arange(0.0, tr["t"][-1], dt)
    cols: dict[str, np.ndarray] = {"t": t}
    for b in range(9):
        cols[f"V{b + 1}"] = np.interp(t, tr["t"], tr["v"][:, b])
    for name in ("st_q", "st_vdc", "st_iq"):
        if len(tr[name]):
            cols[name] = np.interp(t, tr["t"], tr[name])
    soe = sch.soe.rows
    for (br, bus), brk in sch.breakers.items():
        v = np.ones_like(t)
        for ts, src, ev, _ in soe:
            if src == brk.name and ev == "open":
                v[t >= ts] = 0.0
        cols[brk.name] = v
    for ied in sch.ieds:
        v = np.zeros_like(t)
        for ts, src, ev, _ in soe:
            if src == ied.name and ev == "trip":
                v[t >= ts] = 1.0
            if src == ied.name and ev == "trip reset":
                v[t >= ts] = 0.0
        cols[ied.name + "_Tr"] = v
    return cols


def save_feed(cols: dict, path: str | Path):
    keys = list(cols)
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(keys)
        for k in range(len(cols["t"])):
            w.writerow([f"{cols[c][k]:.6g}" for c in keys])


def load_feed(path: str | Path) -> dict:
    with open(path) as f:
        rows = list(csv.reader(f))
    keys = rows[0]
    data = np.array(rows[1:], dtype=float)
    return {k: data[:, i] for i, k in enumerate(keys)}
