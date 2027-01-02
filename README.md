# grid-protection-sim

Simulation of transmission-grid protection and control on the WSCC 3-machine 9-bus system: a
dq-controlled STATCOM at the most heavily loaded bus, numerical distance/overcurrent/undervoltage/breaker-failure
relays, IEC 61850 GOOSE and MMS messaging between IED processes, and a DNP3 SCADA poll, checked with
tests and with independent decoders.

Headline results: POTT over GOOSE clears a 90 % SLG fault in **63.54 ms** vs 363.54 ms with step distance;
the STATCOM holds bus 5 at or above 0.9715 pu after a cleared three-phase fault (0.8483 pu without);
every GOOSE frame in three distinct captures (223 frames) matches libiec61850's decode; **0** zone-1 operations in 3300 out-of-zone evaluations.

![one-line animation of a relay-cleared fault](results/fault_onelines.gif)

## Architecture

```mermaid
flowchart LR
  subgraph SIM["phasor simulator (Python, dt = 52 us)"]
    G["3 two-axis machines + DC1 exciters"] --- N["9-bus network, Y1/Y2/Y0, fault shunts"]
    S["STATCOM at bus 5: PLL, dq current loops, AC-V and DC-V loops"] --- N
  end
  N -- "waveforms, 16 samples/cycle" --> R["12 line IEDs + 27 IED: DFT, 21 mho, POTT, 51N, 50BF, SOE"]
  R -- "trip, 50 ms breaker" --> N
  R <-- "GOOSE frames (BER), pcap" --> R
  SIM -- "2 ms feed" --> M["MMS servers (libiec61850)"]
  SIM -- "2 ms feed" --> D["DNP3 outstation"]
  M <-- "MMS/TCP" --> C["MMS client"]
  D <-- "DNP3/TCP" --> MA["DNP3 master"]
  P["GOOSE publisher process"] -- "frames in UDP, 127.0.0.1" --> SU["2 subscriber processes"]
  SCL["scl/grid_protection.scd"] -.-> M
```

| Layer | Implementation | Independent check |
|---|---|---|
| Power flow | Newton-Raphson | published Anderson & Fouad solution; PYPOWER |
| Dynamics | two-axis machines, IEEE DC1 exciters, averaged VSC STATCOM | flat-start equilibrium, linear loop models |
| Faults | 3-phase, SLG, LL via sequence-network fault shunt | closed-form SLG current 3V/(Z1+Z2+Z0) |
| Relays | 21 mho (6 loops, memory polarised), POTT, 51N (IEC 60255-151), 27, 50BF, full-cycle DFT | IEC formulas, static reach sweep |
| GOOSE | own ASN.1 BER encoder/decoder, retransmission state machine, pcap writer | every simulated frame parsed by libiec61850 |
| MMS | libiec61850 1.5.2 server/client (optional PyPI wheel `pyiec61850`, GPLv3) | directory vs SCD file |
| SCL | SCD writer/reader from one data-model description | consistency tests |
| DNP3 | own link (CRC per block) / transport / application codec, TCP outstation + master | CRC-16/DNP check value, published frame, bit-flip test, transitions within 2 ms of the SOE |

## Results

Numbers come from `results/*.json` written by `scenarios/run_all.py`; `tests/test_readme_numbers.py`
checks the README against them. Live-process timings (GOOSE, MMS, DNP3) are from one run and vary run to run.

### Power flow (`results/powerflow.json`)

- Matches the published Anderson & Fouad solution within **0.0004 pu** and **0.035 deg** (published values are
  rounded to 0.001 pu / 0.1 deg) and PYPOWER to machine precision.
- Bus 5 (125 MW, the largest load, and the lowest voltage): Thevenin impedance behind X'd **0.1109 pu**, **901.7 MVA** short-circuit level,
  **9.02** times the 100 MVA STATCOM rating.

### STATCOM voltage support

Load step +60 MW / +40 Mvar at bus 5 (`results/statcom_loadstep.json`):

| | without STATCOM | with STATCOM |
|---|---|---|
| \|V5\| 0.5 s after the step | 0.9325 pu | 0.9826 pu |
| \|V5\| at 2 s | 0.9519 pu | 0.9831 pu |
| reactive current 10 % / 90 % of final | - | 8.333 ms / 29.167 ms |
| iq overshoot / 2 % settling | - | 7.125 % / 178.125 ms |

Three-phase fault on line 5-7, 30 % from bus 5, cleared by the relays (`results/fault_voltage_support.json`):

