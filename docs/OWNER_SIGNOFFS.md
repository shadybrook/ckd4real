# Owner sign-offs

Only the owner writes a `SIGNED` line here. `loop/run_checks.py` reads this file. A gate that needs a signature stays `BLOCKED_OWNER` until its line says `SIGNED`.

Format: `- <ID>: SIGNED <date> <one-line disposition>` or `- <ID>: PENDING`.

## Board A (Rev C, retired 11 Dec 2026, reference only)

- F3_frame_fit: PENDING
  - Measure the AkingFPV 4" frame: body inner width, plate gap, arm-bolt positions. Or sign: "standard 30.5 mm stack; 46 x 46 mm board accepted without measurement".
- F4_accessory_step: PENDING
  - The 5.133 V transient on the simultaneous receiver+GNSS load step, against the 5.10 V ceiling. `board-sim/evidence/DECISIONS.md` says it is accepted, but `board-sim/evidence/DEFECTS.md` lists it as unsigned. Confirm that you accept it, or ask for the capacitance change.
- F5_usb_edge: PENDING
  - 24.32 ns host-to-device edge against a 20 ns screen, at the 3 m cable / 18 ns source corner. Same conflict as F4.
- ORDER: PENDING

## Board B (1S whoop)

- B_frame_fit: PENDING
  - Name the whoop frame (e.g. a 75 mm 1S frame with 25.5 mm mount) and confirm the mount hole size.
- B_ride_through: PENDING
  - How long the whoop FC must stay up with the battery path open (crash or connector bounce). 100 uF gives about 0.3 ms at a 3.3 V cell; 1 ms needs about 400 uF. See `hw/board-b/SPEC.md`.
- ORDER: PENDING

## Decisions recorded from chat, 11 Dec 2026

- V4_ARCH: SIGNED 2026-12-11 Owner chose in chat: clean-sheet Board C for the 4"; on-board 2-6S BEC replaces the external 5 V input contract; STM32F722 on both boards; commercial-style protection (no ADG7421F/TMUX1511). Retires the 5 V BEC 3 A rating, the TPS630701 rail (F4 moot), the LM66100 + 330 uF core reservoir and the 512-draw hash. F5 is re-run on the new board.

## Board C (4-inch, clean sheet)

- C_frame_fit: PENDING
  - Measure the 4" frame (stack width, plate gap, 30.5 mm M3 bolt positions), or sign: "standard 36 x 36 mm / 30.5 mm M3 stack accepted without measurement".
- ASSEMBLY_SOURCING: SIGNED 2026-12-11 Owner chose in chat: "JLC places all". JLC assembles U1 (STM32F722RET6), U2 (ICM-42688-P) and U4 (LMR33630BDDAR) while its stock lasts. The backups in `hw/board-c/bom/parts.csv` are for reorders (consigned same-MPN parts, or ICM-42605 for U2). If JLC stock runs out before the order, the owner may hand-solder those three at home instead (BRINGUP step 1 then covers inspecting them).
- ORDER: PENDING
