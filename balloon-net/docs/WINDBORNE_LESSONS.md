# What WindBorne Systems does, and what we copy

Source: SmarterEveryDay episode 318, "New Weather Balloons Are MINDBLOWING" (Nov 2026), a tour of WindBorne Systems. They had about 600 steerable balloons aloft at once, launched from about 16 sites, and were building about 1,000 a month. Everything below is from the video. Details they didn't show (prices, film grade, modem model) are not guessed here.

| What they do | What we do now | Where |
|---|---|---|
| **Envelope:** one long tube of very thin plastic ("five times thinner than a hair", our 15–20 µm range), made on their own continuous machines from a roll | Same idea, by hand: a tetroon from 20 µm LDPE, all straight seams | [HOME_BUILD.md](HOME_BUILD.md) |
| **Vent valve at the top**, long thin wire down to a 4-pin connector, actuator self-test before launch | Same: the printed rotary valve, a 4-wire lead, and a self-test that opens it, closes it and checks the hall sensor before launch | [VALVE_AND_BALLAST.md](VALVE_AND_BALLAST.md) |
| **Fill through the vent**, balloon folded in half; no open bottom tube; the controller vents if it was overfilled | Valved balloons (Tier S, L+) fill through the valve and drop the appendix. Tier L, which has no valve, keeps its open appendix | HOME_BUILD.md §8 |
| **Stress patch** around the valve hole before cutting it | Added to the build steps | HOME_BUILD.md §5 step 8 |
| **Half full at launch**, so it can grow as it climbs | Same: fill to weight, 28–35 % full | `sim/envelope_design.py` |
| **Altitude by venting and dropping sand**; flights end when the sand runs out, usually before the gas does | Same, which is why the sand-left estimator exists | VALVE_AND_BALLAST.md §3 |
| **"String bean" ballast:** sand spread along a long thin sleeve so a plane strike hits less mass per area | Tier S: a long sand sleeve feeding the doser, not one heavy hopper | `sim/mass_cost.py` Tier S |
| **"Luxor" Mylar pyramid** over the electronics: reflects the Earth's infrared onto the battery at night (−80 °C at 25 km) | Mylar shield over L1, S1 and the LiPo on Tier S | Tier S parts list |
| **Lithium battery under foam, two solar panels** | Tier S: 1S LiPo plus 2× 1 W panels via the S1 board; Tier L keeps lithium primaries | [COMMS.md](COMMS.md) §1 |
| **Iridium on every balloon**, a report every 7–10 min, flight plans sent up | Iridium on a few Tier S "shepherds" only, reporting every 15–30 min and carrying Tier L telemetry heard over LoRa | COMMS.md |
| **No ADS-B on the balloon** (power-hungry, so heavy, so *less* safe); FlightAware's global ADS-B feed on the ground; conflicts predicted with uncertainty cones; avoidance by flight plan | Same plan: ground feed plus our own RTL-SDR receivers, Monte Carlo conflict check, `AVOID` command | COMMS.md §4 |
| **Most of the fleet stays out of airline cruise levels** | Our gap: Tier L floats at 10–12 km, right in the cruise band. Prefer floats above 13.7 km | COMMS.md §4 |
| **Phone ATC before every launch**; the FAA and NORAD get a live position site; they self-reported a 737 strike to the NTSB within about 36 h | Same: call before launch, a live page for AAI/IAF, a written incident procedure | COMMS.md §4, REGULATIONS.md |
| **"Safe altitude" floor** above clouds and icing; flight controllers set bands and "effort" | `SAFE_ALT` and `SET_BAND` (with effort) commands | COMMS.md §2 |
| **Cheap enough to lose:** new flight controllers deliberately crash one; the fleet covers the gap | The same philosophy, and the reason for many cheap Tier L balloons | README |
| **Recovery sticker** in five languages with a QR code; finders get return postage and a hat | Sticker in English, Hindi, Marathi and Gujarati with a QR form | HOME_BUILD.md §8 |
| **Sensor calibration** in a temperature chamber with a vacuum chamber inside, many boards at once, one reference unit kept in every run | Later: we use the GPS altitude for control, so pressure calibration matters only for weather data | — |
| **PCBs made by a factory; only integration in house** | Same: JLCPCB assembles L1 and S1 | `hw/` |

## What doesn't transfer

- **Scale and budget.** Custom envelope machines, 16 launch sites and a mission-control team belong to a funded company. We hand-build and accept a slower first year.
- **Height.** Their envelopes reach 25 km. Our home tetroons reach 10–12 km, Tier L+ reaches 14.5–19 km. Higher is safer for aviation and better for the network, so improving the film and the seams is worth the effort.
- **Iridium on every balloon.** It works for them because each balloon is worth weeks or months of data. A ₹3.5k Tier L flying for about 6 days can't carry a ₹25k modem, so the mixed fleet is our answer.
