"""Shared paths and output helpers for the scenario scripts."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
RES.mkdir(exist_ok=True)

C_BASE = "#7a7a7a"  # without STATCOM / baseline
C_MAIN = "#1f5fa8"  # with STATCOM / proposed
C_ACC = "#c4512b"


def save_json(name: str, data: dict):
    def conv(o):
        if hasattr(o, "item"):
            return o.item()
        raise TypeError(type(o))

    (RES / name).write_text(json.dumps(data, indent=2, default=conv, sort_keys=False) + "\n")


def r(x, n=4):
    return float(round(float(x), n))


def savefig(fig, name: str):
    fig.tight_layout()
    fig.savefig(RES / name, dpi=130)
    plt.close(fig)
