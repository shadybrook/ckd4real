# Lessons from the "Mediocre Nerd" 1S Li-ion long-range builds

12 December 2026. These are research notes, not a design change. No Board C, BC42 or BC45 file was edited.

Sources (read from the YouTube transcripts and descriptions, plus the build page):

- **V1**: "Building the Smallest Possible Long Range FPV Drone", 23 May 2026, 20:43. 65 mm whoop to long range. https://www.youtube.com/watch?v=gvf1hfomu-A
- **V2**: "Building a Better 1s Lithium Ion FPV Drone", 20 Aug 2026, 21:18. The Swift CF 3in. https://www.youtube.com/watch?v=05MMplxqY7M
- **Web**: https://lithiumionfpv.com/builds/swift-cf-3in. The site was co-founded by the creator. Most of its part links are affiliate links, and the frame CNC machine (Makera Z1) sponsored V2.

Every number here is the creator's own claim from one flight. None was measured by us.

## 1. The key fact: both aircraft are 1S, not 4S

Both builds run on **one Li-ion cell** (3.0–4.2 V nominal; flown down to 2.4 V). That puts them in a different power class from BC42 (2–4S, 4-inch) and Board C (4S, external ESC). Their range does not come from more voltage. It comes from:

1. Li-ion energy density. The creator says an 18650 holds about 50 % more capacity than LiPos of the same weight.
2. A light airframe (V2: 116–125 g all-up weight).
3. Slow cruising.
4. A **digital** video link and an external receiver antenna. Both videos name the video and radio link, not the flight controller, as the limit on range.

> "the limiting factor on range is now the electrical components" (V2, 0:51)

## 2. Architecture used: a 1S AIO (FC + ESC + RX) with a separate VTX

| | V1, 65 mm long-range whoop | V2, Swift CF 3in |
|---|---|---|
| FC board | BETAFPV Matrix 1S HD 3-in-1 (FC + 4 ESC + ELRS) | Flywoo Goku F405 HD 1S 12 A (FC + 4 ESC + ELRS, T antenna) |
| On-board ESC | Yes | Yes, 12 A. It "gets pretty hot quick" at high throttle |
| VTX | **Separate**: BETAFPV P1 digital air unit (camera + VTX, about $40, 5 km claimed) | **Separate**: DJI O4 air unit (Lite), DJI N3 goggles |
| Receiver | Onboard ELRS disabled by removing 2 resistors; external ELRS Nano with a T antenna | Onboard ELRS, T antenna on a TPU mount at the rear |
| GPS | HGLRC M100 Mini (UART, 5 V) | HGLRC M100 Mini in the canopy |
| Firmware | Betaflight, GPS Rescue | Betaflight, GPS Rescue, MSP OSD |
| Radio | Radiomaster Pocket ELRS (stock) | Radiomaster Pocket ELRS (stock) |

**Why the VTX is separate:** a digital HD system (DJI, Walksnail, P1) is a closed camera-plus-transmitter module. It cannot be laid onto the FC board the way an analog RTC6705 can. The FC only needs a UART for MSP DisplayPort OSD, plus a power feed. The creator's view on analog whoop video was blunt: "only about a kilometer of range and the video quality is terrible" (V1, 1:25).

## 3. How the frames were designed

**V1: 3D-printed PETG, 65 mm motor-to-motor**

- Thin triangular arms, built-in mounts with no canopy, and an extended antenna mount. The prop guards were removed.
- **Inverted (pusher) motors** under the arms, so the arms do not block the prop wash. The creator credits this, plus the 40 mm bi-blade props, for the 18650 finally working.
- The first frame flexed and caused oscillations. Struts along the arms and cross-bracing in the centre fixed it.
- Frame and canopy went from about 6 g to about 3 g. Nylon bolts saved about 1 g.
- CAD: Onshape "65mm LR Frame" (link in the V1 description).

**V2: carbon fibre, "dead-cat" 3-inch, CNC-cut at home**

