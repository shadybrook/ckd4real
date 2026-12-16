# Review stop

11 December 2026. Gates A through C are written. Gates D through G did not start, because the whoop envelope failed and the contract is still unsigned. Rev C and `board-sim/revd-36` were not edited.

## What is known

- One flight-computer PCB, with the ESC and the 5 V adapters off the board, is the starting contract in `CONTRACT.md`. It is not signed.
- The Rev C processor and the USB, ESC, receiver, and GNSS plugs do not fit a 25.5 mm mount inside a 32 mm square. The smallest square in `fit/whoop-screen.json` is 35.0 mm, before the rest of the circuit is added.
- 3.30 V and 3.00 V fail the core and IMU screens. The current input is not a 1S input. See `power/POWER.md`.
- The virtual chip can answer barometer `0x60` and flash `EF 40 18`, with the wrong-ID controls recorded. That does not route a board. See `virtual/README.md`.

## The choice that unblocks placement

1. Replace the large plugs with a harness, and screen the 25.5 mm mount again.
2. Change the processor package, and screen again.
3. Stop the one-board requirement and allow two PCBs. Fabrication stays paused until that is signed.

A boost, a buck, or the ESC MOSFETs on this same PCB is a separate question. It restarts the contract. It does not by itself make a 17.46 mm processor fit a whoop outline.
