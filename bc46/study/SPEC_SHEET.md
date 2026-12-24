# Spec sheet: our boards against the market, 24 Dec 2026

Our figures are **design values from models and checks; nothing has been built or measured**. Market figures are the sellers' own claims, read by web search on 24 Dec 2026. Prices move. Progress and scores: [BOARDS_REPORT.md](BOARDS_REPORT.md).

## Our boards

### Ready or close to ready

| | **Board C** | **BC46 46 mm pair** | BC46 40 mm pair | BC46 all-in-one (aio8) |
|---|---|---|---|---|
| For | 4-inch drone | 3-inch class drone | same, smaller | same, one board |
| Size, holes | 36 x 36 mm, 30.5 mm M3 | two boards 46 x 46 mm, 30.5 mm M3, about 19 mm tall | two boards 40 x 40 mm | 46 x 46 mm |
| Layers | 4 | 6 + 6 | 6 + 6 | 8, laser holes |
| Fitted parts | 69 | 174 + 209 | 174 + 209 | 371 |
| Weight (estimate) | about 8 g | about 25-30 g | about 20-25 g | about 17-20 g |
| Main chip | STM32F722 | STM32G473 | STM32G473 | STM32G473 |
| Gyro / barometer | ICM-42688-P / BMP581 | BMI270 / BMP581 | same | same |
| Flight log | 16 MB | 16 MB | 16 MB | 16 MB |
| Battery | 2-6S | 2-4S (fly 3-4S, see report) | 2-4S | 2-4S |
| 5 V supply | 2 A | 3 A | 3 A | 3 A |
| Motor controller | separate, 8-pin plug | built in, AM32, **10 A** per motor, no burst rating | about 9 A | 10 A, with air on both faces |
| Current sensing | from the motor controller | INA186 on the battery line | same | same, reads 33 % high, not fixed |
| Receiver | external, serial | built in ELRS 2.4 GHz | same | same |
| Video | plug for a digital transmitter | built in analog, 25-200 mW, on-screen display chip | same | same |
| Firmware | Betaflight, boots in a chip simulator | Betaflight settings checked, never compiled | same | same |

### Not finished, or for other jobs

| Board | Key figures |
|---|---|
| BC42 analog (Codex) | 46 x 46 mm, 6 layers, 371 parts. Same feature set as aio8, no laser holes. 226 connections missing |
| BC42-HD (Codex) | 46 x 46 mm, 6 layers, 312 parts. Digital video power pads (1.5 A) in place of the analog transmitter. 151 missing |
| Balloon L1 | 56 x 40 mm, 4 layers, 43 parts. Wio-E5 LoRa, GPS, solar input, 2 motor drivers, 2 separate cut-downs. About ₹1,790 each at 50 |
| Balloon S1 | 40 x 29 mm, 4 layers, 23 parts. Battery charger with cold cut-off, 5.1 V 0.5 A for a RockBLOCK 9603. About ₹380 each at 50 |
| Board B | 1S whoop. Target 29 x 29 mm, up to 3.5 g, STM32F722. Specification only |
| Rev B / Rev C / Rev D | STM32H743 flight controllers, 46-47 mm and 36 mm. Retired |
| BC45 | 45 mm all-in-one, became BC46. Retired |

## Against the market

### All-in-one class, 2-4S (the pair's competition)

