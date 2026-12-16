# Quad-FC Rev B prototype acceptance criteria

Status: proposed for Step 0 approval, 8 December 2026. No technical phase starts until the user approves these criteria. Approval locks this file. Later changes require explicit user authorization.

## Baseline and evidence labels

- **VERIFIED** — Reading the saved KiCad 10.0.8 report found 28 unconnected items and six hole-clearance errors. These describe the saved layout study. Phase 1 reruns DRC against the working board before fixing it. Source: `evidence/layout-drc.json`.
- **VERIFIED** — The current CAD tree has a PCB and project file and no KiCad schematic. Phase 1 includes capturing an editable schematic and verifying its parity with the PCB.
- **ESTIMATED** — The existing behavioral SPICE model gave a 3.215 V core minimum during the 650 µs dip. It did not keep the peripheral rail up. Source: `evidence/power/results.csv`. These historical cases can be used for development and regression only. They are ineligible as independent final evaluation evidence.
- **ASSUMED** — All numerical engineering limits below are proposed. A manufacturer requirement that is stricter applies. Any conflict with a locked requirement stops work pending a decision.
- **VERIFIED** on a tool result describes what was run and measured. Predictions produced by a verified simulation run remain **ESTIMATED**. A flight model based on assumed hardware is **ESTIMATED — ASSUMED-MODEL**.

## Fixed requirements and inputs

Keep the 46 × 46 mm maximum outline, 30.50 × 30.50 mm M3 mounting pattern, first bench setting of 1 kHz with bidirectional DShot300, an isolated nominal 330 µF reservoir, a keyed four-wire ELRS/CRSF receiver port and a separate GNSS port. Reservoir capacitance may change only through the comparison and with user approval, as may any other fixed requirement. The prototype order decision remains with the user.

| Input | ASSUMED working basis | Who confirms before the relevant gate |
| --- | --- | --- |
| Battery cell count, chemistry | 4S–6S standard LiPo, 16.8–25.2 V full charge. External regulated 5 V BEC feeds the FC. | User supplies exact pack/cell count before power qualification. |
| Frame | 6–8 in refers to propeller diameter. Existing 30.5 mm stack is the working mounting footprint. | User supplies frame model or measured stack envelope and USB/connector access. |
| ESC and protocol | External 4-in-1 with bidirectional DShot300 and 3.3 V-compatible signals. Current rating and connector pinout are unknown. | User supplies exact ESC model, firmware/protocol and current rating. Verify against vendor pinout. |
| Motors and propellers | Four brushless motors. KV, motor model, exact propeller diameter/pitch and blade count are unknown. | User supplies motor model/KV and propeller model or size/pitch. |
| Expected current | No motor/ESC current rating inferred. Distinguish total pack current, ESC per-channel current and accessory/core load. | User supplies expected continuous and peak pack or motor current, or authorizes deriving a bounded estimate from the exact selected hardware data. |
| BEC, receiver and GNSS | Regulated 5 V BEC, external ELRS/CRSF receiver such as RP3 V2, and separate GNSS such as Holybro M10. Models are candidates. | User supplies existing models or delegates candidate selection. Use the selected devices’ limits at the simulation and BOM gates. |
| Reservoir interpretation | Existing 330 µF hold-up capacitor is at the input of the 3.3 V regulator, after the isolation stage. | User confirms this meaning of an isolated reservoir “on the 3.3 V rail,” or specifies a capacitor directly on the 3.3 V output. |
| Fabricator and assembly | Four-layer FR-4, nominal 1.60 mm, one-sided assembly, candidate JLCPCB capability set for initial DFM only. | User names the intended fab/assembly service or approves candidate selection. Release uses that service’s actual stack-up. |
| Timing evidence | An H743 development board with source-matched bench firmware may be needed to corroborate the timing bound. A specific board and instrument availability are unconfirmed. | User confirms available bench hardware or agrees to a documented analytical worst-case method before locking the plan. |