- The front arms go straight out sideways, so the props stay out of the camera view. The arms are reinforced, with many mounting options, and the frame takes both 18650 and 21700 trays.
- Iterations: a 3 mm plate (about 15 g, very stiff, too heavy), then a 9 g version that cracked (the creator blames low-grade carbon bought on Amazon), then 2.5 mm, then **professionally cut** frames that "don't crack".
- The camera's metal back touched an exposed battery-negative lead and **burned out the air unit**. The fixes were liquid electrical tape and a redesigned canopy.
- Hardware: nylon M2 bolts for the FC and VTX, steel M2 bolts for the motors, standoffs and camera. 12.5 mm M2 standoffs.
- TPU canopy with a built-in GPS mount. Battery trays printed in polycarbonate. Onshape files are linked from the build page.

## 4. Propulsion and batteries

| | V1 | V2 |
|---|---|---|
| Motors | 0802 19000 KV, then **0702 23000 KV** | GEPRC 1202.5 15000 KV, then **RCinPower 1303 11500 KV** |
| Props | 35 mm tri-blade (ducted), then **40 mm bi-blade** (open) | Gemfan Hurricane 3018, 1.5 mm hub |
| Hover | 50 % throttle on an 18650 | 30 % (against 45 % on the creator's older Krux 3 build) |
| Best cell | Eve 30PL 18650 (3000 mAh, 60 A tabless) | 18650 Eve 30PL: 20 min · 21700 RS50 5000 mAh (66 g): 27 min · **21700 Linkdata 65P: 34 min** (flown to 2.39 V) |
| Best flight time | 17 min 19 s | 34 min |

The motor swap in V2 was heavier (+4 g), yet it gave more torque **and drew less current**. The creator's view is that it was better matched to the 3018 prop. The lesson: choose the motor and prop as a pair, by thrust per amp, not by KV.

**Battery holder:** a DIY copper-strip holder (10 mm wide copper strip, 18 AWG leads) showed **lower resistance and less voltage sag** than BT2.0, XT30 and the Lion-B holder in the creator's 100 %-throttle, 10 s bench test. Nickel-plated steel contacts are known to perform badly. **Risk: a cell holder lets you insert the cell backwards**, and "one time" wrecks the electronics.

## 5. Range flights and what limited them

**V2 lake flight: over 5 km out (5.75 km is the site's best)**

- Cruise 50 km/h at about 10–12 A. On the return, against a gusting headwind of about 40 km/h, it drew **over 20 A** just to make 30 km/h.
- Rough energy figure: 11 A × 3.6 V ≈ 40 W at 50 km/h ≈ **0.8 Wh/km**. One 65P cell holds about 23 Wh.
- The video link degraded first. The DJI link freezes at about 3 Mbit/s, and at 5 km it showed yellow and red warnings. The radio link failsafe threshold is about −115 dBm RSSI.
- The creator did not trust GPS Rescue in strong wind, and set it up to bring the quad back into radio range only. GPS Rescue needs 8 or more satellites.

**V1 mountain flight: about 4.5 km toward the summit with 1000 m of climb**

- The quad ran out of battery about 600 m short of home (3.0 V, 90 % throttle).
- The radio link (the external ELRS) reached "RX link critically low" at the top.

**Failures worth keeping:**

- The quad kept "falling out of the sky" because of **motor desyncs caused by DShot600 on an ESC that needed DShot300**. Several frames broke before this was found.
- The on-board ESC ran hot at sustained high throttle (V2).
- Exposed battery-lead copper shorted to the camera's metal back (V2).
- On a 1S cell, a 10 A-rated 18350 could not supply the current. A 60 A tabless 18650 could. Cell discharge rating matters more than capacity.

**OSD fields the creator relied on in flight:** current (A), speed, throttle %, battery voltage, link quality and RSSI dBm, distance home, **FC temperature**, VTX bitrate, flight timer, satellite count, home arrow, GPS coordinates (for finding a crashed quad).

## 6. What this means for our boards

### Board C (F722, external ESC, external VTX), read-only

Board C's split architecture is **the one that suits long-range digital builds best**:

- An external digital air unit (DJI O4, Walksnail, P1) is the only path to 5 km video in either video, and Board C already assumes an external VTX.
- An external ESC moves the heat source off the FC. That fixes the "ESC gets hot" problem the creator hit on the Goku AIO.
- What a long-range Board C build needs, to check against the Board C files (not to edit them): a UART for MSP DisplayPort, a battery-voltage or regulated power pad sized for an O4 or Walksnail, a GNSS UART with 5 V, a current-sense input to the OSD, an FC temperature reading, and a receiver with a U.FL lead to a T antenna.

**Board C needs no change for this.** It stays untouched until it is signed off as flight-ready.

### BC42 (2–4S 5-in-1 with onboard analog VTX, 46 × 46 mm)

- The onboard **analog** VTX makes BC42 a convenient freestyle and short-range board. On the creator's evidence it will **not** reach the 5 km class that this content is about. That is fine if BC42's goal is a BETAFPV- or MEPSKING-style AIO at ₹4,000–6,000.
- If BC42 should also fly long range, the cheapest change is to **keep an external digital air-unit option on the same board**. That means a spare UART on pads for MSP DisplayPort, a VBAT (or 9–12 V) pad rated for about 1 A, and a way to leave the analog VTX section unfitted. A 46 mm board has more room for this than the Matrix or Goku whoop AIOs.
- The ESC thermal lesson applies directly: BC42's 10 A continuous / 15 A for 4 s rating sits in the same class as the Goku's 12 A. Keep the 110 °C gate, and put the ESC temperature (or the FC temperature) on the OSD.
- The ELRS radio on BC42 (SX1281) should feed a **U.FL to an external T or dipole antenna**, not a chip antenna. Both videos treat the receiver antenna as a range limiter.

### Battery and power inputs the videos add to both boards

1. **Li-ion runs deep.** The creator flew to 2.4–3.0 V per cell. A 4S Li-ion pack therefore spans about 10–16.8 V, and 2S spans about 5–8.4 V. The BEC and voltage-sense scaling must stay in regulation at the bottom of that range, not just the LiPo range.
2. **Reverse-polarity protection** is worth its cost on any board meant for cell holders. Otherwise, mark the polarity loudly on the tray and pads.
3. **Insulate exposed battery copper** (conformal coat, or liquid tape on leads), and keep the camera's metal clear of the pads.
4. **Firmware default:** set DShot300 (bidirectional) for our AT32 ESCs unless DShot600 has been proven stable on the bench.

### A gap the content exposes: a 1S class

Neither BC42 nor Board C covers the 1S 3-inch class (about 120 g, 10–20 A total, a boost converter to 5 V) where these results were made. `integration/ESC_AND_ARCHITECTURE.md` already studied a 1S whoop and recommended "FC + separate ESC". Both of the creator's builds instead used a **1S AIO (FC + ESC + RX) with a separate digital VTX**. If a 1S long-range aircraft is wanted, that is the proven layout to copy.

## 7. External components a long-range build would use, from these sources

| Role | Creator's choice | Fit for us |
|---|---|---|
| Frame | Swift CF 3in kit, or our own design | Our 4-inch is the VD4 (BC42) |
| Motors | 1303 11500 KV (1S, 3") | Ours are NIN 1404 2750 KV (4S, 4") |
| Props | Gemfan Hurricane 3018 | Gemfan 4024 (already chosen for C.2) |
| Video | DJI O4 Lite / O4 Pro, P1 | External module on UART plus a VBAT pad |
| Receiver | ELRS 2.4 GHz with a T antenna | Onboard SX1281 with U.FL, or an external ELRS Nano |
| GPS | HGLRC M100 Mini | GNSS UART pads already exist |
| Cells | Eve 30PL (performance), Linkdata 65P (endurance) | For a 4S Li-ion: 4S1P 21700 |
| Radio / goggles | Radiomaster Pocket ELRS / DJI N3 | Ground side, not part of the board |
