# Simulation: trajectories, float physics, fleet size

Everything here can be rerun. It needs Python 3 and numpy only.

```bash
cd balloon-net
python3 sim/winds.py fetch 2025-01-01 2025-01-28 jan2025   # ~5 min, ~16 MB, cached in data/gfs/
python3 sim/winds.py fetch 2025-07-01 2025-07-28 jul2025
python3 sim/fleet.py jan2025 jul2025 --sites=mumbai,nagpur --rerun   # ~4 min -> out/results.md
python3 sim/render.py jan2025_mumbai jul2025_mumbai                  # SVG maps + out/animation.html
python3 sim/mass_cost.py                                             # out/mass_cost.md
python3 sim/geo.py                                                   # link-budget table
```

## Model

| part | what it does | file |
|---|---|---|
| Winds | **Archived GFS 0.25° runs** (Open-Meteo historical-forecast API, `gfs_seamless`) on a 2.5° grid, 5–37.5°N × 60–100°E, hourly, 10 pressure levels from 850 to 50 hPa (1.5–20.6 km): u, v, geopotential height, temperature. Interpolation is bilinear in space, linear in time, and in height through each column's geopotential. To use ERA5 instead, fill the same array from the CDS or Open-Meteo archive (`winds.py` docstring). | `sim/winds.py` |
| Buoyancy | Ideal gas, helium. Lift = ρ_air·V·g − (envelope + payload + ballast + gas)·g. Vertical speed is quasi-steady from drag (Cd 0.5, sphere). Horizontal motion is the wind. dt = 60 s. | `sim/balloon.py` |
| Day/night | Gas temperature = ambient + ΔT, with a 20-minute thermal lag. ΔT = +6 K (latex) or +10 K (foil) at high sun, −3 K or −5 K at night. The sun's elevation is computed from position and time. | `balloon.py` |
| **Zero-pressure (latex, Tier B)** | Volume follows the gas law, so free lift is almost independent of height and the balloon **never floats by itself**. Night cooling makes it sink (the controller drops ballast). Day heating makes it rise (the controller vents). Helium also permeates out at 0.5 %/h. This daily loss is what sets endurance. Burst if V > 36 m³ (350 g latex). | `fly()` |
| **Superpressure (foil, Tier A)** | Fixed volume of 0.20 m³. It floats where ρ_air·V = system mass. Day heating raises internal pressure (burst above 4 kPa over ambient) but not height. At night, if superpressure drops to zero, the envelope goes slack and it sinks. Permeation 0.03 %/h. | `fly()` |
| Controller | Velocity set-point from height error (±1 m/s max). Vent pulses of 0.02 g/s of helium, ballast pulses of 0.2 g/s. 20-minute lock-out between opposite actions. The flight ends when ballast is at its 30 g reserve and the balloon is 3 km under target, which is a controlled termination. | `fly()` |
| Steering | Every 6 h, pick from {13, 14.5, 16, 17.5, 19} km (or {4, 5.5, 7, 8.5} km in monsoon mode) the layer whose wind keeps the balloon over India. This assumes a perfect forecast. | `choose_altitude()` |
| Link budget | SX1262 at +22 dBm, 2.15 dBi each end, 6 dB of losses, datasheet sensitivity. Ground coverage = the smaller of the 3° elevation-mask radius and the radius with ≥10 dB margin at SF10. Balloon-to-balloon = line of sight with 5 km of clearance, capped by a 6 dB link margin. | `sim/geo.py` |
| Fleet | Launch every 3 h for 22 days, and fly every balloon. Over the middle 16 days, measure hourly the share of India's area within the coverage radius of a balloon, and how much of that area also has a multi-hop path to the launch-site gateway. Sub-sample to 1, 2, 4 or 8 launches per day. | `sim/fleet.py` |

The simulated endurance of about 80 h for Tier B with 500 g of ballast matches ValBal's reported 70–80 h flights. That is the main sanity check on the leak, thermal and controller parameters.

## Link budget (from `python3 sim/geo.py`)

| float | horizon radius (0° elevation) | ground coverage radius (3°, SF10, ≥10 dB) | balloon-to-balloon range | SF10 32-byte airtime |
|---|---|---|---|---|
| 6.5 km | ~290 km | 107 km | 407 km | 453 ms |
| 12 km (Tier A) | 391 km | 180 km | 598 km | 453 ms |
| 16 km | 451 km | 227 km | 749 km | 453 ms |
| 18.6 km (Tier B steering) | ~490 km | 256 km | 834 km | 453 ms |

