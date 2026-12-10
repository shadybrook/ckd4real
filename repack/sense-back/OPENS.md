# Sense-back opens by net

KiCad 10.0.8, 10 December 2026. Zones were refilled and the board was saved. This copy was not routed again.

Command:

```
kicad-cli pcb drc --refill-zones --save-board --schematic-parity --severity-all --format json
```

Tool stdout:

```
Found 88 violations
Found 36 unconnected items
Found 5 schematic parity issues
Saved board
```

The report is `evidence/phase2/prototype/m1-baseline/sense-back-drc.json`. Parsed opens:

```
opens_by_net
  GND 8
  VDD 4
  IMON_ADC 3
  IMON_PRE 3
  SENSE_EN 3
  VBAT_PRE 3
  VMON_ADC 3
  SENSE_FAULT_N 2
  ESC_CURR_IN 1
  IMON_BIAS 1
  IMON_SW 1
  VBAT_BIAS 1
  VBAT_DIV_MID 1
  VBAT_SENSE_IN 1
  VMON_SW 1
opens_total 36
```

Parity:

```
net_conflict Pad missing net given by schematic (unconnected-(D20-K2-Pad2))
net_conflict Pad missing net given by schematic (unconnected-(D20-K4-Pad5))
missing_footprint Missing footprint D21 (PESD30VL1BLS-QYL)
missing_footprint Missing footprint D22 (PESD30VL1BLS-QYL)
missing_footprint Missing footprint R58 (1k 1%)
```

DRC types: solder_mask_bridge 19, shorting_items 18, hole_clearance 17, clearance 16, silk_over_copper 6, via_dangling 5, silk_overlap 3, courtyards_overlap 2, npth_inside_courtyard 2.

Back-side silk past the outline: 0. Courtyard past the outline: J1 front courtyard, two points at x = 135.075 mm, outline at x = 134.000 mm. That is a placement fault on this copy. It is the same overhang as on `cad/`. Nothing was moved.
