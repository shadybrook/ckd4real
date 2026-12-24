# Board C factory panel, 24 Dec 2026

**All checks pass.** Not ordered and not signed off: the steps left are the frame check, the main chip, part rotations and your sign-off (`bc46/study/FAB_SCOPE.md`).

Two Board C boards side by side, 74 x 72 mm, for JLC Standard assembly on both faces (their minimum is 70 x 70 mm).

## Files to upload, when it is time

| File in `fab/` | What it is |
|---|---|
| `QFC-C-panel_gerbers.zip` | Board artwork and drill files |
| `QFC-C-panel_bom_jlc.csv` | Parts list, 34 lines |
| `QFC-C-panel_cpl_jlc.csv` | Placement file, 138 parts |

`QFC-C-panel_top.svg` is a picture of the top. `check.txt` is the full check result.

Never mix these with the single-board files in `hw/board-c/fab/`.

## The fault found and fixed on 24 Dec 2026

- The reset signal's via was 0.258 mm from a plated hole of the USB socket's metal shell, which is ground. [JLC's page](https://jlcpcb.com/capabilities/pcb-capabilities) asks for 0.28 mm, and 0.3 mm on inner layers.
- With the owner's yes, that via moved 0.1 mm to the right in `hw/board-c/cad/QFC-C.kicad_pcb`. Only the via, its two track ends and the copper pour around it changed.
- Board C's own checks were rerun and pass; the full JLC rules now give 0 errors. Only the owner's frame check is open.
- Board C's own check list still does not include JLC's limit for component holes. This panel's check does.

## What was checked

- All 28 checks pass.
- Copper, mask, paste, print and holes are exactly the single board twice. Extra: 3 alignment marks per face, 3 tooling holes, 40 breakaway holes and a label on the rail.
- All 138 parts moved with their board; parts list matches.
- The checker was given eight deliberately broken copies and caught all eight.
- Listed, not hidden: KiCad reports that 24 of the breakaway holes fall inside the screw-head zones of the mounting holes (48 reports). They are 1.1 mm or more from the mounting holes and go when the boards are snapped out.
- Also listed: Board C's printed labels are 0.8-0.9 mm high; JLC asks for 1.0 mm, so some may be hard to read.

## Order settings

- 4 layers, 1.6 mm, stack-up JLC04161H-7628, 1 oz outer, 0.5 oz inner, ENIG. Standard assembly, both faces.
- "Panel by Customer", then "Complete File, just proceed with my own files". The other choice would double parts that are already doubled.
- Quantity is in panels: 1 panel = 2 boards.
- Parts are named `C2_1` (left board) and `C2_2` (right board), because JLC wants each name once.
- Check part rotations in the placement preview: table in `hw/board-c/JLC_REVIEW.md`. It says the corners are rounded; the design has square ones.
- After assembly, snap the boards out and file the small nubs at the four tabs.

## Rebuild (from the repository's top folder)

    P=~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
    $P bc46/tools/kpy.py bc46/boardc_panel/tools/make_panel.py && $P bc46/tools/kpy.py bc46/boardc_panel/tools/package.py
    $P bc46/tools/kpy.py bc46/boardc_panel/tools/check.py
