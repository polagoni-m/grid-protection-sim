"""S12: animated one-line diagram of the S03 fault (with STATCOM): bus voltages, breakers, |V5| trace."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
from common import C_MAIN, RES
from matplotlib.animation import FuncAnimation, PillowWriter

from gridprot.comms.feed import load_feed
from gridprot.power.case9 import BRANCHES

POS = {2: (0, 3), 7: (1, 3), 8: (2, 3), 9: (3, 3), 3: (4, 3), 5: (1, 1.5), 6: (3, 1.5), 4: (2, 0), 1: (2, -1)}


def main():
    feed = load_feed(RES / "s03_scada_feed.csv")
    t = feed["t"]
    frames = np.concatenate([np.arange(0.0, 0.30, 0.004), np.arange(0.30, 1.5, 0.03)])
    idx = [int(np.searchsorted(t, f)) for f in frames]
    fig = plt.figure(figsize=(7.2, 4.2))
    ax = fig.add_axes([0.02, 0.05, 0.5, 0.88])
    ax2 = fig.add_axes([0.6, 0.18, 0.37, 0.65])
    ax.set_xlim(-0.6, 4.6)
    ax.set_ylim(-1.6, 3.8)
    ax.axis("off")
    cmap = plt.get_cmap("RdYlGn")
    seg = {}
    for br in BRANCHES:
        (x1, y1), (x2, y2) = POS[br.f], POS[br.t]
        ln, = ax.plot([x1, x2], [y1, y2], color="k", lw=2 if br.kind == "line" else 1.2, ls="-" if br.kind == "line" else "--")
        seg[br.name] = ln
    dots = {b: ax.scatter(*POS[b], s=260, c=[cmap(1.0)], edgecolors="k", zorder=3) for b in POS}
    for b, (x, y) in POS.items():
        ax.text(x - 0.3, y + 0.15, str(b), ha="center", fontsize=8)
    ax.text(1.0, 1.0, "STATCOM", ha="center", fontsize=7, color=C_MAIN)
    ax.text(-0.5, -1.55, "bus colour = |V|: red 0.2 pu ... green 1.05 pu (simulation)", fontsize=7)
    fx, fy = 1.0, 1.5 + 0.3 * 1.5  # 30 % along L5-7 from bus 5
    star = ax.scatter([fx], [fy], marker="*", s=220, c="#c4512b", zorder=4)
    title = ax.set_title("")
    ax2.plot(t, feed["V5"], color=C_MAIN)
    cur = ax2.axvline(0, color="k", lw=0.8)
    ax2.set_xlim(0, 1.5)
    ax2.set_xlabel("time [s]")
    ax2.set_ylabel("|V| bus 5 [pu]")
    ax2.grid(alpha=0.3)

    def upd(k):
        j = idx[k]
        for b in POS:
            v = feed[f"V{b}"][j]
            dots[b].set_color(cmap(np.clip((v - 0.2) / 0.85, 0, 1)))
            dots[b].set_edgecolor("k")
        open57 = feed["52_L57_B5"][j] < 0.5 and feed["52_L57_B7"][j] < 0.5
        seg["L57"].set_color("#bbbbbb" if open57 else "k")
        seg["L57"].set_linestyle(":" if open57 else "-")
        star.set_visible(0.1 <= t[j] and not open57)
        title.set_text(f"t = {t[j] * 1000:6.1f} ms   3-ph fault L5-7, relay-cleared")
        cur.set_xdata([t[j], t[j]])
        return []

    anim = FuncAnimation(fig, upd, frames=len(idx), interval=80)
    anim.save(RES / "fault_onelines.gif", writer=PillowWriter(fps=12))
    plt.close(fig)


if __name__ == "__main__":
    main()
