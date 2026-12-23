# BC46 vs commercial AIOs: where the gap is (15 Dec 2026)

## What the shipping boards fit

| Board | Content | Size | Source |
|---|---|---|---|
| BETAFPV Cube 2-4S 20A | STM32G473 + 2-4S 20 A ESC + serial ELRS + AT7456E OSD (no VTX) | 32.5 × 32.5 mm board, 4.6 g | betafpv.com product page |
| BETAFPV Matrix 1S 5IN1 | G473 + 1S 5 A ESC + ELRS + 400 mW VTX + OSD | 26 mm mount, 1.0 mm PCB, 3.9 g | betafpv.com, getfpv.com |
| NeutronRC F411, HAKRC F4126 (whoop AIOs) | FC + ESC | "8-layer 2 oz, 2-order blind via" (vendor claim, not measured) | multirotorguide list |
| OpenAIO (open source) | RP2354 + 4× AM32 + ELRS + OSD | 35.4 mm, 8L HDI 1+6+1 | the core was hand-routed; the owner spent about 23 h routing |
| BC46 | G473 + 4× AM32 10 A + ELRS + VTX + PA + OSD + baro + flash | 46 mm, 6/8L through vias, 418 parts | |

- The Cube uses the same MCU and OSD chip as BC46, with a bigger ESC and no VTX, and fits in **half our area**.
- Content is not what blocks BC46. The method is.

## What g11's 138 opens are (cad/drc.json)

- **By block:** ESC cells 65, power rails 39 (V5 17), FC 18, ELRS 11, VTX/OSD 5.
- **By length:** under 1 mm 11, 1–3 mm 24, 3–6 mm 29, 6–12 mm 32, over 12 mm 42.
- **Examples a human would never leave:**
  - U15 (PA) pins 18-19-20 (V5) are adjacent at 0.5 mm pitch and unjoined; pins 8-9 likewise.
  - Phase node: FET pad 9 to bootstrap cap to FD6288 pin, about 4 mm on one layer (B.Cu), open in all
    four cells (Q3/C102/U19, Q9/C132/U23, ...).
  - Back-EMF dividers placed far from their MCU pin: R126 (E4_FBB) is 18 mm from U24; R121 and R122 are 6 mm
    apart.

## The gap, ranked

1. **They do not autoroute.** Dense AIOs are routed by a person with an interactive push-and-shove router.
   The ESC cell is routed once and copied 4×, and Freerouting is not used on the whole board. OpenAIO's own
   record: one Freerouting pass, then by hand. We ask a maze router to do everything, and it leaves 35 opens
   under 3 mm.
2. **They place for routing.** Every small passive sits on its pin, and the route is planned while placing.
   Our placer satisfies the gates (RF, current, keep-outs) and the router finds out later. 42 opens are over
   12 mm.
3. **Via technology.** Commercial whoop AIOs advertise 8 layers with blind vias, and OpenAIO is HDI 1+6+1.
   Our through-only rule (owner choice) makes every via block every layer.
4. **Reuse.** Each commercial board is a revision of a proven layout. We generate from scratch.

## What we can do with local tools (proposed Generation 7)

- **ESC cell template:**
  - Write one ESC cell's routing as code: driver to FET gates, phase/bootstrap node, back-EMF dividers moved
    next to the MCU pins.
  - Copy it to the four cells by their placement transform.
  - Lock it, so Freerouting sees it as fixed copper.
  - Targets the 65 ESC opens.
- **Short-hop finisher:** a local maze route for every open under 6 mm after Freerouting (64 opens), with
  the same "no new errors, unconnected must not rise" rule as the via nudge.
- **Placement pass:** pull each 2-pin passive to within about 1.5 mm of the pin it serves when nothing
  blocks it. Gates re-run after it.
- **Owner options:**
  - hand-finish the last tens in KiCad, as OpenAIO did;
  - HDI blind vias (quote only).
