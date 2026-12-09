# Phase 2 sensing route stop

The proposed battery-voltage and ESC-current circuits fit the same board outline and use both sides. The two sense wire pads retain their original front-side locations. The [sensing capture](sense-source-current.patch) and [electrical bounds](sense-review.md) are retained. The active KiCad PCB and schematic preserve the verified `2bbc291` geometry and circuit. The candidate stayed outside the active design because its routing gate failed.

| KiCad candidate | Routing change | DRC errors | DRC warnings | Opens | Schematic parity discrepancies |
| --- | --- | ---: | ---: | ---: | ---: |
| [Pass 1](pass-1-drc.txt) | Incremental outer-layer routing on the existing board | 2 | 21 | 17 | 0 |
| [Pass 2](pass-2-drc.txt) | Corrected the B-side footprint construction, routed with the locked project rules, and transferred only the new sense nets and supply taps | 0 | 0 | 7 | 0 |
| [Pass 3](pass-3-drc.txt) | Targeted the seven opens with a 0.05 mm search grid. Existing routes and placement were held. | 0 | 0 | 7 | 0 |

**VERIFIED** from the [pass 3 native JSON](pass-3-drc.json). The remaining connections are U20 VDD, the enable net, two fault-flag connections, the TP10 divider branch, the current switch output and current input bias. The U20 VDD pad sits between existing B.Cu VDDA and NRST copper with limited escape space for the required via and clearance. [Sensing ERC](pass-3-erc.txt) shows zero errors and four existing direction warnings. These do not close the PCB gate. The [combined schematic check](combined-draft-erc.txt) concerns the initial protection capture before its connector-routing changes.

**ESTIMATED.** The circuit's divider and fault checks are reproducible with `python3 evidence/phase2/sense-routing/sense_bounds.py`. The script output matches [the saved bounds](sense-bounds.txt). These are Phase 2 component and loading estimates. Actual ESC current-sensor loading, clamp transients and partial-power behavior still require hardware checks.

The three routed attempts reached the approved stop. A further iteration would need to repack the west-side sensing area and move adjacent NRST and VDDA copper with their reset and analog return behavior checked. The outline, mounting, other fixed requirements, and the KiCad clearance rules govern that rework. The native incomplete candidates and route scripts are retained under `.scratch/phase2/sense-review/routing/` in this workspace.
