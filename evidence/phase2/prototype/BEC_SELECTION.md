# ESC and BEC selection

10 December 2026. No ESC and no BEC have been chosen. The windows are unchanged.

| Window | Limit | Status |
| --- | --- | --- |
| External 5 V input | 4.90–5.10 V, source able to supply 3 A | The voltage band is the contract. The 3 A figure stays ESTIMATED until a built board is measured on a bench supply and then on the chosen BEC |
| Receiver and GNSS ports | 4.80–5.10 V, or a narrower limit from the selected module | Unchanged. A core-rail pass does not clear a port |
| Core rail | 3.185–3.415 V after it has entered regulation | Unchanged |

The chosen BEC has to meet 4.90–5.10 V at the current in [LOAD_TABLE.md](LOAD_TABLE.md). Its datasheet accuracy, load regulation, and ripple are recorded here when the part is named. Those three cells are blank.

A BEC whose accuracy band is 4.80–5.20 V does not meet the 4.90–5.10 V contract. Widening either window is a signed change. This note does not widen one.

The ESC also has to support the first bench profile: bidirectional DShot300 with a 1 kHz loop. No model is recorded, so that support is not checked.

Waiting on the owner: the ESC model, the motor, the prop, and the battery cell count.
