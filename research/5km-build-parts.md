# External parts for a 5 km build on BC42-HD

13 December 2026. This is a parts selection, not an order. No board file was changed. It follows [swift-1s-long-range-lessons.md](swift-1s-long-range-lessons.md).

## Which board and size

The build uses **BC42 with its HD port** (46 × 46 mm, 30.5 mm M3 mount, 2–4S), built from `bom/parts_hd.csv`, on the 4-inch drivetrain already chosen in `board-c2/DRIVETRAIN.md`. Reasons:

- BC42-HD now has the digital air-unit port: VTX+ / G pads, UART2 for MSP DisplayPort, and a 1.5 A battery feed counted by the current sensor. The analog VTX parts are left off.
- It has everything else a long-range build needs: onboard ELRS on a U.FL connector, a BMP581 barometer, 16 MB flash for blackbox logs, and UART1 (pads T1/R1 with 5 V) free for GPS.
- The Swift CF 3in is a 1S, 3-inch, 25.5 mm-mount class. None of our boards fits it. Board C (36 mm, external ESC and VTX) stays signed off and untouched; this list would also suit it with a separate 4-in-1 ESC.

The proven reference for this exact drivetrain is the **Flywoo Explorer LR 4 V2 (O4 Pro)**. It uses a 4S 1404-class motor with a 4024 prop, a 4S1P 18650 pack, about 179 g dry, and Flywoo claims "up to roughly 28 minutes" of cruising ([Flywoo](https://flywoo.net/products/explorer-lr-4-o4-pro-v2-sub250-micro-long-range), [UnmannedTechShop](https://www.unmannedtechshop.co.uk/products/explorer-lr-4-v2-o4-pro-sub250-micro-long-range)).

## Selected parts

| Role | Pick | Why | India price seen (13 Dec 2026, check before buying) |
|---|---|---|---|
| Frame | FlyFishRC Volador VD4 O4 Pro, T700 carbon, 183 mm wheelbase, about 127 g with printed parts | Fits the 30.5 mm mount and has an O4 Pro camera mount. Dead-cat layout, like the Swift. | ₹5,999 incl. GST ([Fioparts](https://fioparts.com/products/flyfishrc-volador-vd4-o4-pro-4-deadcat-frame-kit-t700)) |
| Motors | 4 × Flywoo NIN 1404 V2 2750 KV | Already selected. Same class as the Explorer LR 4. Measured: 5.23 A at 1900 µs (Tyto 4x94). | ₹1,431 each before GST ([REES52](https://rees52.com/products/flywoo-co-brand-nin-1404-v2-dave-c-fpv-fpv-motortitan-2750kv)) |
| Props | Gemfan Hurricane 4024 two-blade, 1.5 mm hub | Already selected. Two-blade for efficiency. | ₹359 for 4 CW + 4 CCW |
| Video, air | **DJI O4 Air Unit Pro**, 32 g with camera, 2.1 g per antenna ([DJI specs](https://www.dji.com/o4-air-unit/specs)) | Takes 4S on the HD port directly (the HDVTX.md rating uses a 7.4–26.4 V input). The O4 Lite class is 2–3S only on that port. The Swift reached 5 km on an O4. | ₹25,499 ([UAVStore](https://www.uavstore.in/?p=4292)); ₹31,999 sold out at [Indian Hobby Center](https://www.indianhobbycenter.com/products/dji-o4-air-unit-pro) |
| Video, ground | **DJI Goggles N3** | The cheapest goggles that support the O4 series (DJI's FAQ lists the O4 Air Unit series). This is what the creator flew. | ₹38,986 incl. GST, 20–25 day lead ([Zbotic](https://zbotic.in/product/dji-goggles-n3-fpv-goggles/)) |
| Radio | RadioMaster Pocket ELRS 2.4 GHz | Stock unit, flown past 5 km in V2. | ₹8,099 ([Indian Hobby Center](https://www.indianhobbycenter.com/products/radiomaster-pocket-elrs-radio-controller-transparent)); ₹6,999 IndiaMART |
| Receiver antenna | 2.4 GHz ELRS **T antenna on U.FL**, about 90 mm, mounted on the rear arms away from carbon | BC42's SX1281 ends in U.FL. Both videos treat the receiver antenna as a range limiter. | Not checked |
| GPS | **HGLRC M100 Mini** (M10) on UART1 and 5 V | The creator's choice in both builds. 8 or more satellites are needed before GPS Rescue arms. | ₹1,503 incl. GST ([Zbotic](https://zbotic.in/product/hglrc-m100-mini-gps/)); ₹1,790 ([Robocraze](https://robocraze.com/products/hglrc-m100-mini-gps)) |
| Battery | **4S1P 18650 Li-ion**, about 3.0 Ah, high-discharge cells (Eve 30PL, Molicel P28A / P30B). About 195 g with leads. | See the endurance table. The Explorer LR 4 uses the same pack type. | Pro-Range P28A 4S1P pack (XT60), price not shown ([Robu](https://st.robu.in/?p=2019347)); custom builds offered |
| Connector | XT30 (re-terminate the pack if it ships with XT60) | The pack draws about 13 A at hover and about 20 A peak. XT60 adds mass for nothing. | — |
| Bulk cap | 35 V low-ESR, 220–470 µF, on the battery leads | BC42 notes the electrolytic goes on the leads, not the board. | — |
| Hardware | Nylon M2/M3 for the FC stack and air unit, steel for motors and arms. Liquid electrical tape on exposed battery copper. | Swift lessons: save grams, and avoid the short that killed the creator's air unit. | — |

The air-side electronics plus frame, motors, props and the 18650 pack come to about ₹50,000 before shipping. Goggles and radio add about ₹46,000 more. BC42 itself is not counted.

## Mass and endurance estimate

The basis is the static Tyto curve for this motor and prop at 16 V (`board-c2/reference/tyto/4x94.csv`), with 80 % of pack energy at 14.4 V nominal.

- **Our dry mass is about 245 g.** That is VD4 127 + motors about 38 + BC42 about 10 + O4 Pro 32 + antennas 4 + GPS about 7 + props about 8 + wires and hardware about 15.
- **The Explorer reference is 179 g dry.**

| Build | Pack | AUW | Static hover | Hover time (static) | Thrust/weight at 1900 µs (lower bound) |
|---|---|---|---|---|---|
| Explorer LR 4 reference | 4S1P 18650 3.0 Ah | 374 g | 152 W, 10.5 A | 13.7 min | 1.66 |
| **Ours** | **4S1P 18650 3.0 Ah** | **440 g** | **192 W, 13.3 A** | **10.8 min** | **1.41** |
| Ours | 4S1P 21700 P45B 4.5 Ah | 530 g | 257 W, 17.8 A | 12.1 min | 1.17 |
| Ours | 4S1P 21700 P50B 5.0 Ah | 545 g | 268 W, 18.6 A | 12.9 min | 1.14 |

How to read this:

- **Static hover overstates forward-flight power.** Flywoo claims 28 min where this method gives 13.7 min for the same airframe class. That suggests cruise needs roughly half to two-thirds of static hover power. On that calibration, our 18650 build should cruise about **16–21 min**. At 45–50 km/h that is about 12–17 km of air distance.
- **A 5 km out-and-back (10 km plus reserve) fits in calm air, but with little margin.** The creator's headwind return doubled his current. Plan turn-back on voltage, not distance.
- **21700 cells are the wrong choice for this drivetrain.** They add about 1–2 min, but thrust-to-weight falls toward 1.1–1.2, which is too little to fight wind. The Swift could use a 21700 because it is a 120 g aircraft.
- **Mass is the biggest lever.** Our build is about 65 g heavier than the Explorer, mostly the 127 g VD4 frame. A lighter frame that still takes a 46 mm board would gain more endurance than any cell change.
- **The ESC rating is comfortable.** About 3.3 A per motor at hover and about 5–6 A at 1900 µs, against BC42's 10 A continuous / 15 A for 4 s.

These are estimates from one static curve, an assumed parts mass and a vendor claim. None of it has been flown.

## Firmware and setup items, from the two videos

- DShot300 bidirectional on the AM32 ESCs. DShot600 caused the creator's desyncs.
- GPS Rescue set to bring the quad back into radio range, not to land. Reduce the descent rate. Require at least 8 satellites.
- OSD shows: current, mAh used, voltage, speed, distance home, home arrow, link quality and RSSI dBm, VTX bitrate, FC/ESC temperature, satellites, GPS coordinates.
- Li-ion low-voltage warning at about 3.3 V per cell under load, and land by about 3.0 V per cell (12 V on the pack). The creator flew to 2.4–3.0 V on 1S, which shortens cell life.
- Turn back on voltage or time, not distance, and fly out against the wind where possible.
- Write a "flown with" record into the BC42 evidence after the first flights. Every number above is an estimate.

## Open items

- Confirm the O4 Pro input range and peak current on DJI's own spec sheet before the first power-up on 4S.
- Confirm the VD4's 46 × 46 mm board clearance, and the 18650 pack mounting (bottom-mount strap or a printed tray).
- Weigh the real parts and update the table.
- Legal: at about 440 g this aircraft is above the 250 g nano class. A 5 km flight is beyond visual line of sight. Check registration (UIN), pilot certification and BVLOS rules under India's Drone Rules 2021 before any range flight. 5.8 GHz output power limits are also the operator's responsibility.
