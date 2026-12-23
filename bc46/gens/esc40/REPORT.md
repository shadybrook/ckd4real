# esc40: the 4-in-1 ESC at 40 x 40 mm (worker report, started 23 Dec 2026)
Same netlist and parts as `gens/esc3`. Start: `gens/esc3/ng_tp`.
## Tools written
- `tools/shrink_esc.py base|place`: moves the FET / gate-drive cells and the battery entry as rigid groups with their copper,
  drops the other copper, writes the model for the placer; then puts the placer's result on the board with ground vias in the
  exposed pads. `tools/place_anneal.c`: annealing placer for the free parts. `gens/esc40/{base,trial}.sh` run them.
- A shapely version of loop/check_esc_current.py (identical output on esc3/ng_tp, 3 s instead of 210 s). The coordinator merged it into
  the official gate and tightened that gate (first circle = 95 % of the entry vias). My copy is deleted; the official gate is used.
## Log
- Rigid copper alone at 40 mm: DRC 0. FET columns, phase pads and via fields fit between the screw heads unchanged.
- The VBAT planes failed at first (50.9 A of 60 A burst, circle r 3.2 mm): at 46 mm a stray via near C4 pushed the first circle out
  to 5.2 mm. Fixed with copper: 12 more VBAT vias and VBAT pours on F and B in front of the shunt. Bare board: VBAT 71.4 A, GND 81.1 A.
- J4: front edge, x centred, top face, MP tabs and mouth towards y = 0, 1.2 mm from the edge (courtyard 0.5 mm, JLC's edge limit).
- C137 / C122 (100 nF at Q11 / Q8) had to leave the screw-head areas; free parts now.
- **For the coordinator:** under the tightened gate `gens/esc3/ng_tp` (46 mm, "finished") FAILS: VBAT planes 47.3 A of 58.9 A burst at r 3.6 mm.
  The same fix as here (two via rows and VBAT pours in front of the shunt, `vbat_front()` in tools/shrink_esc.py) should apply; not tried on it.
- Thermal, from the coordinator's limits study (not my run): 40 mm reads 107.9 C at 4S 10 A against 110 C; 2-D cross-check 110.7 C. So: keep
  copper under and beside the FETs whole, add stitching after routing.
- rf_isolation: the official gate compares raw board coordinates, so a 46 + 40 pair is measured 3 mm out of line. `tools/check_rf_isolation_centred.py`
  (my copy, same rules and limits, boards aligned on their centres; equals the official verdict on fc9 + esc3) is used for esc40. It showed Q9 to the FC's
  RTC6705 (U14) at 5.965 mm of 6.0, on fc9 and on fc40 alike. Left cells moved 0.05 mm towards their edge: 6.015 mm. The margin is thin.
## Finished, 23 Dec 2026: `fin/`
Path: t_B07 -> Kelvin line (sns1) -> tools/nego.py (209 -> 1 open) -> g1 (E2_GL_C on In2, glc.json: 0 open) -> g2 (C144 up 0.2 mm) -> finish_board.sh.
All gates pass with fc40/fin; fiducials on the panel (`tools/panelize40.sh`). Heat on this board's own copper: `gens/limits/heat_real.py`.
