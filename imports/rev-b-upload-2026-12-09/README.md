# Quadcopter flight controller, Rev B
8 Dec 2026 · Preliminary simulation and routed KiCad design

The 46 × 46 mm flight controller uses a 30.50 mm M3 stack, STM32H743, dedicated SPI IMU bus and four external ESC signal outputs. The current compact frame reference is the Turbo35 3.5-inch quad. A regulated 5 V BEC and a separate 4-in-1 ESC are still needed. Exact propulsion hardware and physical stack fit remain open.

## Selected power topology

The 5 V input comes from the BEC through the fuse and reverse-polarity MOSFET. A 5 V buck-boost branch feeds independently current-limited receiver and GNSS ports. A separately protected branch charges a **330 µF, 10 V, low-ESR reservoir** on the labeled TP16/TP17 reservoir pads through a current-limited stage and an ideal diode. The flight board draws its 3.3 V logic supply from that reservoir. Use the 4.7 Ω and 4.7 µF nominal local filter branch for the IMU. The model uses 3.4 µF effective capacitance for that MLCC.

Candidates for the charge path are TI TPS2553DBVR and LM66100DCKR. Verify TPS2553 current-limit tolerance, inrush and thermal behavior on the exact board. Connect LM66100 CE to VOUT for reverse-current blocking as in TI's application circuit. The modeled 1 A ceiling and composite 0.28 Ω forward resistance are assumed design bounds, not vendor macromodel behavior. Pick the capacitor by minimum effective capacitance, ESR, measured ripple and mechanical fit. Secure the capacitor beside the board with short leads, check polarity, and repeat the transient tests with the actual wiring. Keep raw battery voltage on the ESC and BEC side.

| Network | Modeled operating cases passed | Core minimum in the 650 µs dip |
| --- | ---: | ---: |
| Rev A shared rail surrogate | 5/8 | 0.431 V |
| Schottky + 220 µF | 7/8 | 2.586 V |
| Schottky + 330 µF | 7/8 | 2.955 V |
| Schottky + 470 µF | 8/8 | 3.188 V |
| Protected ideal-diode branch + 220 µF | 7/8 | 2.842 V |
| **Protected ideal-diode branch + 330 µF** | **8/8** | **3.215 V** |

Use exact numbers for every variant in `evidence/power/results.csv`. Selection prioritized the smallest reservoir that cleared the 3.135 V bound and kept more headroom in the worst modeled dip. The 450 µs accessory-short case kept the chosen core rail above 3.28 V. The accessory rail fell during both faults, so the receiver and GNSS can still lose power. Verify receiver-loss behavior and disarm recovery on real hardware. A 4 ms upstream loss and a defeated isolation path intentionally failed. Halving the timestep shifted the selected 650 µs minimum by about 0.16 mV.

The eight cases cover nominal and low-line loading, a warm-device envelope, slow startup, ripple and three disturbance cases. These are transient envelope tests with assumed BEC regulation and fixed input waveforms. They do not establish electrical safety, regulator SOA, accuracy of a particular BEC, behavior between all case corners, EMI or flight reliability. The input-side surge, current limiting, charge/discharge and actual receiver performance require scope measurements.

## Antennas and installer wiring

Use an external UART receiver such as the RadioMaster RP3 V2. It has two native U.FL connections for the matching 2.4 GHz antennas. With power off, seat the plugs straight down on the receiver. Secure the coax at the frame so it cannot pull on the miniature jacks. Keep the active elements clear of carbon, battery cables, and the propeller sweep. Start with the diversity elements roughly perpendicular where the mounting allows, and check the link with the receiver manufacturer's procedure before flight. Use a receiver bracket or adhesive mount with access to both connectors.

| Board connector | Pin order from pin 1 | Connects to |
| --- | --- | --- |
| J3 · JST GH 4 | GND, current-limited 5 V receiver supply, FC TX, FC RX | CRSF radio receiver. FC TX goes to receiver RX. FC RX goes to receiver TX. |
| J4 · JST GH 6 | current-limited 5 V GNSS supply, FC TX, FC RX, compass SCL, compass SDA, GND | GNSS/compass module with its own antenna. Cross UART TX/RX in the harness. Verify compass pull-ups and signal levels. |
| J2 · JST SH 6 | GND, M1, M2, M3, M4, optional ESC telemetry RX | 4-in-1 ESC signal cable. Check the actual harness pinout at both ends. |
| J1 · USB-C | USB 2.0 data and VBUS sense | Debug/configuration. Power the board from its regulated 5 V input. |

For a compact GNSS example, use a u-blox M10-based module with a built-in ceramic patch, such as Holybro's Micro M10 GPS, and mount the patch facing upward with clear sky view. See the [candidate module pinouts and sourcing](evidence/phase2/compact-harness-sourcing.md). An FPV video antenna connects to its video transmitter. The FC has serial interfaces for external radios and carries no RF feedline. Accordingly, the simulation does not estimate antenna matching, range, coexistence or RF performance.

