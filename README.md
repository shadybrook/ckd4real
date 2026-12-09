# Quad-FC Rev B diagnostic review

Design rules for the 46 × 46 mm STM32H743 flight controller are in [DESIGN_STANDARDS.md](DESIGN_STANDARDS.md). The ngspice campaigns and the ranked changes are in [evidence/phase2/sim-review/REDESIGN.md](evidence/phase2/sim-review/REDESIGN.md).

The routed KiCad board is not in this checkout. These runs do not modify it, and they do not authorize applying power to a board.

The engine for this evidence is ngspice 42. A trace can be reused only with that engine and the saved netlist.

```sh
python3 model/accessory_power.py
python3 model/accessory_power.py --verify
python3 model/sense_front_end.py
python3 model/sense_front_end.py --verify
python3 model/motor_isolation.py
python3 model/motor_isolation.py --verify
```
