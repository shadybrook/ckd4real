# M1 baseline

10 December 2026. KiCad 10.0.8. The verified board was checked in memory. Its file was not saved. The sense-back copy was refilled and saved, and it was not routed again.

## Verified `cad/`

PCB SHA-256 before and after the DRC: `fd239e6ac815bebfce922110715977dd03b91a1f0eabe43169a8d03435d03964`.

```
Found 0 violations
Found 0 unconnected items
Found 0 schematic parity issues
```

ERC stdout: `Found 4 violations`. All four are warnings, the same strap pins as the 9 December readback: U2 pin 9, U3 pin 5, U4 pins 3 and 7. Error count is 0.

pcbnew counts: 414 pads, 183 vias, 869 segments. Outline (88, 68) to (134, 114), 46.000 × 46.000 mm. Hole centers are ±15.250 mm from the board center. H1 drill is 4.0 mm.

Connectors: J1 (130.900, 85.650), J2 (117.000, 110.650), J3 (130.000, 96.900), J4 (109.000, 72.250).

IMU U2 (111.000, 101.500). Distance to U1 is 12.065 mm, to L1 is 14.017 mm, and to U5 is 9.821 mm.

Back-side silk past the outline: 0. J1 front courtyard past the outline: two points at (135.075, 80.335) and (135.075, 90.965). The full text is [cad-geometry.txt](cad-geometry.txt).

## Sense-back

PCB SHA-256 before refill: `99a578cb660bf87ac52b627df9f44551952524ab94f8ad9da826cf6633606a7a`.

After `--refill-zones --save-board`: `e84da7b9983a2bf14049ce77727defc7e5127dba4642c49c95f2dee8af0a7302`.

```
Found 88 violations
Found 36 unconnected items
Found 5 schematic parity issues
Saved board
```

Opens by net are in [sense-back-opens.txt](sense-back-opens.txt). They are GND 8, VDD 4, IMON_ADC 3, IMON_PRE 3, SENSE_EN 3, VBAT_PRE 3, VMON_ADC 3, SENSE_FAULT_N 2, and one each of ESC_CURR_IN, IMON_BIAS, IMON_SW, VBAT_BIAS, VBAT_DIV_MID, VBAT_SENSE_IN, and VMON_SW.

Counts: 462 pads, 191 vias, 859 segments. Back-side silk past the outline: 0. The same J1 courtyard crosses the edge.

## Rejected `repack/sense/`

472 pads, 216 vias, 1810 segments. It stays rejected. [sense-rejected-geometry.txt](sense-rejected-geometry.txt).

## Section 2 figures

| Figure | This run |
| --- | --- |
| Verified board counts and outline | Match the read above |
| Sense-back counts and the 36 opens | Match the read above |
| Rejected copy | 472 pads and 1810 segments, as stated. Via count is 216; the plan did not give a via count |
| Fit script | Prints ASSUMED. Output [fit-script.txt](fit-script.txt). The word VERIFIED is not in the script |
| Connector coordinates | Match |
| IMU distances | 12.065, 14.017, and 9.821 mm. The plan's 12.1, 14.0, and 9.8 mm are these distances rounded |
| Betaflight host | Commit `e1187fde5e6404eada0e0538666d2ab79f600f56`. Binary `/tmp/betaflight-sitl/obj/betaflight_2027.6.0_SITL` is present. It was not flown |
| UDP ports | In `src/platform/SIMULATOR/sitl.c` at that commit, 9002 is PWM out, 9003 is state in (`fdm_packet` received by the controller), and 9004 is RC in. The plan's "9002 in, 9003 out" is the other direction |
| Power windows | Not changed. 4.90–5.10 V and 3 A on the input, 4.80–5.10 V on the ports, 3.185–3.415 V on the core |
| Video | USART2 on PD5 and PD6, power off-board. Recorded in the audit. The video system is not chosen |

## What did not start

Sense floorplans, motor isolation, manufacturing export, firmware target, bring-up, and the host hover. Stage 1 stays stopped.
