# Phase 2 connector-protection route stop

The candidate adds transient clamps at the vehicle connectors and regulated power input, and power-off isolation for the four motor lines and optional ESC serial receive input. The [circuit review](circuit-review.md) records what each interface covers and where separate fault evidence is needed. Its [source patch](protection-source.patch) is saved apart from the active board. The candidate remained outside the active design because its native route gate failed.

| KiCad candidate | Routing change | DRC errors | DRC warnings | Opens | Schematic parity discrepancies |
| --- | --- | ---: | ---: | ---: | ---: |
| [Pass 1](pass-1-drc.json) | Routed the connector clamps and motor isolation on the existing 4-layer stack with selective import | 0 | 5 dangling | 10 | 0 |
| [Pass 2](pass-2-drc.json) | Local exact-clearance sweep of remaining paths | 0 | 5 dangling | 10 | 0 |
| [Pass 3](pass-3-drc.json) | Used permitted flow-through lands for the connector clamps, pre-routed their connector-side paths, moved U30/C70 and rerouted the coupled motor paths | 0 | 2 dangling | 9 | 0 |

**VERIFIED** from the native third-pass report. All nine opens concern the U30 switch circuit. They comprise GND, M1–M4, the isolated sides of M1/M2/M4, and DSHOT_LINK_EN. The M3 isolated-side connection is closed. [Pass 3 ERC](pass-3-erc.txt) reports zero errors and four existing direction warnings. No clearance or mask errors were reported on the third routed board. The [latest protection capture](protection-source.patch) makes the data-sheet-permitted pass-through lands passive schematic pins where used. [TPD4E05U06 data sheet](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf).

The three routed attempts reached the approved stop. A further iteration would need to place the motor switch closer to the output resistors and reserve both the connector fanout and switch-side routes before filling the area with other traces. The U30 return and enable need dedicated local escapes, and TP22–TP25 must remain on the ESC side. Preserve the matched D+/D− geometry, mounting, power constraints and all four motor paths. Incomplete native PCB and replay files are under `.scratch/phase2/protection-review/pass3-routed/` in this workspace.
