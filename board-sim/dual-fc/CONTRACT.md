# Dual-aircraft contract

11 December 2026. This is the starting contract for `board-sim/dual-fc`. It is not accepted until the review at the bottom is answered. No placement, no route, and no factory file is made from an unaccepted contract.

Sources: the morning architecture note at `/Users/chintandedhia/100xDevs/flight-computer/integration/ESC_AND_ARCHITECTURE.md`, and the locked ratings in `evidence/phase2/prototype/LOCKED_RATINGS.md`. Rev C and `board-sim/revd-36` are not edited by this file.

## What one board means

One flight-computer PCB serves both a 1S whoop and a normal 4-inch quad. The ESC is not on that PCB. Each aircraft uses its own ESC, rated for that battery and those motors.

The board's power pins keep the existing regulated input, 4.90 V to 5.10 V. That number is locked. A raw 1S pack is not that input. The 1S aircraft needs a boost in front of the rail. The 4-inch aircraft needs a buck BEC in front of the rail. Neither adapter is designed in this gate. Neither is on the PCB unless the review below puts it there.

Motor lines stay at 470 ohm when the ESC lead is 150 pF or less. The motor switch stays for default-off. The ESC, not the flight-computer pin, supplies the motor current.

## Mechanical targets

These sizes are ASSUMED. They are not a measurement of a frame in hand.

- Whoop: 25.5 mm mount. The outline has to be small enough for that class. This screen uses 32 mm as the largest ASSUMED whoop outline. A larger square is not treated as a whoop board.
- 4-inch: 30.5 mm M3. If the flight computer is the smaller outline, the 30.5 mm pattern is an adapter plate, not a second set of holes forced onto a board that cannot hold them.

## Circuit

The logical circuit stays the Rev C circuit unless a later gate shows a part cannot fit: STM32H743, ICM-42688-P, BMP390, the flash, the AP7361C, the TPS630701, the two port switches, the ADG7421F, the TMUX1511, and 470 ohm on each motor line.

Copper clearance stays 0.15 mm. Copper-to-edge stays 0.5 mm. A net is not dropped and a clearance is not waived to pass a fit screen.

## Review

Accept this split (one flight computer, two ESCs, two off-board power adapters), or require the boost, the buck, or the ESC MOSFETs on the same PCB.

Putting the boost, the buck, or the ESC power stage on this PCB is a different board. That choice restarts this gate. Until the review is answered, later gates may record evidence, and they may not start a placement.