At 12–19 km the coverage radius is set by the elevation mask, not by power: the link margin is still 10–15 dB at SF10. Ground nodes behind buildings or hills get less. A gateway with a Yagi reaches about 1.6× further.

## Results (Jan and Jul 2025, from `out/results.md`)

**Winter (Jan, the subtropical westerly jet), launching from Mumbai:**

| design | launches/day | balloons aloft | mean India coverage | coverage that also reaches the Mumbai gateway | ₹/day |
|---|---|---|---|---|---|
| Tier A pico (12 km, drifts) | 1 | 0.8 | 1.8 % | 0.3 % | 3,080 |
| Tier A pico | 4 | 3.4 | 7.3 % | 1.6 % | 12,320 |
| Tier A pico | 8 | 6.8 | 14.3 % | 12.2 % | 24,640 |
| Tier B fixed 16 km | 4 | 6.5 | 17.3 % | 15.0 % | 51,920 |
| **Tier B steering 13–19 km** | **1** | **3.1** | **13.4 %** | 7.3 % | **12,980** |
| Tier B steering | 4 | 12.6 | 24.6 % | 24.5 % | 51,920 |
| Tier B steering | 8 | 25.4 | 26.5 % | 26.4 % | 103,840 |

**Monsoon (Jul, the tropical easterly jet above 9 km), launching from Mumbai:** every balloon above 9 km is blown out over the Arabian Sea within about **1 hour of crossing the coast**. Coverage is 0.1–1.4 % at any launch rate. The only thing that works is **steering in the 4–8.5 km shear zone**, with the westerly monsoon flow below and the easterly jet above. That holds Tier B over Maharashtra and the Deccan for its full ~90 h, but it gives only 2.6 % coverage at 1/day, saturating near 6 %. This is mid-troposphere monsoon air with deep convection, rain and icing, none of which is modelled. Treat it as an optimistic upper bound.

**Nagpur** (central India) as the launch site is *worse* in winter: it is closer to the eastern exit. It is better in monsoon for the pico (7.7 % at 4/day versus 0.7 %) because the easterlies have more of India to cross going west.

## How many balloons

- **Theoretical floor** with perfectly placed balloons and hexagonal packing: about **19** Tier B balloons at 18.6 km, or about **39** Tier A at 12 km, to cover all of India. Winds make this impossible from a single launch site.
- **What one Mumbai site actually achieves:**
  - *Nov–Apr*: 1 steered Tier B launch a day keeps about 3 aloft and covers about 13 % of India (≈430,000 km²) for ≈ ₹3.9 lakh a month. Diminishing returns set in around 4 a day (25 %). The simple steering policy sends every balloon to the same "good" layer, so they clump. A fleet-aware policy that spreads balloons across layers is the obvious next model improvement. Pico balloons need about 15 a day (₹14 lakh a month) to match 25 %.
  - *Jun–Sep*: Mumbai cannot hold more than about 6 % at any rate. **Pan-India coverage in monsoon needs an eastern launch site** (Kolkata or Bhubaneswar; the easterlies then carry balloons west across the country), or month-long superpressure balloons that circle the globe and come back.
- **Per-rupee result:** in winter the steered valve-and-ballast balloon (your spec) gives **more coverage per rupee** than the ₹3k pico: 13.4 % for ₹12,980 a day versus 7.3 % for ₹12,320 a day. The cheap unit is not the cheap network.

## Assumptions and limits (read before quoting numbers)

1. **Perfect wind knowledge.** Steering uses the same GFS field it flies in. Real forecasts have errors (Loon's main pain point). Expect steering gains to shrink 20–40 %.
2. **One month per season, one year (2025).** The QBO shifts stratospheric winds at 18–20 km from year to year. Rerun with other months before planning.
3. **The 2.5° wind grid** smooths jets and convection. It is fine for synoptic drift, not for launch-day landing prediction. For launch-day use, use SondeHub/Tawhiri-style 0.25° predictions.
4. Not modelled: latex UV and ozone ageing, icing, rain loading, gravity waves, envelope failures, or radio interference among many ground users. Termination happens at the domain edge, not at a 150 km geofence, so coverage near the borders is slightly optimistic.
5. Coverage counts a ground cell as covered if the link closes at SF10 with ≥10 dB margin above 3° elevation. It does not check airtime capacity. At 1 % duty one balloon carries about 80 short packets an hour.
6. The India outline is a coarse polygon (3.26 M km² versus 3.29 M official), used for statistics only.