Optional magnetometer, VTX, analog video/OSD and camera functions receive explicit scope decisions in Phase 2. Use external GNSS/compass integration as a candidate if the user wants a magnetometer. Do not infer that an onboard magnetometer or a video circuit is required.

## Phase 1 — Close and verify the design

Capture the circuitry in KiCad, reconcile every connector pin and schematic net, resolve the 28 stored opens and six USB clearance errors, then route and review the complete board. Check the selected USB receptacle manufacturer land pattern before modifying its footprint. Build a self-contained project whose editable design is the released source of truth.

**Gate**

- Fresh KiCad ERC with **0 errors**, PCB DRC with **0 errors** and **0 unconnected items**, and schematic–PCB parity with **0 discrepancies**. Use normal rule checking, full board connectivity and refilled zones. Record every warning and disposition. The baseline violations receive no rule exclusions or waived shorts.
- Outline bounding box ≤ **46.00 × 46.00 mm**. Four M3-compatible mounting sites with centres on a **30.50 × 30.50 mm** square, ±**0.05 mm** CAD position tolerance. Match hole diameter to selected M3 mounting hardware and review actual drill/courtyard/connector access against the frame. Verify from exported geometry.
- Proposed board-level rule floors pending fabrication service selection are **0.15 mm** minimum trace width and copper spacing, **0.30 mm** minimum nominal via drill with **0.55 mm** via pad, **0.20 mm** non-plated hole-to-copper clearance and **0.50 mm** copper-to-edge clearance. Use any stricter requirements for the selected process. No local relaxation to make a violation disappear.
- Paste the actual KiCad reports at the gate. Preserve the verbatim ERC/DRC/parity outputs and dimension readback alongside the source.

## Phase 2 — Audit requirements and obtain approval

Create the requested table covering MCU/timer/DMA, IMU and mounting, barometer, magnetometer, storage, USB/boot/reset/SWD, motor outputs, voltage and current sensing, power, line protections, spare UARTs, status outputs, optional video functions, ground/decoupling strategy, and test points. Make agreed changes in schematic and PCB. Re-run Phase 1 when geometry, rules or nets change.

**Gate**

- **100%** of listed requirements get exactly one substantive status of present, added or omitted with justification. **0** blanks and **0** required functions omitted. Every present/added row has a schematic reference and evidence path. Every optional omission has an explanation.
- Resource evidence shows **4** simultaneous bidirectional DShot outputs and at least **1** assignable spare timer-capable output resource, with no conflict in the selected DMA plan. Keep at least **1** spare externally accessible UART after assigning CRSF and GNSS. Confirm the intended status indicator, buzzer connection and bench recovery path according to the signed-off table.
- Verify accessible test points for **GND, 5 V input, isolated core input, 3.3 V, IMU rail, NRST, SWDIO, SWCLK and four motor outputs**. Verify keyed polarity and pin order for each external connector.
- Review **100%** of exposed power and signal interfaces for polarity, overcurrent and transient/ESD coverage against documented faults and component limits. Explicitly justify interface-specific protection choices. Complete the Phase 1 gate again after changes.
- Stop for user approval of the audit before Phase 3.

## Phase 3 — Evaluate against the locked comparison

Compare Rev B and at least **two** alternatives under the exact same input waveforms, load envelopes, temperature/component draws and reporting metrics. Candidate alternatives are the shared-rail baseline and an isolated Schottky/reservoir branch. Log wins, losses and ties. Segregate tuning traces and random seeds from the final reporting set. Commit the test generator, frozen topology, limits and final case manifest before running the final cases. If a reported case leads to redesign, retire it to the regression set and evaluate the frozen revision with a fresh, equivalently scoped holdout set.

**Power gate**

