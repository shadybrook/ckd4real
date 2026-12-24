# balloon-net: a LoRa relay balloon network over India, launched from Mumbai

Feasibility study and first design, Dec 2026. Python 3 and numpy only.

## Verdict: GO WITH CHANGES

| question | answer |
|---|---|
| Achievable? | **Yes as a seasonal, partial-coverage, low-bandwidth relay network. No as "all of India, all year, from Mumbai alone".** |
| ₹3–4k per balloon with valve + sand + panel + battery? | **Yes, with a locally built envelope.** **Tier L** is a heat-sealed LLDPE "tetroon" (₹100 of agri film; its open neck acts as the gas valve), hydrogen, a 3D-printed sand doser and our L1 flight board, for **₹3,467**. It covers about as much as the ₹3k pico, though. **Tier L+** (a 4.8 m tetroon plus a printed vent valve, steering at 14.5–19 km) reaches **80–96 % of the imported-latex Tier B's winter coverage for ≈ ₹4.1k against ₹13k**, if the film survives the −80 °C tropopause (test it in dry ice first). → [docs/TIER_L.md](docs/TIER_L.md) |
| Anyone doing it in India? | **No persistent LoRa balloon mesh exists.** Closest: Red Balloon Aerospace (superpressure envelopes, 2026), CubeSanchar and Rotbolt (single relay or LoRa flights), IMD radiosondes and the TIFR balloon facility (one-shot science). → [docs/PRIOR_ART.md](docs/PRIOR_ART.md) |
| Launch from Mumbai realistic? | **Not from the city** (Mumbai CTR/TMA). **Yes from 80–150 km inland**, with DGCA authorisation, an AAI NOTAM, and an IAF air-defence briefing. **Every balloon needs geofenced termination**, because January winds reach the Bangladesh/Myanmar border in 20–50 h. → [docs/REGULATIONS.md](docs/REGULATIONS.md) |
| How many balloons? | With a 150 km border geofence and forecast error modelled: **1 steered valve/ballast launch a day → 2–3 aloft → 9–13 % of India in winter** (≈ ₹3.9 lakh/month new, ≈ ₹1 lakh with payload reuse). 4 a day → 20–23 %; the ceiling is 22–28 % because every balloon reaches a border or the sea within 1–3 days. **Two sites are needed:** Mumbai Nov–May, **Bhubaneswar Jun–Oct** (monsoon: 11–12 % at 4 ₹3k picos a day, against ≤ 5 % from Mumbai). → [docs/SIMULATION.md](docs/SIMULATION.md) |
| Bandwidth | About 80 short packets per hour per balloon at SF10 and 1 % duty. That supports SOS, texts and telemetry, not internet. |
| Far-away balloons? | **Iridium "shepherds" (Tier S, ≈ ₹34k)** report from anywhere and take commands. They carry the cheap Tier L fleet's telemetry, heard over LoRa. **No ADS-B on the balloons**: aircraft avoidance runs on the ground from an ADS-B feed, as WindBorne does. → [docs/COMMS.md](docs/COMMS.md) |

Two surprises from the model, both worth posting about:
1. **Monsoon flips the sky.** Above 9 km the tropical easterly jet sends Mumbai balloons out over the Arabian Sea. The fix is to *move the launch site east*: from Bhubaneswar the same jet carries balloons west across the whole country. Steering down into the 4–8.5 km shear zone also holds a Mumbai balloon over the Deccan for 3+ days, but covers less.
2. **The cheap balloon is not the cheap network (in winter).** From Mumbai in January one steered ₹13k balloon a day covers more of India (12.6 %) than four ₹3k pico balloons a day (5.9 %), at about the same daily spend. In the monsoon, from the east coast, the pico wins.
3. **The ₹100 envelope.** A tetrahedron of agricultural polyethylene, two heat seals and an open neck, does the job of a ₹3,800 imported latex balloon plus its gas valve. Excess gas just spills out the bottom.
4. **Smarter steering barely helps.** Forecast error costs under a point, and spreading the fleet out adds only 1–4 points. The winds and the geofence set the ceiling, not the algorithm.
5. **Fly where WindBorne flies.** A 4.9 m, ₹5.4k Tier H tetroon of 15 µm cold-rated film holds 16–20.5 km, above every airliner. From Mumbai in January it covers 13.2 % of India at one launch a day (Tier L+: 10.1 %) and halves border cut-downs. In April and October the stratospheric easterlies push it out to sea, so launch from Bhubaneswar then. → [docs/TIER_H.md](docs/TIER_H.md)

## Recommended plan