| | without STATCOM | with STATCOM |
|---|---|---|
| relay trip, both ends / fault cleared | 12.5 ms / 62.5 ms | 12.5 ms / 62.5 ms |
| minimum \|V5\| after clearing | 0.8483 pu | 0.9715 pu |
| time with \|V5\| < 0.9 pu after clearing | 524.0 ms | 0.0 ms |
| reactive current reaches 0.9 pu | - | 13.54 ms after inception |
| DC-link range | - | 0.956-1.0897 pu |

With the STATCOM, |V5| overshoots to **1.075 pu** at clearing while the capacitive current ramps down.
No relay other than the two on line 5-7 tripped during the following power swing.

![fault voltage support](results/fault_voltage_support.png)

27 undervoltage load shedding at bus 5 for the same fault (setting chosen for this study: 0.90 pu, 0.40 s;
`results/undervoltage_27.json`): without the STATCOM it trips **637.5 ms** after inception and sheds the
125 MW load; with the STATCOM it does not pick up after clearing.

### Control loops (`results/control_loops.json`)

| Loop | crossover | phase margin | gain margin |
|---|---|---|---|
| inner current (delay as lag) | 39.74 Hz | 87.1 deg | inf |
| inner current (Pade, 1.5 Td) | 39.79 Hz | 85.7 deg | 26.5 dB |
| AC voltage (X_th 0.107 pu) | 9.11 Hz | 67.1 deg | 22.1 dB |
| AC voltage (Pade, 1.5 Td) | 9.12 Hz | 67.0 deg | 21.5 dB |
| DC voltage | 9.5 Hz | 65.2 deg | 38.0 dB |
| PLL | 31.07 Hz | 65.5 deg | inf |

- Inner loop on a stiff grid: 63 % rise in **4.02 ms** (design time constant 4 ms).
- Small-signal injection on the voltage reference in the full nonlinear simulation (2-40 Hz) agrees with the
  linear closed-loop model within 0.65 dB and 3.2 deg (`control_loops_injection.png`).
- With fixed gains the AC-voltage loop phase margin falls from **77.3 deg** at SCR 20 to **41.3 deg** at SCR 3.33.

### Protection

- SLG fault at 90 % of line 5-7: cleared in **63.54 ms** with POTT over GOOSE vs **363.54 ms** with step
  distance (`results/pott_and_security.json`).
- Breaker failure (52_L78_B8 stuck): 50BF at **163.54 ms**, GOOSE received at the bus-8 neighbour at
  **166.56 ms**, fault isolated at **216.56 ms** (`results/s05_soe_breaker_failure.csv`). Buses 5, 6 and 8 have only
  lines and loads in this study (no STATCOM), so tripping the neighbouring line breakers isolates them. At buses
  4, 7 and 9 the generator step-up transformer also feeds the fault, and its breaker is not modelled. The
  STATCOM's breaker is not modelled either, so when it is in service it can keep feeding a fault at its own bus.
- Static reach sweep, 12 terminals x 3 fault types: bolted zone-1 reach **78-79 %** (setting 80 %);
  **57-76 %** with 10 ohm fault resistance.
- **0** zone-1 operations in **3300** evaluations of the 10 terminals of the other lines for faults at
  5-95 % of each line (static model; 900 each at nominal load, with 1 pu STATCOM infeed at bus 5 and at
  150 % load, plus 600 SLG/LL with 10 ohm fault resistance); zone 2 covers 99 % of every line for bolted faults; no zone-2 operation at 150 % load (load impedance at least **4.7** x zone-2 reach).
- 51N coordination (IEC SI; L4-6 primary TMS 0.1, L6-9 backup TMS **0.25**): minimum coordination interval
  **0.396 s** (required 0.3 s). The 51N coordination study's time settings (TMS 0.10 and 0.25) are separate
  from the simulated relays' setting (TMS 0.30).

![R-X diagram](results/rx_IED_L57_B5.png) ![51N coordination](results/coordination_51N.png)

### IEC 61850 GOOSE and MMS

- All **223** simulated GOOSE frames in three distinct captures parsed by libiec61850 with the same stNum, sqNum, TAL, confRev and
  Boolean data as our decoder. `results/goose_live.json` lists 306 of 306, because it also checks the
  no-STATCOM capture, which is identical to the STATCOM one.
- Live publisher + 2 subscriber processes, 400 state changes, frames as UDP payloads on 127.0.0.1: **0** lost;
  event-to-decode latency median **0.269 ms** / **0.295 ms**, p99 **3.043 ms** / **4.026 ms** (Python under WSL2).