## Control configuration sweep

The replayable Python model compares 1, 2, 4 and 8 kHz over DShot300 and DShot600. Each profile evaluates 24 controller/filter combinations on 18 seeded plant cases. The best training configuration for each profile is then compared over the same 64 held-out synthetic cases. The model represents one angular-rate axis with motor lag, damping, command delay, quantization, vibration and a disturbance. Synthetic gain, inertia and motor lag are placeholders until the real craft is measured. The normalized controller gains in the evidence are internal model parameters.

**First bench profile: 1 kHz control / bidirectional DShot300.** It won the stated near-equivalence selection with an estimated 81% cycle reserve and essentially the same tracking score as the 2 and 4 kHz DShot300 candidates. Reserve is calculated from a conservative serial timing budget. The assumed timing includes 35 µs compute, 15 µs contention and 30 µs turnaround. Candidate eligibility requires 20% modeled cycle reserve, no more than 30% maximum step overshoot and no more than 35% saturation time. Within 3% of the best eligible score, the comparison favors the lower wire rate and more timing reserve. Keep the PCB and firmware target capable of a separate 4 kHz benchmark, since 4 kHz / DShot300 is a Betaflight reference configuration.

No executable flight tune is bundled. Replay the measured motor step response and Blackbox noise once the exact motor/ESC/frame is available. Then verify actual DShot edges, DMA, IMU timing, lost-radio failsafe, reboot state, logging concurrency, and wiring behavior with propellers removed before any hover trial.

## CAD handoff

Open `cad/Quad-FC-RevB.kicad_pro` in KiCad 10 and use its native schematic and PCB. The Phase 1 routed design returned zero DRC violations, opens and parity discrepancies. ERC returned zero errors and four documented warnings. USB-C and CRSF are on the right of the board, GNSS is at the front and ESC is at the rear, using the arrow on the PCB as the reference. L2 is dedicated to ground and L3 carries the 3.3 V distribution.

The [layout preview](output/rev-b-compact-layout.png) shows the signal routing and antenna connections. The [Phase 1 gate record](evidence/phase1/phase1-gate.md) contains the original raw KiCad reports, and the [compact-build notes](evidence/phase2/compact-harness-sourcing.md) link the repeatable Turbo35 fit check and a candidate 4S hardware stack. Check the [Phase 2 requirements audit](REQUIREMENTS_AUDIT.md) and [connector and test-pad review](evidence/phase2/exposed-interfaces.md) before wiring the board. Phase 2 remains in progress. Earlier CAD images and evidence files in the root of `evidence/` document the layout study.

## Replay

Run the original **development** simulation with ngspice and the Python dependencies in `requirements.txt`. The design-review criteria in `ACCEPTANCE_CRITERIA.md` define the separate qualification work.

```sh
python model/power.py
python model/power.py --verify
python model/control.py
python model/plot_results.py
kicad-cli sch erc --exit-code-violations --severity-error -o /tmp/quad-erc.txt cad/Quad-FC-RevB.kicad_sch
kicad-cli pcb drc --exit-code-violations --refill-zones --schematic-parity -o /tmp/quad-drc.txt cad/Quad-FC-RevB.kicad_pcb
```

`build_layout.py` replays the original layout study and writes to the active CAD paths. Run it in a separate copy when studying that baseline.

## Source references

- [ST STM32H743 package and alternate functions](https://www.st.com/resource/en/datasheet/stm32h743vi.pdf)
- [Betaflight hardware design, timer, DMA and DShot guidance](https://betaflight.com/docs/development/manufacturer/manufacturer-design-guidelines)
- [TI TPS2553 load switch](https://www.ti.com/lit/ds/symlink/tps2553.pdf) and [TI LM66100 ideal diode](https://www.ti.com/lit/ds/symlink/lm66100.pdf)
- [Diodes AP7361C regulator](https://www.diodes.com/datasheet/download/AP7361C.pdf)
- [TDK ICM-42688-P](https://www.invensense.tdk.com/en-us/products/consumer/icm-42688-p) and [Bosch BMP390 pad map](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp390-ds002.pdf)
- [ExpressLRS receiver wiring](https://www.expresslrs.org/quick-start/receivers/wiring-up/) and [RadioMaster RP3 V2](https://radiomasterrc.com/collections/newest-product/products/rp3-expresslrs-2-4ghz-nano-receiver)
- [Holybro M10 module](https://docs.holybro.com/gps-and-rtk-system/m8n-m9n-m10-gps/standard-m10-m9n-m8n-gps/overview) and [u-blox antenna guidance](https://content.u-blox.com/sites/default/files/MAX-M10S_IntegrationManual_UBX-20053088.pdf)

- [GCT USB4105 connector drawing](https://gct.co/files/drawings/usb4105.pdf) and [example fabrication constraints](https://jlcpcb.com/capabilities/Capabilities)
