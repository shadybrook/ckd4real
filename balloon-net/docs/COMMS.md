# Finding, hearing and commanding the balloons

There's no SIM card on board, and a phone SIM wouldn't help anyway: cell towers point at the ground. We use three links, each doing the job it is best at:

| link | on which balloons | what it carries | reach |
|---|---|---|---|
| **Iridium SBD** (RockBLOCK 9603 on the S1 board) | a few **Tier S "shepherds"** | position, sand left and health every 15–30 min; commands up | anywhere on Earth, two-way |
| **LoRa** (Wio-E5 on the L1 board) | every balloon | the relay network itself; telemetry to gateways and to the shepherds | ~390 km to the horizon at 12 km, more hop by hop |
| **ADS-B, received on the ground** | none: it is a ground feed | where the aircraft are, for avoidance | national (AAI, FlightAware, ADS-B Exchange, our own receivers) |

The balloons also **fly themselves**. Altitude band, sand dosing, the sand-left estimate, venting and the 150 km border fence all run on the board. A command only changes a setting, so a balloon that hears nobody for a day still does the right thing.

We follow WindBorne Systems on this: Iridium to every balloon, and ADS-B on the ground rather than on the balloon ([WINDBORNE_LESSONS.md](WINDBORNE_LESSONS.md)). The difference is that a ₹25k modem on a ₹3.5k balloon makes no sense. So only the shepherds carry one, and they gather the Tier L fleet's telemetry over LoRa.

## 1. Hardware: L1 + S1 + RockBLOCK

The **L1 flight board is unchanged**. The new **S1 board** (`hw/sat_spec.py`, `python3 hw/build.py S1`, fab files in `hw/fab-s1/`) is 40 × 29 mm. JLCPCB assembles it like the L1. You buy the RockBLOCK and plug it in.

S1 does three things:
- **Charging:** it charges a 1S LiPo from the solar panel with a TP4056. A 10k NTC stops charging below about 0 °C, because charging lithium cells when they're cold damages them.
- **Battery feed:** it feeds that LiPo to the L1's B+/B− pads, in place of the AAA cells.
- **Modem power and data:** a P-MOSFET switches a 5.1 V / 500 mA MT3608 boost for the RockBLOCK, and S1 passes the L1's spare UART through 1k resistors. The P-MOSFET cuts the boost's input when the modem is off, because a boost that is only disabled still leaks the battery voltage through.

Wiring:

| S1 pad | goes to | why |
|---|---|---|
| S+ / S− | solar panel (2× 6 V 1 W) | the L1's own S+/S− stay empty |
| B+ / B− | L1 B+ / B− | LiPo powers the L1 |
| TX | L1 J4 pin 5 (DBG_TX, PA9) | MCU → modem |
| RX | L1 J4 pin 6 (DBG_RX, PA10) | modem → MCU |
| EN | L1 SCL pad (TP17, used as a GPIO) | high = modem powered |
| G | L1 GND | |
| J1 (JST PH) | 1S 1000 mAh protected LiPo | **check your pack's polarity**: JST PH packs are wired both ways round |
| J2 (PicoBlade 10) | RockBLOCK 9603, 10-way PicoBlade cable | check pin 1 lines up at both ends |

The firmware has four jobs here:
- **Boot:** drive SCL low first thing. The L1 has a 4.7k pull-up on that line, so you can also leave R11 unfitted on Iridium builds.
- **UART set-up:** 19200 baud, 8N1. Send `AT&K0` to turn flow control off.
- **Power cycle:** after power-up, wait about 10 s for the RockBLOCK's supercapacitor to charge. Set PA9 low before cutting power.
- **Pins left unused:** the valve's hall sensor keeps the SDA pad; NetAv and RI stay unconnected.

The RockBLOCK 9603, from Ground Control's spec pages:
- **Size and weight:** 45 × 45 × 16 mm, 39 g.
- **Supply:** 3.0–5.4 V. The supply must deliver **at least 500 mA**, or the modem browns out mid-message.
- **Radio and data:** up to 1.6 W in a transmit slot; 3.3 V UART at 19200 baud.
- **Temperature:** −40 to +85 °C.
- **Antenna:** an SMA socket that needs an **Iridium-approved antenna**, not a GPS one.

Everything we fly that isn't on a JLCPCB board: the RockBLOCK, the Iridium antenna, the LiPo and the panels.

**Mass and cost** (`out/mass_cost.md`, Tier S):
- **Mass:** 1300 g with 300 g of sand.
- **Envelope:** 5.14 m tetroon of 15 µm mLLDPE, full at 20.5 km (WindBorne height, [TIER_H.md](TIER_H.md)), sized by `sim/envelope_design.py`.
- **Cost:** about ₹34k with hydrogen, of which about ₹29k is the RockBLOCK plus antenna. Both prices are ASSUMED; check the live quote.
- **Airtime:** monthly line rental plus credits per message.

**Licensing:** using Iridium in India needs DoT permission. Start that conversation before buying modems, in parallel with the DGCA paperwork.

## 2. Messages

One Iridium credit covers 50 bytes, so every regular report fits in one.

**Balloon → ground (MO, 50 bytes)**