- Measured retransmission gaps after an event: 1.72, 3.96, 8.68, 16.25, 34.66, 64.21, 129.46, 256.42, 512.48, 1000.01 ms (nominal 2, 4, 8 ... 512, 1000 ms).
- MMS (`results/mms.json`): the logical nodes and data objects of both servers match the SCD; **574 of 576** reads returned a value the
  server published in the request window (2 fell just outside the 5 ms matching window); read round trip
  median **0.487 ms**.

### DNP3 SCADA (`results/dnp3_scada.json`)

Outstation process replaying the fault (24 binary, 12 analog points), master polling class 1/2/3 every 50 ms:
all **6** breaker/trip transitions arrived as class-1 events, time-stamped on the 2 ms feed (1.5 to 1.9 ms after the relay SOE entry),
**553 of 553** analog events were delivered, final static values matched, and the restart IIN was cleared.

## How to run

Linux (tested on Ubuntu 24.04 under WSL2), Python 3.12:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-iec61850.txt              # optional: libiec61850 (GPLv3), see below
PYTHONPATH=. pytest -q                              # unit, regression and results checks
cd scenarios && PYTHONPATH=.. python run_all.py     # all studies, 2-4 minutes
```

The GOOSE/MMS/DNP3 studies (`s09`-`s11`) use local ports 10102-10103, 20020, 30101-30102 on 127.0.0.1.
`results/*.pcap` open in Wireshark (time stamps are simulation time).

## Design decisions and trade-offs

[Design notes](docs/DESIGN_NOTES.md): pipeline, key equations, design choices and where each number comes from.

- **Phasor simulation, not EMT**: covers electromechanical dynamics, control loops up to tens of Hz and
  protection logic/timing; no DC offset, CT saturation, harmonics or switching ripple.
- **Relays see synthesised waveforms** re-estimated with a full-cycle DFT, so timing includes the filter delay.
- **Unbalanced faults by sequence-network shunts**, with phase quantities rebuilt for the relays.
- **Own GOOSE and DNP3 codecs, library MMS**, each checked against an independent implementation or reference.
- **GOOSE over UDP loopback** because raw Ethernet needs root; in the power simulation GOOSE uses a fixed 3 ms delay.

## Assumptions

Sources: network/loads/dispatch from Anderson & Fouad (2003) Fig. 2.18; machine and DC1 exciter data from
Sauer & Pai (1998) Example 7.1. Assumed: damping D = 2 pu, X2 = X'd, no exciter saturation, no governors;
Z0 = 3 Z1, B0 = 0.6 B1, delta/grounded-wye step-up transformers, constant-impedance ungrounded loads;
STATCOM 100 MVA, X 0.15 pu, R 0.005 pu, 0.5 % losses, DC-link energy 10 ms, delay 200 us, current-loop
time constant 4 ms, 3 % droop, 1 pu current limit, positive-sequence control only; 50 ms breakers;
relay settings as listed in `gridprot/protection/scheme.py`.

## Scope and limitations

- Simulation on one PC: no physical IEDs and no substation network; Wireshark/tshark not available (no admin rights).
- Phasor model: no EMT effects, no CT/VT models, nominal-frequency phasors.
- Averaged STATCOM without converter blocking; its current briefly reaches 1.015 pu in the fault.
- No power-swing blocking, loss-of-potential supervision, reclosing, or POTT current-reversal/weak-infeed logic.
- GOOSE subscribers do not check the simulation flag, the quality bits or confRev.
- Live latencies are Python processes on loopback, not an Ethernet LAN.
- SCL file does not yet pass the 2007B schema (order of the `Inputs` element), and its fault-direction and health
  enumerations do not use the standard values; DNP3 is a subset (no secure authentication, unsolicited responses
  or controls).
- The DNP3 outstation serves one client at a time, with no idle timeout. It drops a client if a
  response cannot be handed to the network within 0.2 s because its buffers are full.

## Next steps

EMT cross-check of the STATCOM and DFT transients; power-swing blocking; negative-sequence current control;
GOOSE on raw Ethernet captured with tshark.

## Third-party software

numpy, scipy, matplotlib, python-control, PYPOWER (test oracle), pytest, ruff.

libiec61850 (MZ Automation, **GPLv3**) is an **optional** dependency, installed from PyPI as the
`pyiec61850` wheel (`requirements-iec61850.txt` or the `iec61850` extra in `pyproject.toml`). No
libiec61850 code is copied into this repository; `gridprot` imports it lazily, only in
`gridprot/comms/mms/server.py` (MMS servers/client for `s10_mms.py`) and
`gridprot/comms/goose/libiec_check.py` (independent decoder of our GOOSE frames). Without it the
libiec61850 tests are skipped, `run_all.py` skips the MMS study and `s09` records the cross-check as skipped.

## License

MIT, see [LICENSE](LICENSE).