| | **BC46 pair** | [HGLRC Specter F411 12A](https://rotorama.com/product/hglrc-specter-f411-12a-aio) | [BETAFPV F4 2-3S 20A](https://betafpv.com/products/f4-2-3s-20a-aio-fc-v1) | [HDZero Gamma 45A](https://hdzero-docs.pages.dev/gamma-introduction) | [SpeedyBee F405 AIO 40A](https://ardupilot.org/rover/docs/common-speedybeef405aio.html) |
|---|---|---|---|---|---|
| Battery | 2-4S | 2-4S | 2-3S | 3-6S | 3-6S |
| Current per motor | 10 A, no burst | 12 A, 15 A short | 20 A, 25 A peak | 45 A, 60 A burst | 40 A, 45 A for 10 s |
| Size | 2 x 46 mm | 32 mm | 26 mm hole pattern | 33 mm | 33 mm |
| Weight | about 25-30 g (est.) | 5.6 g | 5.6 g | 8.4 g | 13.6 g with case |
| Receiver built in | yes | yes | yes | yes | not listed |
| Video transmitter built in | yes, 200 mW | yes, 400 mW | no | no | no |
| Barometer | yes | not listed | yes | not checked | yes |
| Motor firmware | AM32 (open) | Bluejay (open) | not checked | AM32 | Bluejay |
| Price | about $90-94 for boards and assembly **plus parts**, at 5 sets | €87.89, marked discontinued | $54.99-70.99 | [$83.49](https://www.getfpv.com/hdzero-gamma-aio-g473-fc-45a-am32-esc-elrs-rx.html) | [$67.49](https://www.getfpv.com/speedybee-aio-f4-fc-40a-3-6s-4-in-1-bluejay-esc-25x25.html) |

**Verdict: behind.** The Specter does the same job on one board, at about a fifth of our estimated weight, with more current and more video power. Our original target was exactly its rating (12 A, 15 A burst); the pair fell to 10 A.

### Two-board stacks and motor controllers

| | **BC46 pair** | [SpeedyBee F405 V4 stack](https://newbeedrone.com/products/speedybee-f405-v4-bls-55a-30x30-stack) | [T-Motor F55A Pro III](https://www.getfpv.com/t-motor-f55a-pro-iii-55a-3-8s-am32-4-in-1-esc-30x30.html) (motor controller only) |
|---|---|---|---|
| Battery | 2-4S | 3-6S | 3-8S (one shop says 3-6S) |
| Current per motor | 10 A | 55 A, 70 A for 10 s | 55 A, 65 A for 10 s |
| Weight | about 25-30 g (est.) | 23.5 g | 17.8 g with heatsink |
| Receiver / video built in | yes / yes | no / no | no / no |
| Price | see above | from $69.99 | not recorded |

**Verdict: behind on power by about five times**, at a similar weight. The pair's one advantage here is that receiver and video are included.

### 30.5 mm flight controllers (Board C's competition)

| | **Board C** | [SpeedyBee F405 V4](https://oscarliang.com/speedybee-f405-v4/) | [Holybro Kakute H7 v1.5](https://holybro.com/products/kakute-h7) | [Matek H743-SLIM V4](https://www.mateksys.com/?p=12864) |
|---|---|---|---|---|
| Main chip | F722, 216 MHz | F405 | H743, 480 MHz | H743, 480 MHz |
| Gyro | 1 x ICM-42688-P | 1 x ICM-42688-P | 1 x ICM-42688-P | 2 x ICM-42688-P |
| Battery | 2-6S | 3-6S | 3-8S | 2-8S |
| Supplies | 5 V 2 A | 5 V 3 A, 9 V 3 A | 5 V 2 A, 9 V 3 A | 2.5 A |
| Weight | about 8 g (est.) | not listed alone | 8 g | 7 g |
| Price | about $76 each at 5, $59 at 10 (model); $54 and $36 with a BMI270 gyro | not recorded alone | $52-79 | $128.99, discontinued |

**Verdict: level on size, sensors and weight.** Behind on a 9 V video supply, on processor speed (which matters for our own autonomy software) and on price in small numbers.

### 1S whoops (Board B) and balloons

- [BETAFPV Matrix 1S 5IN1 II](https://betafpv.com/collections/brushless-flight-controller/products/matrix-1s-5in1-ii-brushless-flight-controller): 12 A, ELRS, 400 mW video, about 4 g, $54.99-59.99. Board B's plan is a 3.5 g flight controller **without** motor controllers, receiver or video. As planned, it would not compete.
- [LightTracker 1.1](https://shop.qrp-labs.com/lora/LightTracker_1_1_433) LoRa balloon tracker: 5.2 g. [LightAPRS 2.0](https://www.qrp-labs.com/lightaprs2.html): 8.1 g, $125. L1 is about 7-9 g (estimate) and, at about $20 in lots of 50, far cheaper than the LightAPRS. It also drives a ballast motor, a valve and two cut-downs, which these do not list. This is where our design is most its own.
- [WindBorne](https://windbornesystems.com/faq) is the leader in steerable balloons: real flights lasting weeks. Ours has flown only in simulation.

## Who leads, and by how much

| Class | Leader today | Our gap |
|---|---|---|
| Small all-in-one with video | HGLRC Specter; BETAFPV on 1S | One board instead of two, about 5 times lighter, 20 % more current |
| Powerful all-in-one | HDZero Gamma | 4.5 times the current on a 33 mm board |
| Stack | SpeedyBee on value, T-Motor on motor controllers | About 5 times the current for the same weight |
| Flight controller | Matek, Holybro | Faster chip, 9 V supply; Board C is close |
| Steerable balloon | WindBorne | Years of real flights |

The leaders also have what no simulation gives: thousands of boards in the air.

**Why build ours, then:** we own the whole design, can put our own GPS-denied flight software on it, and every file is open. On price or raw specification alone, buying is better today.

## Against industry norms

| Norm | Board C | BC46 pair |
|---|---|---|
| 30.5 mm M3 mounting, standard fit | yes, 36 mm | holes yes; 46 mm is large for the class |
| Factory rules (JLC, full set) | 0 errors | 0 errors |
| Barometer, flight log, status LED, USB-C | yes | yes |
| Supported Betaflight chip | yes | yes |
| Betaflight's [Manufacturer Design Guidelines and Connector Standard](https://betaflight.com/docs/development/manufacturer/hardware-policy) | not compared yet | not compared yet |
| Rated current proven on a bench | not applicable | **no** |
| Radio approval (India: [WPC / ETA](https://eservices.dot.gov.in/equipment-type-approval-eta)) | no radio on board | **not started**; the 5.8 GHz power and band limits need reading at the source |

## Notes on the figures

- **Our weights are estimates:** bare board from its area and copper (9.8 g for each 46 mm board, 4.6 g for Board C, 4.5 g for L1), plus a guess for parts. Weigh the first boards.
- **Pair cost** is an estimate from 15 Dec 2026: no quote, parts not included. Board C's cost is a model from 11 Dec, before import tax.
- **The market tables mix sources**, mostly shop pages summarised by search. Only the HGLRC page was read in full. "Not listed" means not found, not absent.