| bytes | field |
|---|---|
| 1 | version / message type |
| 2 | sequence number |
| 4 | time, minutes since 2026-01-01 |
| 8 | lat, lon (int32, 1e-7 deg) |
| 2 | GPS altitude, m |
| 2 | vertical speed, cm/s |
| 2 | sand left: 5 % quantile and median, g (from the estimator in [VALVE_AND_BALLAST.md](VALVE_AND_BALLAST.md) §3) |
| 2 | battery mV |
| 2 | solar mV |
| 1 | board temperature, °C |
| 1 | flags: bridge suspected, reserve called, valve fault, geofence, low battery, doser fault, no fix, terminated |
| 2 | current altitude band, low / high (100 m units) |
| 2 | LoRa messages relayed since the last report |
| 18 | two neighbour slots: id (2) + compressed lat/lon (6) + altitude (1), for Tier L balloons heard over LoRa |
| 1 | flight state (low 4 bits) and how the flight ended (high 4 bits) |
| **50** | |

**Ground → balloon (MT)**

| command | arguments | notes |
|---|---|---|
| `SET_BAND` | low, high, effort | the steering command (Amy's "try harder" knob in the WindBorne video) |
| `SAFE_ALT` | metres | floor to stay above clouds and icing |
| `AVOID` | forbidden band, start, end | from ADS-B conflict checks (§4) |
| `VENT` | seconds | manual override |
| `DOSE` | pockets | manual override |
| `CEIL_RHO` | air density at the balloon, from the GFS analysis | sharpens the sand estimate |
| `GEOFENCE` | polygon id | switches to a stored fence (planned; not in the firmware yet) |
| `RELAY` | target id, inner command | sent over LoRa to a Tier L balloon |
| `CUTDOWN` | code | ends the flight |

The firmware in [`fw/`](../fw/README.md) implements all of these except `GEOFENCE`. Wire format: type (1) · sequence (2) · target id (2, `FFFF` = all) · arguments · MAC (4).

Every MT command carries a sequence number and a 4-byte truncated HMAC with a key held by each balloon. Iridium MT messages can only be queued through Ground Control's authenticated web service, but the HMAC means a leaked account or a replayed packet still can't cut a balloon down. **Commands relayed over LoRa must carry the HMAC**: anyone with a ₹1,500 LoRa module can transmit.

**Cadence:**
- **Shepherds:** a report every 15 min by day and every 30 min at night, about 144 credits a day. Check for commands on every report.
- **Power:** about 40 J per message (ASSUMED), 1.1 Wh a day. The 1000 mAh LiPo runs about 13 % down overnight.
- **Tier L balloons:** a LoRa telemetry packet every 10 min. It reaches any gateway or shepherd in range.

## 3. LoRa: the relay and the local link

LoRa does three jobs:
- **The relay itself.** People's SOS messages, texts and sensor data hop between balloons.
- **Telemetry to gateways.** A ₹8–15k gateway at the launch site and on volunteer rooftops along the usual drift path hears every balloon within about 390 km. If the packets are sent as standard LoRaWAN uplinks, any Things Network gateway in India forwards them to us too, and commands can go back in the receive windows right after each uplink.
- **Telemetry to shepherds.** A shepherd copies what it hears from nearby Tier L balloons into its Iridium neighbour slots. That's how a Tier L balloon 1,000 km from any gateway still reports home.

Each balloon also keeps a flash log, sent in bulk when a gateway or shepherd is back in range.

## 4. Aircraft: ADS-B on the ground, not on the balloon

WindBorne carries **no** transponder. Their reasons: it draws too much power, so it's heavy, and weight makes a balloon *less* safe if a plane does hit it. Instead they take a global ADS-B feed and send balloons new flight plans to keep clear of aircraft. We do the same:

1. **Feed:**
   - our own receivers: an RTL-SDR dongle with `dump1090` on a Raspberry Pi, about ₹2–3k each, at every gateway site;
   - a commercial or community feed (ADS-B Exchange, OpenSky, FlightAware);
   - AAI data if they will share it.
2. **Predict:**
   - project each aircraft along its track for 60 min, with a growing uncertainty cone;
   - project each balloon with the forecast winds already in `sim/`, as a Monte Carlo of trajectories.
3. **Act:** if the chance of passing within the separation box (ASSUMED: 2 km horizontally, 300 m vertically) goes over a threshold, send `AVOID` to the shepherd. It moves itself, or relays the command over LoRa to the Tier L balloon concerned.
4. **Tell air traffic control:**
   - phone the airport or ATC unit before each launch, as WindBorne does;
   - give AAI and the IAF a live web page of every balloon's position.

**The hard part for us is altitude.** Tier L floats at 10–12 km, which is FL330–390, exactly where airliners cruise. WindBorne keeps most of its fleet *outside* the airline cruise band. Tier L can only go up, by dropping sand; it has no valve to come down. So:
- prefer floats above FL450 (13.7 km) where the envelope allows: Tier L+ (14.5–19 km) and a taller Tier S;
- expect DGCA/AAI to ask exactly this question.

## 5. What is built, and what is not

- **Built:**
  - S1 board design;
  - RockBLOCK wiring;
  - message layouts;
  - Tier S mass, power and cost;
  - envelope sizing.
- **Not built:**
  - firmware for every part of this;
  - the ground server: Ground Control's webhook in, commands out, the map;
  - the ADS-B conflict checker;
  - HMAC key provisioning;
  - the gateways;
  - a bench test of S1 with a real RockBLOCK.
- **Test S1 first:** hold the modem in a freezer at −20 °C and run 100 message cycles. Log the battery voltage while it transmits and check it doesn't brown out.
