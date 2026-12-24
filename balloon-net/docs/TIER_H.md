# Tier H: flying where WindBorne flies (16–20.5 km)

WindBorne keeps its balloons out of the airline cruise band and works up to about 25 km. **Tier H** is the Tier L balloon moved up there:
- a thinner, cold-rated film;
- a bigger tetroon;
- a GNSS that works above 18 km;
- the same L1 board, valve and doser.

Sizes come from `sim/envelope_design.py`. Flights come from `sim/tier_h_compare.py`, which writes `out/tier_h.md`.

## Why 16–20.5 km

- **Above all traffic.** FL510 is 15.5 km, the ceiling of every airliner and business jet. Above it there is nothing to avoid, so the `AVOID` command and most ADS-B conflict checks become a formality. The firmware's default safe floor is 15.6 km.
- **Above the weather.** No icing, no convective tops except the very tallest monsoon cells.
- **Where the wind data stop.** Our archived GFS winds end at 50 hPa (20.7 km). Tier H is steered between 16 and 20.5 km so the sim never extrapolates. A real flight could go higher.

## The balloon

| | Tier H (LoRa only) | Tier S at Tier H height (Iridium) |
|---|---|---|
| film | 15 µm metallocene LLDPE, cold-rated | same |
| full at | 20.5 km | 20.5 km |
| edge a | **4.92 m** | 5.14 m |
| volume | 14.1 m³ | 16.0 m³ |
| cut (one sheet, folded) | 9.87 × 4.28 m | 10.29 × 4.46 m |
| envelope | 616 g | 669 g |
| payload + sand | 230 g + 300 g | 331 g + 300 g |
| system (no gas) | **1143 g** | 1300 g |
| launch gas | 1.17 m³ H₂, about 8 % of the bag | 1.32 m³ H₂ |
| cost with H₂ | **≈ ₹5.4k** | ≈ ₹34k |

The full parts lists are in `out/mass_cost.md`. At launch the bag looks almost empty: the gas expands about 12× on the way up. **Fill through the valve against a bucket**, as in [HOME_BUILD.md](HOME_BUILD.md) §8. There is no appendix.

### What changes from Tier L

- **Film:**
  - 15 µm mLLDPE from a film converter, not a hardware store. Ask for the brittleness temperature.
  - A sample must pass the dry-ice bend test, folded at −78 °C without cracking. The tropopause over India averages −75 °C, and ordinary LDPE goes brittle there.
  - Make the stress patch on the film before cutting the valve hole, as WindBorne does.
- **GNSS: a u-blox MAX-M10S** in place of the ATGM336H.
  - Under the COCOM limit, consumer GNSS stops reporting above 18 km. In *airborne <1g* mode (dynamic model 6) the M10 keeps a fix well above our 20.5 km ceiling (u-blox lists 50 km for the airborne models on the M8; confirm the M10 figure in its integration manual).
  - The M10S fits the L1's u-blox MAX footprint.
  - The firmware sends the mode command at boot (`gnss_airborne_cmd`). Check that the M10 answers with UBX-ACK. The CASIC command for the ATGM336H stays for Tier L.
- **Mylar shield** over the board and cells. The climb crosses −75 °C.
- **Valve on every Tier H.** An open appendix at 20 km spills gas every afternoon and the balloon sinks every night. Valve-and-sand steering is what holds the band.

## Flights (real archived GFS winds, 150 km geofence, forecast error)

Same model as `sim/fleet.py`: one launch every 3 h, measured over a month. Tier L+ is the valved 4.8 m tetroon steering 14.5–19 km.

| month, site | config | median float | mean flight | 1/day | 4/day | gw 1/day | flights end by |
|---|---|---|---|---|---|---|---|
| Jan, Mumbai | Tier L+ | 18.4 km | 46 h | 10.1 % | 22.2 % | 5.4 % | sand out 85, border 79, sea 11 |
| Jan, Mumbai | **Tier H** | **19.8 km** | **57 h** | **13.2 %** | **23.4 %** | **10.0 %** | sand out 142, border 29, sea 4 |
| Apr, Mumbai | Tier L+ | 17.1 km | 43 h | 5.8 % | 11.6 % | 4.8 % | sand out 114, sea 51 |
| Apr, Mumbai | Tier H | 18.6 km | 50 h | 5.2 % | 9.4 % | 5.2 % | sand out 134, sea 41 |
| Oct, Mumbai | Tier L+ | 15.5 km | 41 h | 6.4 % | 11.7 % | 5.8 % | sand out 121, sea 51 |
| Oct, Mumbai | Tier H | 15.7 km | 30 h | 3.0 % | 4.7 % | 2.8 % | **sea 115** |
| Oct, Bhubaneswar | Tier L+ | 17.0 km | 49 h | 8.7 % | 14.1 % | 8.0 % | sand out 138, sea 23 |
| Oct, Bhubaneswar | **Tier H** | 17.2 km | 55 h | **10.0 %** | **18.0 %** | 8.2 % | sand out 137, sea 38 |
| Jul, Bhubaneswar | Tier L+ | 15.1 km | 22 h | 3.3 % | 12.5 % | 0.9 % | sea 171 |
| Jul, Bhubaneswar | Tier H | 18.7 km | 22 h | 4.4 % | 16.7 % | 1.3 % | sea 173 |

How to read it:

- **Winter, from Mumbai, is Tier H's season.**
  - Flights run 24 % longer than Tier L+ and reach about twice as many gateways.
  - Border cut-downs drop from 79 to 29. The stratosphere in January is slow and loiters over the Deccan.
  - The usual way a flight ends becomes running out of sand, which is the good way to end.
- **In April and October the stratospheric easterlies blow Mumbai balloons out to sea.** Higher is worse: in October 115 of 175 Tier H flights end over the Arabian Sea.
  - Launch from **Bhubaneswar** in those months. There the same easterlies carry balloons across India, and Tier H beats Tier L+ (18.0 % against 14.1 % at 4 a day in October).
- **Monsoon (July):** every config is blown out to the Arabian Sea in about a day. Tier H's 8/day number (22 %) is the best of any config, but it costs one balloon every 3 h.
- **Cost:** ₹5.4k for Tier H against about ₹3.5–4k for Tier L+. The extra goes on film, more gas and the M10S. For winter from Mumbai and October from Bhubaneswar, it's the better buy per covered day.

**The plan:**
- Tier H from Mumbai from November to March.
- Tier H from Bhubaneswar from September to November.
- Tier L+ (or nothing) in the monsoon.
- Shepherds (Tier S) fly at Tier H height, so they stay with the fleet they relay for.

## Flight firmware

[`fw/`](../fw/README.md) is the flight-board firmware (STM32WLE5 on the L1). The default profile is `PROFILE_TIER_H`:
- steering band 18.5–20 km;
- safe floor 15.6 km;
- 7-day limit;
- every geofence and cut-down rule from the sim.

`make -C fw test` flies it in a closed loop on a simulated board. From Mumbai on a steady westerly test wind (4 m/s, more aloft) it:
- floats after 2.2 h;
- holds 18.6–19.7 km day and night with 377 s of venting and 355 doser pockets;
- crosses India and cuts down 250 km out over the Bay of Bengal at 42 h.

## Still to prove

- Cold bend test and seam peel test of the 15 µm film at −78 °C.
- A full-volume leak test. With a 4.9 m bag, use the room-sized fold-out version of the soap test in [HOME_BUILD.md](HOME_BUILD.md).
- The M10S airborne mode on the bench (UBX-ACK, then a fix while the simulator says 20 km).
- Winds above 20.7 km: fetch ERA5 levels up to 10 hPa before steering any higher.
