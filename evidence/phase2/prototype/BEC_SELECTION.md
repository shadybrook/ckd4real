# ESC and BEC selection

10 December 2026. No ESC and no BEC have been chosen. The windows are unchanged.

| Window | Limit | Status |
| --- | --- | --- |
| External 5 V input | 4.90–5.10 V, source able to supply 3 A | The voltage band is the contract. The 3 A figure stays ESTIMATED until a built board is measured on a bench supply and then on the chosen BEC |
| Receiver and GNSS ports | 4.80–5.10 V, or a narrower limit from the selected module | Unchanged. A core-rail pass does not clear a port |
| Core rail | 3.185–3.415 V after it has entered regulation | Unchanged |

The chosen BEC has to meet 4.90–5.10 V at the current in [LOAD_TABLE.md](LOAD_TABLE.md). Its datasheet accuracy, load regulation, and ripple are recorded here when the part is named. Those three cells are blank.

A BEC whose accuracy band is 4.80–5.20 V does not meet the 4.90–5.10 V contract. Widening either window is a signed change. This note does not widen one.

The ESC also has to support the first bench profile: bidirectional DShot300 with a 1 kHz loop.

## Candidates

These match a 4-inch freestyle aircraft on an external 5 V BEC. They are not locked. The 1S pack in the reference pictures is the whoop, not this frame.

| Item | Candidate | What is still open |
| --- | --- | --- |
| ESC | 4-in-1, 30 to 45 A class | No model. Accuracy, load regulation, and ripple stay blank until a datasheet is opened. A band of 4.80–5.20 V does not meet 4.90–5.10 V. |
| Motor | 1404 class, inside the page's 11XX to 15XX list | KV stays blank until 4S or 6S is chosen. |
| Prop | 4-inch three-blade, Gemfan 4023 class | Not a measured prop. |
| Battery | 4S, about 850 mAh, for the first aircraft | 6S at 25.2 V remains the upper voltage the deferred sense divider was built for. The flight computer still runs from the 5 V BEC. |
