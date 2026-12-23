# Fabrication plan: Board C now, Board B next (11 Dec 2026)

## Where each simulation sits

Anything baked into copper is checked **before** ordering, because it can't be changed afterwards. Firmware behaviour can be reflashed, so its checks run in parallel with the order, or after it.

| When | Check | Tool | Gate | Board C status |
|---|---|---|---|---|
| Before ordering | Firmware pins → nets → parts/connectors | `loop/check_pinmap.py` | `pinmap_parity` | PASS, 42 checks (mutation-tested) |
| Before ordering | Real F722 firmware boots on the virtual board, finds the gyro and the barometer | `sim/board-c/boot.py` (Renode) | `virtual_boot` | PASS. Flash ID is tool-limited and checked on the bench instead (LIMITS.md) |
| Before ordering | 2–6S power, 35 V spike | `model/bec_6s.py` (ngspice) | `electrical_replay` | PASS, ESTIMATED: V5 minimum 4.795 V; TI Eq. 6 needs 47.8 µF effective; five 22 µF give 54.7 µF on Samsung's measured DC-bias curve, after tolerance and an ASSUMED 10 % for temperature |
| Before ordering | Fab package reproduces | `loop/export_fab.py --verify-clone` | `fab_package` | PASS, byte-identical from a fresh clone |
| In parallel or after | Betaflight unit tests: PID, failsafe, arming, CRSF, RC, scheduler, gyro, DShot frames, OSD | `sim/run_unit_tests.sh` | none | 171 tests, all pass |
| In parallel or after | SITL closed loop: arm, modes, RX loss, rescue, geofence, missions | `sim/run_sitl.sh` (harness corrected by `sim/sitl/bf_harness_fixed.py`) | none | 12 of 12 pass (`evidence/board-c/sitl/`) |
| Bench only | DShot timing and bidirectional RPM, USB signal, thermals, real V5 under load | `hw/board-c/BRINGUP.md` | owner | after delivery |

The SITL runs use Betaflight's generic SITL target built from the same pinned commit (e1187fd). They test the flight code the board will run, not this board's pins. The pins are covered by the pin-map check and the virtual boot.

## Board C: order steps (owner)

1. **Frame fit (`C_frame_fit`).** Measure the frame, or sign that a standard 36 × 36 mm / 30.5 mm M3 stack is accepted without measurement.
2. **Re-run the loop:**
   ```
   python3 loop/selftest.py && python3 loop/run_checks.py --board c
   ```
   Every gate must pass except `owner_signoffs`.
3. **JLC viewer review.** Upload the Gerbers, BOM and CPL, then check rotations in the placement preview using the list in `hw/board-c/BRINGUP.md` "Before ordering".
4. **Order options:** Standard PCBA, both sides, ENIG, 1.6 mm. If U1, U2 or U4 is out of stock at JLC, choose one:
   - mark it "do not place" and hand-solder it at home (U2 is an LGA, which needs hot air or a reflow plate), or
   - use the backup in `bom_jlc.csv`.
5. **ORDER.** You place the order; Claude never does. Record the order number in `docs/OWNER_SIGNOFFS.md`.
6. **On delivery:** work through `hw/board-c/BRINGUP.md` and send the logs and photos for review.

## Board C: ordering in India instead of JLC

The same package works with Indian PCB-and-assembly houses that quote from Gerbers, a BOM and a placement (CPL) file. Lion Circuits and PCB Power advertise online quotes from those files; Zbotic says it accepts Gerber, BOM and CPL uploads. I have not checked any of them against this board.

1. **Send:** `QFC-C_gerbers.zip`, `bom_jlc.csv`, `cpl_jlc.csv` and `ORDER_NOTES.json`, all in `hw/board-c/fab/`.
   - The BOM carries manufacturer and MPN columns, so the house can source parts itself.
   - The LCSC numbers in it only matter at JLC.
2. **Ask them to confirm** they can do all of these:
   - 4 layers at 1.6 mm, ENIG finish
   - 0.15 mm track and space, 0.25 mm drills
   - parts on both sides
   - the 0.5 mm-pitch LQFP-64
   - two LGA packages (U2 gyro, U7 barometer) and U4's exposed thermal pad, all by reflow
3. **If a house won't place the LGAs:** have them leave U2 and U7 off (mark DNP) and reflow those at home with paste and hot air or a hotplate.
   - U7 can also stay off entirely, with a barometer breakout wired to P7/P8/P11/P12 using an iron.
   - U2 is the gyro and the board can't fly without it, so it must be fitted somehow.
4. **Placement file:** rotations are KiCad's. Check them in their viewer or a first-article photo, the same as at JLC (`BRINGUP.md`, "Before ordering").

## Board B: the next fab export and checklist

| Step | Output | Blocked on |
|---|---|---|
| B1 | `hw/gen/board_b.py`: shared F722 core (same pins as Board C, so `QUADFC_F722` and its pin map carry over), 1S input (LM66100 ideal diode → reservoir → TPS63802-class buck-boost to 3.3 V, per `model/one_s_power.py`), ELRS pads, DShot pads to an off-the-shelf 1S 4-in-1 ESC (v1 scope, `hw/board-b/SPEC.md`) | nothing; can start now |
| B2 | Placement and route on a 29 × 29 mm outline, 25.5 mm M2 mount, 4 layers | `B_frame_fit` (outline and holes) |
| B3 | Reservoir capacitor value | `B_ride_through` (0.3 ms vs 1 ms changes 100 µF to 400 µF) |
| B4 | Same gates as Board C, plus `pinmap_parity` and `virtual_boot` on the B netlist | B1–B3 |
| B5 | `loop/export_fab.py --board b --verify-clone` and `hw/board-b/BRINGUP.md` (1S version: 3.0–4.35 V sweep, brownout ride-through, 4-in-1 ESC harness) | B4 |
| B6 | Board B order | owner |
