# balloon-net: a LoRa relay balloon network over India, launched from Mumbai

Feasibility study and first design, Dec 2026. Python 3 and numpy only.

## Verdict: GO WITH CHANGES

| question | answer |
|---|---|
| Achievable? | **Yes as a seasonal, partial-coverage, low-bandwidth relay network. No as "all of India, all year, from Mumbai alone".** |
| ₹3–4k per balloon with valve + sand + panel + battery? | **No.** That spec costs **≈ ₹13k** at prototype scale (≈ ₹7k at volume with hydrogen). Helium plus the latex envelope alone use up ₹3–4k. Only a **valve-less, ballast-less pico superpressure balloon fits: ₹3,080**. |
| Anyone doing it in India? | **No persistent LoRa balloon mesh exists.** Closest: Red Balloon Aerospace (superpressure envelopes, 2026), CubeSanchar and Rotbolt (single relay or LoRa flights), IMD radiosondes and the TIFR balloon facility (one-shot science). → [docs/PRIOR_ART.md](docs/PRIOR_ART.md) |
| Launch from Mumbai realistic? | **Not from the city** (Mumbai CTR/TMA). **Yes from 80–150 km inland**, with DGCA authorisation, an AAI NOTAM, and an IAF air-defence briefing. **Every balloon needs geofenced termination**, because January winds reach the Bangladesh/Myanmar border in 20–50 h. → [docs/REGULATIONS.md](docs/REGULATIONS.md) |
| How many balloons? | Winter: **1 steered valve/ballast launch a day → ~3 aloft → ~13 % of India covered** (≈ ₹3.9 lakh/month). About 4 a day → ~25 %, which is near the ceiling for a single site. Monsoon: Mumbai launches blow out to sea in about an hour. **≤ 6 % at any rate** unless you add an eastern site. → [docs/SIMULATION.md](docs/SIMULATION.md) |
| Bandwidth | About 80 short packets per hour per balloon at SF10 and 1 % duty. That supports SOS, texts and telemetry, not internet. |

Two surprises from the model, both worth posting about:
1. **Monsoon flips the sky.** Above 9 km the tropical easterly jet sends Mumbai balloons out over the Arabian Sea. The fix is to *steer down* into the 4–8.5 km shear zone, where westerlies below and easterlies above hold a balloon over the Deccan for 3+ days.
2. **The cheap balloon is not the cheap network.** In winter one steered ₹13k balloon a day covers more of India (13.4 %) than four ₹3k pico balloons a day (7.3 %), at about the same daily spend.

## Recommended plan

1. **Phase 0 (₹15–25k): two pico flights plus one ground gateway.** Tier A, launched inland of Mumbai in Jan–Mar under a DGCA/AAI NOTAM. It proves the link budget (SF10 at 12 km) and gives the first X content: live map plus "a message relayed 400 km from a ₹3k balloon".
2. **Phase 1 (₹60–80k): three Tier B valve/ballast flights.** Validate the valve flow, ballast auger, cold battery and ~80 h endurance, and steering against real forecasts. Same paperwork, ask for a **standing approval**.
3. **Phase 2: network trial.** One steered Tier B launch a day for a month in Nov–Feb, with Meshtastic-compatible firmware (`IN` region) so anyone's ₹2k node can use it. Add an **eastern launch partner (Kolkata or Bhubaneswar) for the monsoon**.
4. In parallel: switch to **hydrogen** (PESO compliance) and **factory-direct latex** to bring Tier B to ≈ ₹7k. Get a written **WPC** view on airborne SRD use, or use the amateur route for experiments.
5. Model improvements before Phase 2: fleet-aware steering to stop clumping, realistic forecast error, more months and years (QBO), and a 150 km geofence instead of the domain edge.

## What's in here

```
balloon-net/
├── README.md               this verdict
├── docs/
│   ├── PRIOR_ART.md        India + global prior art, with sources
│   ├── REGULATIONS.md      DGCA/AAI/IAF/WPC/PESO, permissions path
│   ├── SIMULATION.md       model, assumptions, link budget, fleet results
│   ├── ELECTRONICS.md      block diagram, part choices, power budget
│   └── COST_AND_WEIGHT.md  mass and INR per part, gas, what to cut
├── sim/
│   ├── winds.py            fetch + interpolate archived GFS winds (Open-Meteo)
│   ├── balloon.py          flight physics: zero-pressure vs superpressure, valve/ballast controller, steering
│   ├── geo.py              India outline, sun elevation, LoRa link budget
│   ├── fleet.py            Monte Carlo launch cadence → coverage, gateway reach, ₹/day
│   ├── render.py           SVG trajectory maps + animated HTML replay
│   └── mass_cost.py        BOM, mass, gas, power budget → out/mass_cost.md
├── data/gfs/               cached wind fields (git-ignored, ~16 MB each; refetch with winds.py)
└── out/                    results.md, mass_cost.md, trajectories_*.svg, animation.html
```

Quick start:

```bash
cd balloon-net && python3 sim/fleet.py jan2025 jul2025 && open out/animation.html
```

(fetch the winds first, see docs/SIMULATION.md)

## Content for X (@ckd4real)

- `out/animation.html`: screen-record the steered Tier B in January (balloons loitering over Maharashtra) against the fixed-altitude run (balloons streaking to Myanmar), and the July run (everything blown to sea). Toggle season and design in the page.
- `out/trajectories_*.svg`: static maps for single posts.
- Before posting any map, **redraw it on the Survey of India outline**. The polygon here is a coarse statistics mask, not a boundary map.
