# Simulation: trajectories, float physics, fleet size

Everything here can be rerun. It needs Python 3 and numpy only.

```bash
cd balloon-net
python3 sim/winds.py fetch 2025-01-01 2025-01-28 jan2025   # ~5 min, ~16 MB, cached in data/gfs/
python3 sim/winds.py fetch 2025-07-01 2025-07-28 jul2025
#   ... also apr2025, oct2025, jan2024, jul2024 (same command, other dates)
python3 sim/fleet.py jan2025 apr2025 jul2025 oct2025 --sites=mumbai,bhubaneswar --rerun
#   ~3.5 min per month and site; run several in parallel, one process per month/site
python3 sim/fleet.py --all                                           # re-tabulate every cached run -> out/results.md
python3 sim/render.py jan2025_mumbai jul2025_bhubaneswar             # SVG maps + out/animation.html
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
| Controller | Velocity set-point from height error (±1 m/s max). Vent pulses of 0.02 g/s of helium, ballast pulses of 0.2 g/s. 20-minute lock-out between opposite actions. The flight ends when ballast is at its 30 g reserve and the balloon is 3 km under target (a controlled termination), or at the geofence. | `fly()` |
| Steering | Every 6 h, pick from {13, 14.5, 16, 17.5, 19} km (or {4, 5.5, 7, 8.5} km in monsoon mode) the layer whose 6 h drift keeps the balloon over India and more than 400 km from a land border. | `choose_altitude()` |
| Forecast error | The steering decides on a **forecast**, not the truth: the GFS analysis plus a synthetic error with 3.5 m/s standard deviation per component (about 5 m/s vector RMSE, typical of tropical 200–250 hPa winds at 12–24 h lead), correlated 0.77 at 275 km and 0.35 at 550 km, 0.66 between adjacent levels and 0.78 over 6 h. The balloon then flies in the analysis. Open-Meteo has no archived pressure-level GFS forecasts at lead time, so this is modelled, not replayed. `-perfect` configs steer on the analysis as a reference. | `winds.ForecastField` |
| Fleet-aware steering | `-fleet` (and the monsoon mode) fly the whole fleet in lock-step. Each steering decision also penalises ending within 500 km (200 km in monsoon mode) of where the other floating balloons will be in 6 h. The penalty is capped so it can never outweigh staying over land or clear of the geofence. | `fly_fleet()` |
| Geofence | Every flight, both tiers, cuts down within **150 km of a land border** (Pakistan, China, Nepal, Bhutan, Bangladesh, Myanmar), on either side, or **more than 250 km out to sea**. Checked every 10 min. This replaces the old "fly until the wind grid ends" rule. Kolkata fails it at launch (65 km from Bangladesh), so the eastern site is Bhubaneswar. | `geo.geofence_violation()` |
| Link budget | SX1262 at +22 dBm, 2.15 dBi each end, 6 dB of losses, datasheet sensitivity. Ground coverage = the smaller of the 3° elevation-mask radius and the radius with ≥10 dB margin at SF10. Balloon-to-balloon = line of sight with 5 km of clearance, capped by a 6 dB link margin. | `sim/geo.py` |
| Fleet | Launch every 3 h for 22 days, and fly every balloon (fleet-aware configs are flown separately for each launch rate, because the fleet they spread against changes). Over the middle 16 days, measure hourly the share of India's area within the coverage radius of a balloon, and how much of that area also has a multi-hop path to the launch-site gateway. Sub-sample to 1, 2, 4 or 8 launches per day. | `sim/fleet.py` |

The simulated endurance of about 80 h for Tier B with 500 g of ballast matches ValBal's reported 70–80 h flights. That is the main sanity check on the leak, thermal and controller parameters.

## Link budget (from `python3 sim/geo.py`)

| float | horizon radius (0° elevation) | ground coverage radius (3°, SF10, ≥10 dB) | balloon-to-balloon range | SF10 32-byte airtime |
|---|---|---|---|---|
| 6.5 km | ~290 km | 107 km | 407 km | 453 ms |
| 12 km (Tier A) | 391 km | 180 km | 598 km | 453 ms |
| 16 km | 451 km | 227 km | 749 km | 453 ms |
| 18.6 km (Tier B steering) | ~490 km | 256 km | 834 km | 453 ms |

At 12–19 km the coverage radius is set by the elevation mask, not by power: the link margin is still 10–15 dB at SF10. Ground nodes behind buildings or hills get less. A gateway with a Yagi reaches about 1.6× further.

## Results (four months of 2025 plus Jan and Jul 2024, from `out/results.md`)

All numbers below include the 150 km border geofence and, for steered configs, forecast error. Coverage is the mean share of India's area under at least one relay. "gw" is the part of that area whose relay also reaches the launch-site gateway through the mesh.

**Best flyable plan per month (2025):**

| month | site | 1 launch/day | 4 launches/day | 8 launches/day |
|---|---|---|---|---|
| Jan | **Mumbai** | Tier B fleet 12.6 % (gw 7.8 %) | Tier B fleet 23.2 % | Tier B fleet 27.9 % |
| Apr | **Mumbai** | Tier B fleet 8.4 % (gw 7.4 %) | Tier B fleet 14.1 % | Tier B fleet 15.4 % |
| Jul | **Bhubaneswar** | Tier A pico 3.8 % (gw 1.0 %) | Tier A pico 11.8 % | Tier B fixed 16 km 17.3 % |
| Jul | Mumbai | Tier B monsoon 2.7 % | Tier B monsoon 5.4 % | Tier B monsoon 7.9 % |
| Oct | **Bhubaneswar** | Tier B fleet 12.3 % (gw 11.3 %) | Tier B fleet 18.9 % | Tier B fleet 19.4 % |
| Oct | Mumbai | Tier B fleet 10.6 % (gw 9.6 %) | Tier B fleet 17.2 % | Tier B fleet 18.4 % |

Bhubaneswar is useless in Jan (≤ 4 %): the westerly jet carries everything to the Bangladesh/Myanmar geofence within a day. Nagpur is between the two sites in every month tested.

**What each simulator upgrade changed (Jan 2025, Mumbai, Tier B steering):**

| upgrade | 1/day | 4/day | 8/day | what it means |
|---|---|---|---|---|
| Old model (no geofence, perfect forecast) | 13.4 % | 24.6 % | 26.5 % | the earlier headline |
| + 150 km geofence | 12.3 % | 22.2 % | 23.7 % | about 10 % less coverage; 80 of 175 flights now end in a border cut-down instead of drifting into Myanmar |
| + forecast error (3.5 m/s) | 12.1 % | 21.7 % | 23.7 % | **almost no loss.** Choosing among five layers every 6 h is coarse enough that a 5 m/s error rarely flips the choice |
| + fleet-aware spreading | 12.6 % | 23.2 % | 27.9 % | +1 to +4 points. Best gains: Apr Mumbai 2/day (9.6 → 13.4 %), Oct Bhubaneswar 1/day (9.5 → 12.3 %) |

**Year to year:** January 2024 from Mumbai is **15–25 % worse** than January 2025 (Tier B fleet 9.2 / 19.5 / 21.9 % at 1 / 4 / 8 a day, against 12.6 / 23.2 / 27.9 %). July from Bhubaneswar is the same within a point in both years (Tier A pico 10.6 % against 11.8 % at 4/day). Stratospheric winds at 18–20 km change with the QBO, so plan winter capacity on the worse year. Two years is still a small sample.

**The headline change:** clumping was not the main limit. Spreading the fleet out helps a little, but in every month the ceiling is set by the winds and the geofence. Balloons reach a border or the sea within 1–3 days whatever they do, so coverage per launch saturates at 15–28 %.

## How many balloons

- **Theoretical floor** with perfectly placed balloons and hexagonal packing: about **19** Tier B balloons at 18.6 km, or about **39** Tier A at 12 km, to cover all of India. The winds make this unreachable.
- **A realistic two-site network** (Mumbai Nov–May, Bhubaneswar Jun–Oct, one ground station at each):
  - *1 Tier B a day* keeps 2–3 aloft and covers **8–13 %** of India (≈ 260,000–420,000 km²) for ≈ ₹3.9 lakh a month at today's ₹12,980 per balloon. If most payloads are recovered and reused (₹2–3k per flight for envelope and gas), that is ≈ ₹0.8–1 lakh a month.
  - *4 a day* covers **14–23 %** for ≈ ₹15.6 lakh a month new, ≈ ₹3–4 lakh a month with reuse.
  - In monsoon, cheap Tier A picos from Bhubaneswar are competitive (11.8 % at 4/day for ₹12,320 a day), because the easterly jet carries them west across the whole country.
- **Per-rupee result:** steered Tier B still beats the pico from Mumbai in winter (12.6 % against 1.5 % at 1/day). The cheap unit is not the cheap network, except in the monsoon from the east coast.

## Assumptions and limits (read before quoting numbers)

1. **Forecast error is synthetic.** Steering uses the analysis plus a modelled 3.5 m/s error, and the result barely moves. Real errors near jets and convection are larger and not Gaussian, and the real ensemble is not available here. Treat "forecast error costs < 1 point" as optimistic until it is replayed against archived GFS forecast files (NOAA NOMADS/AWS GRIB, pressure levels at +12/+24 h).
2. **Six months over two years.** Jan/Apr/Jul/Oct 2025 and Jan/Jul 2024. Feb–Mar, May–Jun and Aug–Sep were not run, and two winters already differ by 15–25 %.
3. **The 2.5° wind grid** smooths jets and convection. It is fine for synoptic drift, not for launch-day landing prediction. For launch-day use, use SondeHub/Tawhiri-style 0.25° predictions.
4. Not modelled: latex UV and ozone ageing, icing, rain loading, gravity waves, envelope failures, or radio interference among many ground users. The geofence is a fixed rule checked every 10 min. A real one would predict the next hour's track and cut down earlier in fast jets.
5. Coverage counts a ground cell as covered if the link closes at SF10 with ≥10 dB margin above 3° elevation. It does not check airtime capacity. At 1 % duty one balloon carries about 80 short packets an hour.
6. The India outline is a coarse polygon (3.26 M km² versus 3.29 M official), used for statistics only.