0. **Bench (≈ ₹30k): build the L1 board and doser.** Order 10 assembled boards (`hw/fab/`, about ₹25k), print the doser (`cad/`), heat-seal a small tetroon, and run the tests in `docs/TIER_L.md` §5, starting with the dry-ice film test.
1. **Phase 0 (₹15–25k): two pico flights plus one ground gateway.** Tier A, launched inland of Mumbai in Jan–Mar under a DGCA/AAI NOTAM. It proves the link budget (SF10 at 12 km) and gives the first X content: live map plus "a message relayed 400 km from a ₹3k balloon".
2. **Phase 1 (₹60–80k): three Tier B valve/ballast flights.** Validate the valve flow, ballast auger, cold battery and ~80 h endurance, and steering against real forecasts. Same paperwork, ask for a **standing approval**.
3. **Phase 2: network trial.** One steered Tier B launch a day for a month in Nov–Feb, with Meshtastic-compatible firmware (`IN` region) so anyone's ₹2k node can use it. Add an **eastern launch site at Bhubaneswar for Jun–Oct**. Kolkata is too close to Bangladesh for the geofence.
4. In parallel: switch to **hydrogen** (PESO compliance) and **factory-direct latex** to bring Tier B to ≈ ₹7k. Get a written **WPC** view on airborne SRD use, or use the amateur route for experiments.
5. Model work left before Phase 2: replay real archived GFS forecasts (NOMADS GRIB) instead of synthetic error, run the missing months (Feb–Mar, May–Jun, Aug–Sep), and add a predictive geofence. Fleet-aware steering, forecast error, a 150 km geofence and 2024/2025 winds are already in.

## What's in here

```
balloon-net/
├── README.md               this verdict
├── docs/
│   ├── PRIOR_ART.md        India + global prior art, with sources
│   ├── REGULATIONS.md      DGCA/AAI/IAF/WPC/PESO, permissions path
│   ├── SIMULATION.md       model, assumptions, link budget, fleet results
│   ├── ELECTRONICS.md      block diagram, part choices, power budget
│   ├── COST_AND_WEIGHT.md  mass and INR per part, gas, what to cut
│   ├── TIER_L.md           local ₹3.5k balloon: tetroon envelope, sand doser, L1 board, test plan
│   ├── VALVE_AND_BALLAST.md  universal vent valve, sand doser, sand-left estimate without a load cell
│   ├── HOME_BUILD.md       build the tetroon at home from plastic sheet: size, shopping list, sealing, fill by weight
│   ├── TIER_H.md           WindBorne height (16–20.5 km, above FL510): 4.9 m 15 µm tetroon, M10 GNSS, flight results
│   ├── COMMS.md            Iridium shepherds + LoRa + ground ADS-B: wiring, message formats, aircraft avoidance
│   └── WINDBORNE_LESSONS.md  what WindBorne Systems does (SmarterEveryDay 318) and what we copied
├── fw/                     flight firmware for the L1 (STM32WLE5): controller, sand estimator, mesh, Iridium, geofence; `make -C fw test`
├── hw/                     L1 flight board and S1 Iridium power board: generated KiCad boards, router, JLC files, COST*.md
├── cad/                    doser.py (sand doser), valve.py (universal vent valve), render.py -> stl/, pictures
├── sim/
│   ├── winds.py            fetch + interpolate archived GFS winds (Open-Meteo)
│   ├── balloon.py          flight physics: latex, superpressure, open-neck PE; valve/ballast controller, steering
│   ├── geo.py              India outline, sun elevation, LoRa link budget
│   ├── fleet.py            Monte Carlo launch cadence → coverage, gateway reach, ₹/day
│   ├── render.py           SVG trajectory maps + animated HTML replay
│   ├── mass_cost.py        BOM, mass, gas, power budget → out/mass_cost.md
│   ├── sand_estimate.py    grams of sand left from hall counts + altitude (no load cell)
│   ├── tier_h_compare.py   Tier H vs Tier L+ fleets → out/tier_h.md
│   └── envelope_design.py  tetroon edge, cut sizes and fill weight for a given film → out/envelope_design.md
├── data/gfs/               cached wind fields (git-ignored, ~16 MB each; refetch with winds.py)
└── out/                    results.md, mass_cost.md, trajectories_*.svg, animation.html
```

Quick start:

```bash
cd balloon-net && python3 sim/fleet.py --all && open out/animation.html
```

(fetch the winds first, see docs/SIMULATION.md)

## Content for X (@ckd4real)

- `out/animation.html`: screen-record the steered Tier B in January (balloons loitering over Maharashtra) against the fixed-altitude run (balloons streaking to Myanmar), the July run from Mumbai (everything blown to sea), and July from Bhubaneswar (balloons crossing the whole country westward). Toggle season and design in the page.
- `out/trajectories_*.svg`: static maps for single posts.
- Before posting any map, **redraw it on the Survey of India outline**. The polygon here is a coarse statistics mask, not a boundary map.
