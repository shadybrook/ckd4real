# L1 flight board

One board for Tier L, Tier L+ and Tier A: a Wio-E5 (STM32WLE5 with LoRa, holds an Indian WPC ETA), an ATGM336H GNSS, solar power plus lithium primary cells, two DRV8837 motor drivers (sand doser and vent valve), two nichrome cut-downs, a hall-sensor input and voltage sensing. It is 56 × 40 mm, 4 layers, with every part on the top side. Design notes: [`docs/TIER_L.md`](../docs/TIER_L.md).

![top](fab/render_top.png)

```bash
python3 hw/build.py     # ~3 min: spec -> place -> route -> DRC gate -> fab files -> hw/COST.md
```

It needs KiCad 10 (its bundled Python and `kicad-cli`) and numpy. Nothing is drawn by hand. To change the design, edit `board_spec.py` (parts, footprints, positions, pin-to-net map) and rebuild.

| file | what |
|---|---|
| `board_spec.py` | parts, MPNs, positions, connectivity → `out/netlist.json` |
| `pcb.py` | runs inside KiCad: place, extract for the router, apply routes, planes and pours |
| `route_grid.py` | grid router, copied from the repo's bc42 generator, plus a `first_nets` priority list |
| `lib/BalloonNet.pretty/Wio-E5.kicad_mod` | module footprint drawn from datasheet V1.1 fig. 11: **verify against Seeed's library** |
| `cost.py` → `COST.md` | assembled and landed cost at 10, 50 and 200 pieces |
| `out/balloon-net-L1.kicad_pcb` | the board (open it in KiCad) |
| `fab/` | Gerber zip, `bom_jlc.csv`, `cpl_jlc.csv`, renders |

## S1 Iridium power board

![S1 top](fab-s1/render_top.png)

```bash
python3 hw/build.py S1  # ~1 min: hw/sat_spec.py -> hw/out-s1/ -> hw/fab-s1/, hw/COST_S1.md
```

A 40 × 29 mm add-on, wired to the L1 with six wires:
- **Charger:** TP4056 LiPo charger from the solar panel, with an NTC that stops charging below ~0 °C.
- **Modem power:** an AO3401A switch and an MT3608 5.1 V / 500 mA boost for a RockBLOCK 9603. The modem plugs into the PicoBlade J2.
- **Data:** 1k series resistors on the UART.
- **Result:** DRC 0 errors, 0 warnings, 0 unconnected. About ₹380 each at 50 boards, landed.
- **Wiring and firmware notes:** [`docs/COMMS.md`](../docs/COMMS.md).

There is no schematic file yet. Connectivity lives in `board_spec.py`, which lists every pin's net with comments. The VERIFY items before ordering are listed in `docs/TIER_L.md` §3.
