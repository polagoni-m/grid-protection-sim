"""WSCC 3-machine, 9-bus test system.

Network, load and dispatch data: P. M. Anderson and A. A. Fouad, "Power System Control and
Stability", 2nd ed., IEEE Press/Wiley, 2003, Fig. 2.18 and Table 2.1. The same data set is used in
P. W. Sauer and M. A. Pai, "Power System Dynamics and Stability", Prentice Hall, 1998, Example 7.1,
which also lists the two-axis machine data and the IEEE Type DC1 exciter data used here.

All quantities are per unit on a 100 MVA base, 60 Hz. Bus numbering follows Anderson & Fouad
(generators on buses 1-3, loads on buses 5, 6 and 8).

Values that are NOT in those sources are marked ASSUMPTION and are listed in README "Assumptions".
"""

from __future__ import annotations

from dataclasses import dataclass, field

S_BASE_MVA = 100.0
F_NOM = 60.0
V_BASE_KV = 230.0  # transmission voltage of the 9-bus system


@dataclass(frozen=True)
class Branch:
    name: str
    f: int
    t: int
    r: float
    x: float
    b: float  # total line charging susceptance
    kind: str = "line"  # "line" or "xfmr"


@dataclass(frozen=True)
class Machine:
    bus: int
    H: float  # inertia constant [s]
    D: float  # damping [pu torque / pu speed]
    xd: float
    xdp: float
    xq: float
    xqp: float
    Td0p: float
    Tq0p: float
    rs: float = 0.0
    x2: float = 0.0  # negative-sequence reactance


@dataclass(frozen=True)
class Exciter:
    """IEEE Type DC1 (Sauer & Pai Example 7.1). Saturation is neglected (ASSUMPTION)."""

    KA: float = 20.0
    TA: float = 0.2
    KE: float = 1.0
    TE: float = 0.314
    KF: float = 0.063
    TF: float = 0.35


@dataclass
class Case:
    n_bus: int
    branches: list[Branch]
    load: dict[int, complex]  # bus -> P + jQ [pu]
    gen_p: dict[int, float]  # PV bus -> P [pu]
    v_set: dict[int, float]  # generator bus -> |V| setpoint [pu]
    slack: int
    machines: list[Machine]
    exciter: Exciter = field(default_factory=Exciter)


BRANCHES = [
    Branch("T1", 1, 4, 0.0, 0.0576, 0.0, "xfmr"),
    Branch("T2", 2, 7, 0.0, 0.0625, 0.0, "xfmr"),
    Branch("T3", 3, 9, 0.0, 0.0586, 0.0, "xfmr"),
    Branch("L45", 4, 5, 0.010, 0.085, 0.176),
    Branch("L46", 4, 6, 0.017, 0.092, 0.158),
    Branch("L57", 5, 7, 0.032, 0.161, 0.306),
    Branch("L69", 6, 9, 0.039, 0.170, 0.358),
    Branch("L78", 7, 8, 0.0085, 0.072, 0.149),
    Branch("L89", 8, 9, 0.0119, 0.1008, 0.209),
]

# Two-axis machine data, Sauer & Pai Example 7.1 (100 MVA base).
# D: ASSUMPTION small mechanical damping (2 pu); Sauer & Pai use D = 0.
# x2: ASSUMPTION negative-sequence reactance = X'd (the sources give no X2).
MACHINES = [
    Machine(1, H=23.64, D=2.0, xd=0.1460, xdp=0.0608, xq=0.0969, xqp=0.0969, Td0p=8.96, Tq0p=0.310, x2=0.0608),
    Machine(2, H=6.40, D=2.0, xd=0.8958, xdp=0.1198, xq=0.8645, xqp=0.1969, Td0p=6.00, Tq0p=0.535, x2=0.1198),
    Machine(3, H=3.01, D=2.0, xd=1.3125, xdp=0.1813, xq=1.2578, xqp=0.2500, Td0p=5.89, Tq0p=0.600, x2=0.1813),
]

# Published load-flow solution, Anderson & Fouad Fig. 2.18 (|V| pu, angle deg), used as a test oracle.
PUBLISHED_PF = {
    1: (1.040, 0.0),
    2: (1.025, 9.3),
    3: (1.025, 4.7),
    4: (1.026, -2.2),
    5: (0.996, -4.0),
    6: (1.013, -3.7),
    7: (1.026, 3.7),
    8: (1.016, 0.7),
    9: (1.032, 2.0),
}
PUBLISHED_GEN = {1: (0.716, 0.270), 2: (1.630, 0.067), 3: (0.850, -0.109)}

# Zero-sequence data. ASSUMPTION: lines Z0 = 3*Z1 (typical X0/X1 ~ 3 for overhead transmission
# lines) and B0 = 0.6*B1; generator step-up transformers are delta (generator side) / grounded wye
# (HV side), so in the zero-sequence network each is its leakage reactance from the HV bus to ground.
Z0_OVER_Z1 = 3.0
B0_OVER_B1 = 0.6


def wscc9() -> Case:
    return Case(
        n_bus=9,
        branches=list(BRANCHES),
        load={5: 1.25 + 0.50j, 6: 0.90 + 0.30j, 8: 1.00 + 0.35j},
        gen_p={2: 1.63, 3: 0.85},
        v_set={1: 1.040, 2: 1.025, 3: 1.025},
        slack=1,
        machines=list(MACHINES),
    )