- Each design gets the deterministic corners and at least **512 independent holdout tolerance draws**, plus any development cases kept separately. Sweep at least **−10 °C, 25 °C and 70 °C** and use component tolerance limits for capacitance, ESR, current limit and dropout. Choose distributions from authoritative data or use a conservative, documented envelope.
- Required cases cover cold/slow/fast start, steady min/max declared load, simultaneous receiver/GNSS load step, motor-load transients propagated through the chosen ESC/BEC, and **200 µs and 650 µs** dips. Proposed input dip envelope is **0.8 V** for the stated duration with **5 µs** edges at the FC’s 5 V input, plus the declared BEC/motor transient envelope. Pre-dip nominal FC input range is **4.90–5.10 V**. Use the selected transient waveform data if stricter.
- After power-good, require core **3.185–3.415 V** for a **50 mV** margin inside the existing 3.135–3.465 V design limits. Require the IMU rail ≥ **3.15 V** and ≤ **3.415 V**, with ≤ **5 mV peak-to-peak** settled ripple in the declared measurement band. For receiver and GNSS supply rails, use the narrower of **4.80–5.10 V** and the confirmed component range with **100 mV** margin at each end. Check both rails explicitly during required dips and load transients.
- Confirm at least **25%** available continuous-current headroom above worst steady-state demand at the relevant temperature. Provisional minimum load cases are **340 mA core**, **200 mA receiver branch** and **200 mA GNSS branch**, or larger if selection requires it. Use startup and transient limits separately. During startup, outputs must remain safe until rails are in bounds and recovery restores disarmed state.
- Treat deliberate interface shorts, reverse polarity and sustained input loss as fault cases with separate outcomes. No valid nonzero motor command during reset or a fault that invalidates control. Scope the fault-current/energy and demonstrate that unaffected domains stay within their documented bounds for the required ride-through or enter a safe disarmed state. Use at least **one** intentionally failing control to validate the checker. A rail that browns out during a required operating dip fails even if firmware later disarms. Require **0** violations on required runs for the proposed release design. Alternatives can fail and must still be reported. Invalid, aborted or partial simulations fail the evidence check.
- Re-run the boundary cases at **half the maximum timestep**. Require voltage-minimum changes ≤ **5 mV** and unchanged pass/fail. Recompute metrics from saved traces.

**Signal-integrity gate**

- DShot300 on **4** motor outputs, at minimum/maximum supply, load and selected harness length, with transmitter and receiver levels checked in both directions. Bit period **3.333 µs ±10%**, nominal active pulse widths **1.250 µs** and **2.500 µs ±10%**, or tighter selected ESC limits. Check logic thresholds, over/undershoot against actual pin limits, and **0** decoded CRC/turnaround errors across at least **10,000** mixed patterns in each worst-case modeled corner.
- USB full speed **12 Mbit/s**. Target **90 Ω differential ±10%** on the fab’s actual proposed stack-up and **≤0.50 mm** intra-pair mismatch. Model the chosen connector, ESD part, cable/loading and host/MCU drivers. Require **0** violations of the applicable full-speed electrical eye/timing envelope in the modeled cases. Capture the layer, widths, spacing, reference plane, via count and return continuity from CAD. Physical USB compliance is a later bench check.
- IMU SPI signals evaluated at the declared maximum configured clock, provisionally **12 MHz**, for clock/data, chip select and relevant receiver thresholds. Require at least **20%** margin above the applicable setup/hold minima, and at least **2 ns absolute positive timing slack** at each constrained relationship, **0** threshold/absolute-limit violations and **0** decoded errors over at least **10,000** test frames per worst-case corner.

**Control and comparison gate**

