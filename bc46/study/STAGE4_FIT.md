# BC45 stage 4, step 0: does the part set fit? (12 Dec 2026)

> **Continued as BC46 (14 Dec 2026, owner):** this design moved from bc45/ (45 x 45 mm) to bc46/ at 46 x 46 mm. Text below keeps its BC45 history; the code and files are named BC46. Codex's BC42 / BC42-HD live in bc42/ and are separate.


**No. The stage 2 part set does not fit 32 × 32 mm.** Placement stopped before it started; the board size is
an owner decision (PLAN.md section 2: "25.5 × 25.5 mm M2, board about 32 × 32 mm").

## Measurement

Every footprint was loaded in KiCad 10 (`pcbnew.FootprintLoad`) and its courtyard measured. 418 parts.

| Basis | Total | 32 × 32 mm, both sides (2048 mm²) | 36 × 36 mm (2592 mm²) |
|---|---|---|---|
| KiCad library courtyards (what the placer uses) | 2415 mm² | 118 % | 93 % |
| Tight: pads and body + 0.15 mm | 2169 mm² | 106 % | 84 % |
| Tight 0.15 mm + shrinks (below) | 1783 mm² | 87 % | 69 % |
| Tight 0.10 mm + shrinks | 1653 mm² | 81 % | 64 % |

**Reference:** Board C, placed and routed clean on 4 layers by the same tools, is 44 % of both sides
(1144 mm² on 36 × 36 mm, measured the same way).

**Shrinks:**
- 0201 for 238 low-voltage, non-RF passives.
- AT32F421 in its 4 × 4 mm QFN.
- SOD-523 bootstrap diodes.
- WSON-8 flash.
- Half the 10 µF 50 V VBAT capacitors, replaced by an external low-ESR electrolytic on the battery pads
  (needs a stage 3 re-run).

**Stage 2's "about 80 %" was wrong:**
- it used body sizes, not courtyards;
- the AT32F421K8U7 is the 5 × 5 mm QFN, not 4 × 4;
- SOT-23-5 courtyards are 4.2 × 3.5 mm;
- the USB-C courtyard alone is 101 mm².

## Where the area goes (library courtyards)

| Block | Parts | mm² |
|---|---|---|
| ESC, each of 4 | 45 | 221 (884 in all) |
| Flight controller, power input, bulk, other | 130 | 696 |
| VTX | 40 | 222 |
| ELRS | 42 | 197 |
| USB | 5 | 131 |
| OSD | 11 | 113 |
| Holes | 4 | 98 |
| 5 V buck | 6 | 77 |

## Options measured

| Option | Density (tight 0.15 mm) | Notes |
|---|---|---|
| A. 32 mm, every shrink, 6 layers | 81–87 % | Commercial AIOs reach this with 0201, 3 × 3 mm ESC MCUs and 6–8 layers; far beyond what our placer and Freerouting have done (44 %). High risk of many failed loops |
| B. 36 × 36 mm, 30.5 mm mount, shrinks | 64–69 % | Board C's size and tooling; still 1.5× Board C's density; may need 6 layers. 30.5 mount is less common on 3-inch frames |
| C. Two-board stack, both 32 × 32 mm, 25.5 mm: FC + VTX + ELRS + OSD board, and a 4-in-1 ESC board | 55 % and 56 % (no shrinks) | Closest to proven density; the ESC board can use 2 oz copper, which helps the thermal margin; loses the single-board AIO |
| D. 32 mm, drop the VTX | 96 % | Still does not fit |

## After the shrinks (12 Dec 2026, owner chose "keep 32 mm, shrink hard")

**Applied in `gen/bc45.py`** (ERC 0, net parity 0, stage 2 and 3 gates PASS):
- **0201 passives:** 191 passives moved from 0402. A part moves only if:
  - the voltage across it stays under the 0201 rating (resistors 25 V; capacitors 10 / 6.3 / 50 V with 20 % margin);
  - it is not in an RF path, a thermistor or an inductor;
  - it is not the buck bootstrap.
- **All 0402 stays:** battery, phase, gate-supply and bootstrap parts; RF matches; NTCs.
- **100 nF 50 V:** 0603 → 0402 (C307331, Basic).
- **Regulators:**
  - AP2112K ×3 and TLV75533 SOT-23-5 → TLV75533PDRVR WSON-6 2 × 2 mm (C2861750). TI ZHCSI89A: DRV pins
    1 OUT, 2 NC, 3 GND, 4 EN, 5 NC, 6 IN, pad GND. RθJA 100.2 °C/W against 184–231, so the LDOs run cooler
    (hottest 98.6 °C).
  - TPS7A20285 → DQN X2SON 1 × 1 mm (C3748388, 708 in stock). TI ZHCSKY8G: 1 OUT, 2 GND, 3 EN, 4 IN, 5 pad.
- **Transistors:** 2N7002 SOT-23 → 2N7002KM SOT-723 (C5174641).
- **Diodes:**
  - B5819W SOD-123 → B5819WS SOD-323 (C22624).
  - Bootstrap B0540WS → NSR0340V2T1G SOD-523, 40 V (C94388).
  - Gate-supply Zener BZT52C18S → MM5Z18VT1G SOD-523, 500 mW (C327501). **This fixes a stage 3 gap:** at 4S
    LiHV (17.4 V) a low-tolerance 16.8 V Zener conducts continuously, about 0.11 W. That is over a
    200 mW part derated at the hot board (0.096 W allowed). New `power_tree.py` gate `zener_steady`: PASS
    at 0.111 W vs 0.299 W.
- **Flash:** W25Q128JVSIQ SOIC-8 → W25Q128JVPIQ WSON-8 6 × 5 mm (C190862). Exposed pad to GND, ASSUME.
- **OSD crystal:** 27 MHz 3225 → 2016 X201627MOB4SI (C5210654).

**Not possible:**
- AT32F421K8U7-4 (4 × 4 mm): 0 in stock.
- No passive 8 MHz crystal in 2016 is stocked, so the flight-controller and RTC6705 crystals stay 3225.

**Cost:** about 24 new JLC Extended part types (every 0201 is Extended).

## Result: still does not fit 32 × 32 mm

| Spacing basis | Total | 32 mm (2048 mm²) | 36 mm (2592 mm²) |
|---|---|---|---|
| KiCad library courtyards, no overlap (the courtyard gate Board C passed) | 2095 mm² | **102 %** | 81 % |
| JLC's published minimum spacing table (below), estimated as half-spacing halos | 2389 mm² | **117 %** | 92 % |
| Tight, pads/body + 0.15 mm (0.3 mm part to part) | 1877 mm² | 92 % | 72 % |
| Tight, + 0.10 mm, with an external bulk capacitor | 1696 mm² | 83 % | 65 % |

**JLC table** (jlcpcb.com/help/article/minimum-spacing-for-smd-components, updated 9 Sep 2026):
- 0201/0402 to each other: 0.15 mm
- 0603/0805: 0.18 mm; 1206: 0.25–0.35 mm
- SOT: 0.2–0.4 mm; SOIC: 0.4–0.5 mm
- **QFN to anything: 1.0 mm**

BC45 has about 40 QFN-class parts (QFN, WSON, LGA, crystals).

The tight rows sit below **both** the KiCad courtyard gate and JLC's table. Using them would loosen a
gate, which needs the owner's explicit word. No placement was attempted.
