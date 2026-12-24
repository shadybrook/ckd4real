# Quad-FC Rev B diagnostic review

Design rules for the 46 × 46 mm STM32H743 flight controller are in [DESIGN_STANDARDS.md](DESIGN_STANDARDS.md). The ngspice campaigns and the ranked changes are in [evidence/phase2/sim-review/REDESIGN.md](evidence/phase2/sim-review/REDESIGN.md). The unsigned requirements audit, the locked ratings, the frozen qualification harness, and the fab checklist are in [evidence/phase2/prototype/](evidence/phase2/prototype/).

The routed KiCad board is not in this checkout. These runs do not modify it, and they do not authorize applying power to a board.

The engine for this evidence is ngspice 42. A trace can be reused only with that engine and the saved netlist.

```sh
python3 model/accessory_power.py
python3 model/accessory_power.py --verify
python3 model/sense_front_end.py
python3 model/sense_front_end.py --verify
python3 model/motor_isolation.py
python3 model/motor_isolation.py --verify
python3 model/motor_series.py
python3 model/motor_series.py --verify
python3 model/motor_series.py --lead
python3 model/motor_series.py --verify-lead
python3 model/bec_rating.py
python3 model/bec_rating.py --verify
python3 model/qualify.py --smoke
python3 model/qualify.py --verify
python3 model/qualify.py --official
python3 model/lead_closed_form.py --verify
python3 model/bec_startup_probe.py --verify
```

Options for moving past the stop, including where the board file was last seen, are in [evidence/phase2/alternatives/](evidence/phase2/alternatives/README.md). They do not change the locked ratings.

`--official` exits without running the 512 draws until a routed board is in the checkout and the set is re-planned. The audit stays unsigned while sense and motor protection are layout-open. No order is placed from the checklist.