- Verify simultaneous bidirectional DShot and worst-case interrupt/DMA contention across **1, 2 and 4 kHz**, including IMU acquisition, flash logging, receiver and GNSS traffic. Require **≥20%** worst-case loop reserve and **0** deadline misses in qualification runs. Maximum total bounded occupancy is **800, 400 and 200 µs** respectively. Use a source-matched measured stress test with a defensible bound for unobserved paths, or an explicit auditable worst-case analysis if approved. Report instrumentation, build flags, interrupt priorities, bus load and the distinction between a measured maximum and an upper bound.
- Repeat at least **64** held-out dynamic scenarios per profile/design. Use exact measured frame/motor/prop data if supplied. Otherwise report ASSUMED-MODEL scope. Proposed comparison bounds for the documented single-axis rate-step envelope are **≤30%** max overshoot, **≤35%** max time in saturation, and **0** divergent responses. Record p95 tracking error, vibration/command activity, timing reserve and any criteria misses. These thresholds compare designs in the model. They do not approve a physical tune.
- Report every locked miss with a proposed correction. A complete report containing misses can proceed to user review only. A release pass requires all applicable locked criteria to pass. Stop for user review before Phase 4.

## Phase 4 — Produce and verify the prototype release

Prepare the exact BOM, approved alternatives, Gerbers/drills, pick-and-place, assembly drawing, stack-up and orientation details. Analyze the final files under the actual fab process. Write a propellers-off bring-up and test plan.

**Gate**

- **100%** of fitted BOM rows have a manufacturer, exact MPN, checked footprint and pin-1, quantity, purchase availability and source/date. Critical parts have **two** independent traceable sources for the exact part, or a second-source component already verified for form, fit, function and firmware compatibility. **0** unresolved fitted parts or availability holds.
- **100%** of intended copper, mask, silkscreen, paste and profile layers exported with separate plated and non-plated drill files. **100%** of fitted placements reconcile with BOM/designators and the assembly drawing. **0** extra or missing drill files, board profiles or placements. Check dimensions, units, mirroring, polarity and trial import in a manufacturing viewer.
- Regenerate from **one clean checkout** using documented tool versions and release commands. Match **100%** of generated manufacturing geometry against the release set in a normalized comparison that ignores only metadata such as timestamps. Confirm **0** violations of the actual fab capabilities, re-run Phase 1, and attach traceability from commit to file hashes.
- Document first-power and safe recovery steps: unpowered shorts/polarity checks, current-limited 5 V bench supply and rail measurements, SWD/USB recovery, sensor readback/axis checks, and **4** motor-direction and failsafe checks with propellers removed. Add EMI, real IMU vibration, receiver-loss recovery, thermal under prop wash, and measured motor response tests. State instrument, stimulus, expected response and abort condition for each.
- Final report contains fabrication go/no-go, evidence classification, ranked remaining risks, and explicit ownership of physical tests. **0** prototype orders or fab-file transmissions.

## Phase handling

Commit meaningful changes on `rev-b-complete` and save tool output for each gate. Do not change locked thresholds, drop nets, waive checks, or relax fab limits to get a pass. After three failed attempts on the same problem, stop and identify the blocker with the attempts and evidence. Keep release gates and user approvals distinct from verification results.

## Engineering source references

- [ST STM32H743 package and electrical limits](https://www.st.com/resource/en/datasheet/stm32h743vi.pdf)
- [Betaflight DShot](https://betaflight.com/docs/wiki/guides/current/Dshot) and [hardware guidance](https://betaflight.com/docs/development/manufacturer/manufacturer-design-guidelines)
- [USB-IF electrical compliance specification](https://www.usb.org/sites/default/files/USB%202%200%20Electrical%20Compliance%20Specification%28v1.07%29.pdf)
- [GCT USB4105 recommended layout](https://gct.co/files/drawings/usb4105.pdf)
- [Holybro M10 candidate's supply spec](https://docs.holybro.com/gps-and-rtk-system/m8n-m9n-m10-gps/standard-m10-m9n-m8n-gps/overview) and [RadioMaster RP3 V2 candidate](https://radiomasterrc.com/collections/newest-product/products/rp3-expresslrs-2-4ghz-nano-receiver)
- [Candidate fabrication capabilities](https://jlcpcb.com/capabilities/Capabilities) and [controlled-impedance stack-ups](https://jlcpcb.com/impedance)
