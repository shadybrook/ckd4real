# Vent valve, sand doser, and knowing how much sand is left

This covers the two printed actuators the L1 board drives, and how the board can tell how much sand it has dropped with no load cell.

| | file | parts | printed mass | board pads |
|---|---|---|---|---|
| Vent valve (any balloon) | `cad/valve.py` | base, rotor, cage, plus a clamp ring **or** a neck spigot | 31 g, **~47 g** with motor and screws | M2A/M2B (DRV8837 #2); hall on SDA |
| Sand doser | `cad/doser.py` | hopper, rotor, motor plate, lid | 53 g, ~65 g with motor | M1A/M1B (DRV8837 #1); hall on HAL |
| Sand-left estimator | `sim/sand_estimate.py` | — | — | firmware, no extra hardware |

```bash
cad/.venv/bin/python cad/valve.py      # valve STLs + flow table
cad/.venv/bin/python cad/doser.py      # doser STLs
cad/.venv/bin/python cad/render.py cad/stl cad/valve_render.png valve
python3 sim/sand_estimate.py           # out/sand_estimate.md + .svg
```

## 1. Universal vent valve

![valve](../cad/valve_render.png)

**How it works:** it is a rotary shear valve, the same idea as the sand doser. A printed rotor with three ports sits on a base with three matching ports. The N20 motor turns it 60° to open (ports line up) or close (ports over solid land).
- **No spring and no rubber seal**, so there is nothing to freeze or stick. The sliding faces scrape off any frost.
- **A magnet on the rotor sits under a hall sensor when closed**, so the board knows the valve really shut. It doesn't have to trust motor timing.
- **With the motor off, the valve stays where it is.** If it fails open, the balloon loses gas and comes down, and the cut-down and parachute handle the rest. That is the safe direction to fail.

**Fits any balloon, with two adapters on the same 6 × M3 bolt pattern:**

| adapter | for | how | gas goes |
|---|---|---|---|
| **A: film clamp ring** | polyethylene tetroons (Tier L / L+), any film envelope | Cut a 44 mm hole near the top. Put butyl tape on both faces, sandwich the film between the base (outside) and the ring (inside), and fit 6 × M3 screws. | out the top, where the gas is |
| **B: neck spigot** | latex weather balloons (Tier B), foil or any balloon with a neck | Push the neck over the two barbs and fit two cable ties. The payload hangs from the base's eyelets. | down, out of the neck |

**Flow, from the `cad/valve.py` output:** the open area is 196 mm², the same as a 15.8 mm hole.

| case | pressure inside the valve | vent rate | lift lost per minute open | leak when closed (0.1 mm gap) |
|---|---|---|---|---|
| Tier L+ (4.8 m tetroon, 17 km, H₂) | 5 Pa | 37 mg/s | 29 g/min | 0.006 mg/s, about 5 % of the film's own H₂ loss |
| Tier L (2.65 m tetroon, 12 km, H₂) | 6 Pa | 61 mg/s | 49 g/min | 0.016 mg/s |
| Tier B (latex, neck, 17 km, He) | 100 Pa (ASSUMED, measure it) | 233 mg/s | 86 g/min | 0.23 mg/s |

- **Why so little pressure:** a zero-pressure balloon only pushes on its top by the weight of air its gas column displaces, a few pascals. That's why the valve has to sit at the top of a polyethylene envelope.
- **Pulse length:** to shed 5 g of lift on Tier L+, open the valve for about 10 s.
- **Motor choice:** use a faster N20 than the doser's, 30–100 rpm, so a 60° move takes 0.1–0.3 s.

**Wiring:**
- Motor to M2A/M2B, on the board's second driver.
- Valve hall sensor to the **SDA pad**, which the firmware sets up as a plain input instead of I²C. Power it from the 3V3 and GND pads next to it.
- **Wire run:** in film mount the valve is 4–5 m above the payload on Tier L+. Run 4 strands of 0.2 mm enamelled wire along the envelope seam, about 5 g.

**Fill through the valve (valved balloons, as WindBorne does):**
- **No appendix:** a balloon with this valve doesn't need an open appendix. Command the rotor open, push the fill hose over the cage and fill against the weighed bucket.
- **Close and check:** close it and confirm that the hall sensor reads closed.
- **Overfill is safe:** if it was overfilled, the controller vents the extra on the ascent.
- **Stick a tape stress patch** on the film before cutting the 44 mm hole ([HOME_BUILD.md](HOME_BUILD.md) step 8).
- **Pre-launch self-test** (WindBorne runs one at the launch rig): open, close and read the hall sensor, then do one doser pocket and check its hall count.

**Before flying it:**
- **Spin test:** 24 h at −40 °C in a freezer, 500 open/close cycles.
- **Leak test:** on a sealed test bag, weigh it over 24 h.
- **Pull test:** for the neck spigot, hang 3× the payload weight from it.
- **Simulator mismatch:** the Tier L+ results assumed 30 g for the valve. The real valve is about 47 g plus 5 g of wire, so expect a float about 150–200 m lower than `out/results.md` shows.

## 2. Sand doser: what changed

- **One magnet per pocket:** the rotor now has four magnets, one per pocket, instead of one per turn. Each hall pulse is one pocket emptied, 0.62 g.
- **Faster jam detection:** the board sees a stall within a quarter turn, not a whole one.
- **Better counting:** the count error is now about ±0.6 g, not ±2.5 g.
- Everything else is the same: it can't leak with the motor off, it uses PETG or ASA, and it holds 250 g. See `docs/TIER_L.md` §2.

## 3. How much sand is left, with no load cell?

Three things the board can already measure, combined in a small particle filter (`sim/sand_estimate.py`):

1. **Hall counts:** grams dropped = pockets × grams per pocket, calibrated on the bench.
   - It's precise from dose to dose.
   - It's **blind to two failures**: sand that packs differently in flight (damp or cold), and a **bridged hopper**, where the sand arches over the outlet, the rotor spins and the pockets come up empty while the count keeps going.
2. **Dose response:** dropping sand makes the balloon lighter. At float its ceiling rises by about **13 m per gram** on a 640 g balloon (density scale height × grams ÷ mass). While it's sinking at night, the climb rate changes instead.
   - GPS sees this, with about ±1 g of noise per dose.
   - A run of doses that move nothing gets caught in minutes.
3. **Daily ceiling:**
   - **The physics:** with the film full and the neck open, the balloon floats where air density × volume × (1 − gas/air molar mass) = total mass.
   - **Calibration:** the launch mass is weighed, so the first afternoon's ceiling calibrates the volume.
   - **What it gives:** every later afternoon's ceiling gives total mass to about ±5 g.
   - **The confounder:** air slowly leaks into the hydrogen and lowers its lift by about 1 % a day, and the filter estimates that rate at the same time as the sand.

![sand estimate](../out/sand_estimate.svg)

**Results (`out/sand_estimate.md`, 6-day flights, about 50 g of sand a day):**

| scenario | day 2: true / counts only / filter | when "reserve 20 g" is called, true sand left: counts / **filter, cautious** | bridging caught after |
|---|---|---|---|
| Nominal | 144 / 142 / 147 g | 23 g / **26 g** | — |
| Sand packs 12 % lighter in flight | 157 / 142 / 156 g | 51 g / **31 g** | — |
| Hopper bridges 3 h on day 2 | 144 / 142 / 146 g | 50 g / **29 g** | **30 min** |
| Fast air ingress, 2.5 %/day | 150 / 142 / 155 g | 37 g / **21 g** | — |

- **Counts alone are fine when nothing goes wrong.** When something does, they believe the hopper is empty while 37–51 g is still in it. That's most of a day of flight thrown away.
- **The filter's cautious rule** ("reserve reached once there's a 5 % chance we're below 20 g") calls it with **21–31 g truly left in every case**.
- **The filter's plain average runs slightly optimistic** (9–16 g left), so the firmware should use the cautious rule.
- **A bridged hopper is caught within about 30 min.** The firmware then reverses the rotor, pulses it, and if needed shakes the hopper with short reversals.

**Firmware recipe (fits the STM32WL easily):**
1. Keep 200 particles, each holding grams-per-pocket bias, air-ingress rate, grams left, and a bridged flag. That's 4 floats each, 3.2 KB.
2. On every dose:
   - move each particle by the pockets counted;
   - then compare the altitude change over the next 10 min (or the climb-rate change while sinking) against each particle's prediction, using σ = 1 g;
   - re-weight the particles and resample.
3. Once a day, when the balloon sits at its afternoon ceiling: re-weight using the ceiling height relative to day 1, with σ = 0.75 % of mass.
4. Report the grams left, the 90 % band and P(bridged) in every LoRa telemetry packet.
5. **Rules:**
   - if P(bridged) > 0.8, run the anti-bridging routine;
   - if the 5 % bound drops below the reserve, stop using sand for steering and keep the rest for the final night.

**Bench calibration, once per batch of sand (10 min):**
1. Fill the hopper.
2. Run 200 pockets into a cup and weigh it on a 0.1 g kitchen scale. Divide by 200 to get grams per pocket.
3. Repeat at freezer temperature, −20 °C.
4. Load the colder figure into the firmware. The filter learns the rest in flight.

**ASSUMED, to measure on the first flights:**
- pocket-to-pocket scatter, 4 %;
- dose-response noise, 1 g: the biggest unknown, because it depends on how much the air itself moves the balloon up and down;
- day-to-day ceiling noise, 0.75 %;
- air ingress, 1 ± 0.7 %/day.

The model includes all of these, so they can be swapped for measured values later. The first flights' telemetry should log altitude every 30 s around each dose.
