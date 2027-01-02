# Design notes

## What it does

`grid-protection-sim` simulates protection and control of a small transmission grid, the WSCC 3-machine
9-bus system, on one PC. A phasor-domain simulator drives twelve numerical line relays (distance, POTT,
residual overcurrent, breaker failure) and an undervoltage relay, and a dq-controlled STATCOM supports
bus 5, which has the largest load and the lowest voltage. Relay messages are encoded as real IEC 61850 GOOSE frames, plant data is served over
MMS and DNP3 between local processes, and each protocol path is checked against an independent decoder or
reference. All grid behaviour is simulated from published case data (Anderson & Fouad, Sauer & Pai); no
measured grid data and no physical devices are involved.

## How it works

```mermaid
flowchart LR
  PF["power flow<br/>powerflow.py"] --> SIM["phasor simulator<br/>simulator.py + statcom.py"]
  SIM -- "phasors -> 16 samples/cycle" --> DFT["DFT estimator<br/>elements.py"]
  DFT --> IED["line / 27 IEDs<br/>scheme.py"]
  IED -- "trip" --> BRK["breakers (50 ms)"] --> SIM
  IED <-- "GOOSE frames<br/>goose/codec.py, publisher.py" --> IED
  IED --> SOE["SOE CSV, pcap"]
  SIM --> FEED["2 ms data feed<br/>feed.py"]
  FEED --> MMS["MMS servers<br/>mms/server.py"]
  FEED --> DNP["DNP3 outstation<br/>dnp3/stack.py"]
  SC["static short circuit<br/>shortcircuit.py"] --> REACH["reach / security / 51N sweep<br/>s08"]
  SCL["SCD writer/reader<br/>scl.py"] -.-> MMS
```

1. **Power flow** ([`gridprot/power/powerflow.py`](../gridprot/power/powerflow.py),
   case data in [`gridprot/power/case9.py`](../gridprot/power/case9.py)): Newton-Raphson; its solution
   initialises the machines, exciters and STATCOM.
2. **Network and faults** ([`gridprot/power/network.py`](../gridprot/power/network.py)): positive, negative
   and zero-sequence admittance matrices; a fault on a line splits the line into two pi sections with an
   internal fault node; unbalanced faults are represented by a sequence-network shunt in the positive-sequence
   network.
3. **Dynamics** ([`gridprot/power/simulator.py`](../gridprot/power/simulator.py)): two-axis machines with
   IEEE DC1 exciters, Heun integration with a fixed step of 1/(60 x 16 x 20) s, so every 20th step is a relay
   sample. The STATCOM ([`gridprot/power/statcom.py`](../gridprot/power/statcom.py)) is an averaged VSC with
   PLL, dq current loops, an AC-voltage loop with droop and a DC-link loop.
4. **Relays** ([`gridprot/protection/elements.py`](../gridprot/protection/elements.py),
   [`gridprot/protection/scheme.py`](../gridprot/protection/scheme.py)): phasors are turned back into sampled
   waveforms and re-estimated with a full-cycle DFT, so relay timing includes filter delay. Each line IED
   runs six mho loops (zone 1 and zone 2), POTT, 51N and 50BF; trips go to a breaker model and to the SOE.
5. **GOOSE** ([`gridprot/comms/goose/`](../gridprot/comms/goose/)): ASN.1 BER encoder/decoder, the
   retransmission state machine, and a pcap writer. Inside the simulation frames are delivered after a fixed
   3 ms delay; in [`scenarios/s09_goose_live.py`](../scenarios/s09_goose_live.py) one publisher and two
   subscriber processes exchange the same frames over UDP on 127.0.0.1.
6. **SCADA** ([`gridprot/comms/feed.py`](../gridprot/comms/feed.py)): a simulation run is resampled to a
   2 ms feed, served by libiec61850 MMS servers ([`gridprot/comms/mms/server.py`](../gridprot/comms/mms/server.py),
   optional dependency) and by an own DNP3 outstation ([`gridprot/comms/dnp3/`](../gridprot/comms/dnp3/)).
7. **Static studies** ([`gridprot/protection/shortcircuit.py`](../gridprot/protection/shortcircuit.py)):
   generators as E' behind X'd; used for the reach sweep, zone-1 security, load encroachment and 51N
   coordination in [`scenarios/s08_reach_coordination.py`](../scenarios/s08_reach_coordination.py).
   The 51N coordination study's time settings (TMS 0.10 and 0.25) are separate from the simulated relays'
   setting (TMS 0.30).
8. **SCL** ([`gridprot/comms/scl.py`](../gridprot/comms/scl.py)): writes and reads
   [`scl/grid_protection.scd`](../scl/grid_protection.scd) from the same data-model description
   ([`gridprot/comms/iedspec.py`](../gridprot/comms/iedspec.py)) that the MMS servers and GOOSE publishers use.

[`scenarios/run_all.py`](../scenarios/run_all.py) runs studies `s01`-`s12` and writes [`results/`](../results/).

## Key equations

**Full-cycle DFT phasor** (`DftEstimator` in `elements.py`), $N = 16$ samples per cycle, $x[n]$ the newest
$N$ samples, $X$ the RMS phasor:

$$X = \frac{\sqrt{2}}{N} \sum_{n=0}^{N-1} x[n]\, e^{-j 2\pi n / N}$$

**Mho comparator** (`mho_operates` in `elements.py`). $Z_r$ zone reach, $V$ and $I$ the loop voltage and
current, $V_{pol}$ the memory-polarised positive-sequence voltage rotated to the loop (`POL_ROT`). The zone
operates when

$$\mathrm{Re}\left\{ (Z_r I - V)\, \overline{V_{pol}} \right\} > 0$$

**Residual compensation for ground loops** (`loop_quantities` in `elements.py`, `LineIED.k0` in `scheme.py`).
$Z_1$, $Z_0$ positive and zero-sequence line impedance, $3I_0 = I_A + I_B + I_C$:

$$k_0 = \frac{Z_0 - Z_1}{3 Z_1}, \qquad I_{AG} = I_A + k_0 \cdot 3I_0$$

so $V_A / I_{AG}$ equals $Z_1$ times the distance to a bolted single-line-to-ground fault.

**IEC 60255-151 inverse time** (`iec_trip_time`, `InverseTimeOC` in `elements.py`). $M = I/I_s$ multiple of
pickup, TMS time multiplier, $(k, \alpha) = (0.14, 0.02)$ for standard inverse:

$$t = \mathrm{TMS} \cdot \frac{k}{M^{\alpha} - 1}, \quad M > 1$$

The dynamic element integrates $\sum \Delta t / t(M)$ and operates at 1.

**Single-line-to-ground fault shunt** (`Network` in `network.py`). $Z_2$, $Z_0$ Thevenin impedances at the
fault node, $R_f$ fault resistance; the shunt $Y_f = 1/(Z_2 + Z_0 + 3R_f)$ in the positive-sequence network
gives the classical fault current

$$I_f = 3 I_1 = \frac{3 V_{pre}}{Z_1 + Z_2 + Z_0 + 3 R_f}$$

**STATCOM inner current loop** (`StatcomParams.kp_i`, `ki_i` in `statcom.py`). $L$, $R$ coupling reactor,
$\tau_i$ the target closed-loop time constant; the PI zero cancels the reactor pole:

$$k_p = \frac{L}{\tau_i}, \quad k_i = \frac{R}{\tau_i} \;\Rightarrow\; \frac{i}{i_{ref}} \approx \frac{1}{\tau_i s + 1}$$

**AC-voltage loop with droop** (`deriv` and `ki_v` in `statcom.py`). $V_m$ filtered PCC voltage magnitude,
$i_q$ reactive current (capacitive positive), $D$ droop, $X_{th}$ Thevenin reactance at the PCC,
$\omega_c$ target crossover:

$$i_{q,ref} = \frac{k_{i,v}}{s}\left(V_{ref} - V_m - D\, i_q\right), \qquad k_{i,v} = \frac{\omega_c}{X_{th} + D}$$

**DC link** (`deriv` in `statcom.py`). $H_{dc}$ stored energy over rating, $P_{conv}$ converter AC power:

$$2 H_{dc}\, v_{dc} \frac{d v_{dc}}{dt} = -P_{conv} - P_{loss}$$

## Design choices

- **Phasor (RMS) simulation over EMT**, because the questions here (relay timing, STATCOM loops up to tens of
  Hz, electromechanical swings) are inside phasor bandwidth and a full scenario runs in seconds in Python.
  The cost: no DC offset, CT saturation or switching ripple.
- **Synthesised waveforms plus a DFT instead of feeding phasors straight to the relays**, because the
  one-cycle filter transient is a large part of a numerical relay's operate time.
- **Sequence-network fault shunts instead of a three-phase network model**, because one positive-sequence
  solve per step stays cheap and the negative/zero-sequence voltages follow in closed form.
- **Own GOOSE and DNP3 codecs, library MMS**: the two compact encodings are written from the standards and
  checked against libiec61850 (GOOSE) and published CRC check values and frames (DNP3); MMS is large enough
  that the library is used directly, as an optional GPLv3 dependency.
- **GOOSE over UDP loopback instead of raw Ethernet**, because raw sockets need root; the frames are
  unchanged Ethernet frames carried as UDP payloads.
- **One data-model description for SCD, MMS and GOOSE** ([`iedspec.py`](../gridprot/comms/iedspec.py)),
  so the logical nodes and data objects in the SCL file stay the same as the servers'; a test regenerates the SCD and compares bytes.
- **Pole-zero cancellation and integral-plus-droop tuning** for the STATCOM, because it gives closed-form
  gains whose margins can be checked against linear models (`gridprot/power/loops.py`) and against a
  small-signal injection in the nonlinear simulation.

## Limits and assumptions

- Simulation only, on one PC; no physical relays, merging units or substation network.
- Phasor model at nominal frequency: no EMT effects, no CT/VT models, no harmonics.
- Machine and exciter data from Sauer & Pai Example 7.1; assumed damping D = 2 pu, X2 = X'd, no governors,
  no exciter saturation, constant-impedance loads, Z0 = 3 Z1 for lines.
- Averaged STATCOM with positive-sequence control only and no converter blocking.
- No power-swing blocking, loss-of-potential supervision or reclosing, and no current-reversal or weak-infeed
  logic in POTT.
- 50BF trips line breakers. Step-up transformer breakers are not modelled, so a stuck breaker at bus 4, 7 or 9
  leaves the generator feeding the fault; buses 5, 6 and 8 are isolated when the STATCOM is out of service.
  The STATCOM's breaker is not modelled either, so in service it can keep feeding a fault at bus 5.
- GOOSE subscribers do not check the simulation flag, the quality bits or confRev.
- In-simulation GOOSE delay is a fixed 3 ms assumption, not a measured network latency.
- Live latencies (GOOSE, MMS, DNP3) are Python processes on loopback from a single run; they change run to
  run and say nothing about an Ethernet LAN.
- Static security sweep: 3300 relay evaluations on a discrete grid of fault positions (5-95 % of each line),
  not an exhaustive search.
- DNP3 is a subset (no secure authentication, unsolicited responses or controls); the SCD does not
  yet pass the 2007B schema (order of the `Inputs` element), and its fault-direction and health enumerations do
  not use the standard values.

## Where the numbers come from

| Headline result | Script | Output file |
|---|---|---|
| Power flow within 0.0004 pu / 0.035 deg of the published solution | [`s01_powerflow.py`](../scenarios/s01_powerflow.py) | [`powerflow.json`](../results/powerflow.json) |
| \|V5\| 0.5 s after load step: 0.9325 pu without, 0.9826 pu with STATCOM | [`s02_statcom_loadstep.py`](../scenarios/s02_statcom_loadstep.py) | [`statcom_loadstep.json`](../results/statcom_loadstep.json) |
| Post-clearing minimum \|V5\|: 0.8483 pu without, 0.9715 pu with STATCOM | [`s03_fault_voltage_support.py`](../scenarios/s03_fault_voltage_support.py) | [`fault_voltage_support.json`](../results/fault_voltage_support.json) |
| SLG at 90 % of L5-7 cleared in 63.54 ms (POTT) vs 363.54 ms (step distance) | [`s04_pott_and_security.py`](../scenarios/s04_pott_and_security.py) | [`pott_and_security.json`](../results/pott_and_security.json) |
| 50BF at 163.54 ms, fault isolated at 216.56 ms (stuck breaker at bus 8) | [`s05_breaker_failure.py`](../scenarios/s05_breaker_failure.py) | [`breaker_failure.json`](../results/breaker_failure.json) |
| 27 load shedding 637.5 ms after inception without STATCOM, none with it | [`s06_undervoltage.py`](../scenarios/s06_undervoltage.py) | [`undervoltage_27.json`](../results/undervoltage_27.json) |
| Loop margins, e.g. AC-voltage loop 9.11 Hz / 67.1 deg | [`s07_control_loops.py`](../scenarios/s07_control_loops.py) | [`control_loops.json`](../results/control_loops.json) |
| Zone-1 reach 78-79 %, 0 zone-1 operations in 3300 evaluations, 51N CTI 0.396 s | [`s08_reach_coordination.py`](../scenarios/s08_reach_coordination.py) | [`reach_coordination.json`](../results/reach_coordination.json) |
| All 223 GOOSE frames in three distinct captures agree with libiec61850 (the file lists 306: it also checks the no-STATCOM capture, identical to the STATCOM one); 0 lost in the live test | [`s09_goose_live.py`](../scenarios/s09_goose_live.py) | [`goose_live.json`](../results/goose_live.json) |
| MMS logical nodes and data objects match the SCD; 574 of 576 reads consistent | [`s10_mms.py`](../scenarios/s10_mms.py) | [`mms.json`](../results/mms.json) |
| DNP3: 6 of 6 binary and 553 of 553 analog events delivered | [`s11_dnp3_scada.py`](../scenarios/s11_dnp3_scada.py) | [`dnp3_scada.json`](../results/dnp3_scada.json) |

The deterministic studies (`s01`-`s08`, `s12`) reproduce the committed files exactly; the live-process
studies (`s09`-`s11`) change from run to run in their timings and in counts that depend on timing (for
example the number of MMS reads in the polling window).
[`tests/test_readme_numbers.py`](../tests/test_readme_numbers.py) checks the README figures against these files.
