"""Per-balloon mass, cost (INR) and power budget for three builds, plus the
helium/hydrogen needed and the float-volume check.

  python3 sim/mass_cost.py        # prints and writes out/mass_cost.md

Prices are Dec-2026 estimates for small quantities (10-50 units) landed in
Mumbai: Indian distributors (Robu, Robocraze, Evelta, element14 India) for
modules, AliExpress/LCSC + ~40% duty/shipping for imports. Treat each as +-30%.
Edit the tables, not the totals.
"""
from __future__ import annotations

import os

M_AIR, M_HE, M_H2 = 0.0289647, 0.0040026, 0.002016
MOLAR_VOL = 0.02462  # m^3/mol at 300 K, 1 atm

# Gas prices (INR per m^3 at 1 atm), see docs/COST_AND_WEIGHT.md for sources
HELIUM_INR_M3 = 2000   # 7 m^3 cylinder at ~Rs 14k (IndiaMART listings span Rs 10k-21k)
HYDROGEN_INR_M3 = 350  # industrial H2 7 m^3 cylinder ~Rs 2-3k; needs PESO-compliant handling
FILL_LOSS = 1.15       # regulator/line/fill-weight losses

# name, mass g, INR, note
PICO_PARTS = [
    ("Envelope: 36in foil, pre-stretched (Qualatex-class, imported)", 30, 600, "superpressure; no valve"),
    ("MCU+radio: STM32WLE5 module (Seeed Wio-E5 / RAK3172), +22 dBm", 2, 1000, "Wio-E5 has a WPC ETA"),
    ("GNSS: ATGM336H + 15 mm patch", 5, 450, "pico-flyer standard; high-altitude mode"),
    ("Solar: 4x 52x19 mm mono cells (~0.4 W)", 5, 300, "taped flat + 1 vertical"),
    ("Night cell: 1x AAA Li-FeS2 primary (Energizer L91)", 8, 180, "rated to -40 C; duty-cycled RX at night"),
    ("PCB 0.6 mm 2-layer + passives + LDO + diode-OR", 3, 300, "JLC 5-off amortised"),
    ("Antenna: 1/4-wave 86 mm wire + radials", 1, 20, ""),
    ("Geofence cut-down: nichrome on envelope seam + MOSFET", 1, 40, "terminates before borders/sea"),
    ("Line, tape, mylar sleeve", 2, 50, ""),
]
VALBAL_PARTS = [
    ("Envelope: 350 g latex (Hwoyee/Totex class, imported)", 350, 3800, "zero-pressure below burst"),
    ("MCU+radio: STM32WLE5 module, +22 dBm", 2, 1000, ""),
    ("GNSS: u-blox MAX-M10S (airborne <4g mode, 80 km limit)", 4, 1400, "consumer chips cut out >18 km"),
    ("Baro: MS5611 (10-1200 mbar)", 1, 350, "BME280 bottoms out at 300 hPa (~9 km)"),
    ("Solar: 2 W ETFE flexible panel", 30, 600, "hangs vertical; ~30% effective"),
    ("Cell: 1000 mAh LiPo + 0.3 W heater + foam", 25, 450, "no charge below 0 C"),
    ("Charger: CN3791 MPPT (or BQ25570)", 2, 120, ""),
    ("Valve: printed neck valve + N20 gearmotor + spring", 50, 450, "ValBal-style"),
    ("Ballast hopper: printed auger + N20 gearmotor", 35, 350, "dry, sieved sand"),
    ("Cut-down: 2x nichrome (neck + payload line) + MOSFETs", 3, 100, "two independent terminations"),
    ("PCB 4-layer + passives + motor drivers", 10, 600, ""),
    ("Enclosure: 20 mm XPS foam box + foil", 30, 150, ""),
    ("Parachute 45 cm + 10 m line + radar reflector", 60, 700, "radar reflector per ICAO"),
    ("Antenna: 1/4-wave + radials", 3, 30, ""),
]
VALBAL_BALLAST_G = 500
# Tier L: locally built, sand ballast, no gas valve. Board price from hw/cost.py (50 pcs, landed).
TIER_L_PARTS = [
    ("Envelope: tetroon, 20 um LLDPE agri film, 4 heat seals, open appendix", 230, 100,
     "~13 m2 of film at ~Rs 250/kg + tape; impulse sealer; floats ~12 km"),
    ("Flight board L1, JLC-assembled (hw/, Wio-E5 + ATGM336H + 2x DRV8837)", 7, 1790, "hw/COST.md, 50 pcs landed"),
    ("GNSS antenna: 25 mm active patch with U.FL lead", 8, 150, ""),
    ("LoRa antenna: 1/4-wave wire + radials on U.FL pigtail", 3, 60, ""),
    ("Solar: 2x 5 V mini panels (~0.5-1 W, local)", 30, 250, "zener clamps cold Voc"),
    ("Night cells: 2x AAA Li-FeS2 (Energizer L92), in series", 15, 400, "-40 C rated; ~18 nights of relay"),
    ("Sand doser: printed PETG hopper + rotor (cad/doser.py)", 53, 60, "PETG ~Rs 1.2/g"),
    ("Doser motor: N20 gearmotor, ~5-8 rpm at 3.3 V", 10, 180, "0.2-0.33 g/s of sand"),
    ("Doser feedback: magnet + low-voltage hall switch board", 2, 45, "counts every revolution"),
    ("Cut-down: 2x nichrome (neck + payload line)", 4, 40, "board has both MOSFETs"),
    ("Foam/XPS wrap for cells and board", 10, 30, ""),
    ("Parachute 45 cm (ripstop or PE) + 10 m line", 15, 80, "for a ~0.2 kg payload after the sand"),
    ("Line, tape, ties", 6, 20, ""),
]
TIER_L_BALLAST_G = 250

# Tier S: an Iridium "shepherd". Tier L hardware plus the S1 power board (hw/sat_spec.py), a RockBLOCK 9603
# and a LiPo, built the WindBorne way: vent valve at the top, filled through the valve (no open appendix),
# Mylar heat shield over the electronics. A few of these carry the satellite link for the cheap Tier L fleet.
# The envelope is sized by sim/envelope_design.py for this payload (see tier_s_parts()).
TIER_S_FIXED = [
    ("Flight board L1, JLC-assembled (unchanged)", 7, 1790, "hw/COST.md, 50 pcs landed"),
    ("S1 Iridium power board, JLC-assembled (LiPo charger + 5 V boost)", 3, 380, "hw/COST_S1.md, 50 pcs landed"),
    ("RockBLOCK 9603 Iridium SBD modem", 39, 25000, "ASSUMED price: check Ground Control's list + import duty"),
    ("Iridium antenna, approved passive patch, SMA", 25, 4000, "ASSUMED; a GPS antenna will not do"),
    ("Cell: 1S 1000 mAh protected LiPo (replaces the AAA pair)", 22, 400, "charged only above ~0 C (S1 NTC)"),
    ("Solar: 2x 6 V 1 W panels", 60, 500, "Iridium ~1.1 Wh/day at 4 messages an hour"),
    ("Heat shield: Mylar pyramid over board + cell", 8, 60, "WindBorne's 'Luxor' idea: reflects Earth's IR"),
    ("GNSS antenna: 25 mm active patch with U.FL lead", 8, 150, ""),
    ("LoRa antenna: 1/4-wave wire + radials on U.FL pigtail", 3, 60, ""),
    ("Vent valve, film mount (cad/valve.py) + N20 + hall + 4-wire lead", 52, 300, "fill through it; no appendix"),
    ("Sand doser: printed hopper + rotor, long sand sleeve above it", 55, 70, "string-bean ballast spreads the mass"),
    ("Doser motor: N20 gearmotor", 10, 180, ""),
    ("Doser feedback: 4 magnets + hall switch board", 3, 50, ""),
    ("Cut-down: 2x nichrome (neck + payload line)", 4, 40, ""),
    ("Foam/XPS wrap", 10, 30, ""),
    ("Parachute 45 cm + 10 m line", 15, 80, ""),
    ("Line, tape, ties, recovery sticker (QR, 4 languages)", 7, 25, "'I am a weather balloon' + return address"),
]
TIER_S_BALLAST_G = 300
TIER_S_FLOAT_KM = 20.5   # WindBorne-style: above all airline traffic (sim/tier_h_compare.py)
TIER_S_FILM = "lldpe15"

# Tier H: LoRa-only, flies where WindBorne flies (16-20.5 km, above FL510). Tier L electronics with a
# u-blox MAX-M10S in place of the ATGM336H (consumer GNSS cuts out above 18 km), the vent valve and a
# Mylar shield; 15 um cold-rated mLLDPE envelope full at 20.5 km.
TIER_H_FIXED = [
    ("Flight board L1, JLC-assembled, with u-blox MAX-M10S fitted", 7, 2890, "hw/COST.md + ~$12.5 for the M10S (ASSUMED)"),
    ("GNSS antenna: 25 mm active patch with U.FL lead", 8, 150, ""),
    ("LoRa antenna: 1/4-wave wire + radials on U.FL pigtail", 3, 60, ""),
    ("Solar: 2x 5 V mini panels (~0.5-1 W, local)", 30, 250, ""),
    ("Night cells: 2x AAA Li-FeS2 (Energizer L92)", 15, 400, "rated -40 C: keep them under the shield"),
    ("Heat shield: Mylar pyramid over board + cells", 8, 60, "the tropopause crossing is -75 C"),
    ("Vent valve, film mount (cad/valve.py) + N20 + hall + 4-wire lead", 52, 300, "fill through it; no appendix"),
    ("Sand doser: printed hopper + rotor, long sand sleeve above it", 55, 70, ""),
    ("Doser motor: N20 gearmotor", 10, 180, ""),
    ("Doser feedback: 4 magnets + hall switch board", 3, 50, ""),
    ("Cut-down: 2x nichrome (neck + payload line)", 4, 40, ""),
    ("Foam/XPS wrap", 10, 30, ""),
    ("Parachute 45 cm + 10 m line", 15, 80, ""),
    ("Line, tape, ties, recovery sticker (QR, 4 languages)", 7, 25, ""),
]
TIER_H_BALLAST_G = 300
PICO_ENV_M3 = 0.20  # 36in foil full volume; assumption, measure in a fill test


def sized_parts(fixed, ballast_g, float_km, film_key, film_inr):
    """Size the tetroon for this payload with sim/envelope_design.py (valved: no appendix)."""
    import envelope_design as ed
    film = next(f for f in ed.FILMS if f["key"] == film_key)
    payload = float(sum(p[1] for p in fixed))
    a, plan = ed.size_for(film, float_km, payload, float(ballast_g), 0.0)
    env = (f"Envelope: tetroon, {film['um']} um {'mLLDPE' if film_key == 'lldpe15' else 'LDPE'}, edge {a:.2f} m "
           f"({plan['V']:.1f} m3), valve-filled", round(plan["env_g"]), film_inr,
           f"sim/envelope_design.py; full at {float_km:g} km")
    return [env] + fixed


def tier_s_parts():
    return sized_parts(TIER_S_FIXED, TIER_S_BALLAST_G, TIER_S_FLOAT_KM, TIER_S_FILM, 350)


def tier_h_parts():
    return sized_parts(TIER_H_FIXED, TIER_H_BALLAST_G, 20.5, "lldpe15", 350)


def gas_needed(m_sys_kg, free_lift_kg, gas="he"):
    M = M_HE if gas == "he" else M_H2
    n = (m_sys_kg + free_lift_kg) / (M_AIR - M)
    return n, n * MOLAR_VOL


def float_volume(m_total_kg, rho_air):
    return m_total_kg / (rho_air * (1 - M_HE / M_AIR))


def build(name, parts, ballast_g, free_lift_frac):
    m_g = sum(p[1] for p in parts) + ballast_g
    inr = sum(p[2] for p in parts)
    fl = free_lift_frac * m_g / 1000
    n, v_he = gas_needed(m_g / 1000, fl, "he")
    _, v_h2 = gas_needed(m_g / 1000, fl, "h2")
    return dict(name=name, parts=parts, ballast_g=ballast_g, mass_g=m_g, parts_inr=inr,
                he_m3=v_he * FILL_LOSS, h2_m3=v_h2 * FILL_LOSS,
                he_inr=v_he * FILL_LOSS * HELIUM_INR_M3, h2_inr=v_h2 * FILL_LOSS * HYDROGEN_INR_M3,
                free_lift_g=fl * 1000, mol=n)


def power_budget():
    """mW averages. STM32WL/SX1262 datasheet currents at 3.3 V."""
    rx_cont = 4.6 * 3.3          # SX1262 RX, DC-DC
    rx_duty = 0.15 * 4.6 * 3.3   # CAD/duty-cycled listen at night (~15 %)
    mcu = 0.6 * 3.3
    gnss_cont = 25 * 3.3
    gnss_ps = 0.1 * gnss_cont    # 1 fix / 2 min
    tx_peak = 118 * 3.3          # +22 dBm
    tx_duty = 0.01               # <=1 % airtime (self-imposed / SRD rule)
    tx = tx_peak * tx_duty
    heater_night = 300.0 * 0.4   # 0.3 W, thermostat ~40 % at -50 C ambient
    valve = 1000 * (10 / 1440)   # 1 W x 10 min per day
    drop = 500 * (8 / 1440)      # 0.5 W x 8 min per day
    rows = [
        ("SX1262 receive (mesh listen)", rx_cont, rx_duty),
        ("SX1262 transmit +22 dBm, 1% duty", tx, tx),
        ("MCU (STM32WL) active/sleep mix", mcu, mcu),
        ("GNSS power-save, 1 fix / 2 min", gnss_ps, gnss_ps),
        ("Battery heater (ValBal only)", 0.0, heater_night),
        ("Valve motor (ValBal only, daily avg)", valve, 0.0),
        ("Ballast motor (ValBal only, daily avg)", 0.0, drop),
    ]
    return rows


def write():
    pico = build("Tier A: pico relay (superpressure foil)", PICO_PARTS, 0, 0.10)
    valbal = build("Tier B: valve + ballast latex (your spec)", VALBAL_PARTS, VALBAL_BALLAST_G, 0.15)
    tierl = build("Tier L: local polyethylene tetroon + sand doser (hydrogen)", TIER_L_PARTS, TIER_L_BALLAST_G, 0.11)
    tierh = build("Tier H: WindBorne altitude, 16-20.5 km, LoRa only", tier_h_parts(), TIER_H_BALLAST_G, 0.11)
    tiers = build("Tier S: Iridium shepherd at Tier H altitude (+ S1 + RockBLOCK 9603)", tier_s_parts(),
                  TIER_S_BALLAST_G, 0.11)
    L = ["# Mass, cost and power (generated by `sim/mass_cost.py`)", ""]
    for b in (pico, valbal, tierl, tierh, tiers):
        L += [f"## {b['name']}", "", "| part | g | ₹ | note |", "|---|---|---|---|"]
        for p in b["parts"]:
            L.append(f"| {p[0]} | {p[1]} | {p[2]:,} | {p[3]} |")
        if b["ballast_g"]:
            L.append(f"| Ballast: dry sand | {b['ballast_g']} | 0 | day/night cycling (sim: ~50 g/day for Tier L) |")
        L.append(f"| **System mass (excl. gas)** | **{b['mass_g']}** | **{b['parts_inr']:,}** | |")
        L += ["", f"- Free lift at launch: {b['free_lift_g']:.0f} g",
              f"- Helium: {b['he_m3']:.3f} m³ → ₹{b['he_inr']:,.0f}  (hydrogen: {b['h2_m3']:.3f} m³ → ₹{b['h2_inr']:,.0f})",
              f"- **Total per balloon with helium: ₹{b['parts_inr'] + b['he_inr']:,.0f}**; "
              f"with hydrogen: ₹{b['parts_inr'] + b['h2_inr']:,.0f}", ""]
    m_l = (tierl["mass_g"]) / 1000
    L.append(f"- Tier L float volume at 12 km (ρ≈0.31 kg/m³, hydrogen): {m_l / (0.31 * (1 - M_H2 / M_AIR)):.2f} m³ "
             "→ tetroon edge 2.65 m (2.19 m³); film full at ~12.5 km")
    # float checks
    m_v = (valbal["mass_g"]) / 1000
    for h, rho in ((16, 0.166), (19, 0.105)):
        L.append(f"- Tier B float volume at {h} km (ρ≈{rho} kg/m³): {float_volume(m_v, rho):.1f} m³ "
                 f"(350 g latex bursts near 36 m³ → fine)")
    m_p = pico["mass_g"] / 1000 + pico["mol"] * M_HE
    rho_f = m_p / PICO_ENV_M3
    L.append(f"- Tier A floats where ρ_air = {rho_f:.3f} kg/m³ ({PICO_ENV_M3} m³ envelope, ASSUMED: measure it) → "
             f"about {'9-10' if rho_f > 0.40 else '11-13'} km in the tropics")
    L += ["", "## Power budget (mW average)", "", "| load | day | night |", "|---|---|---|"]
    rows = power_budget()
    for r in rows:
        L.append(f"| {r[0]} | {r[1]:.1f} | {r[2]:.1f} |")
    day = sum(r[1] for r in rows)
    night = sum(r[2] for r in rows)
    pico_day = sum(r[1] for r in rows[:4])
    pico_night = sum(r[2] for r in rows[:4])
    L += [f"| **Tier B total** | **{day:.0f}** | **{night:.0f}** |",
          f"| **Tier A total (no heater/actuators)** | **{pico_day:.0f}** | **{pico_night:.0f}** |", "",
          f"- Tier B night energy: {night * 12 / 1000:.2f} Wh over 12 h → 1000 mAh LiPo (3.7 Wh) at ~{100 * night * 12 / 3700:.0f}% DoD.",
          f"- Tier B daily harvest needed: {(day * 12 + night * 12) / 1000 * 1.3:.2f} Wh (30% charge/derating loss) → "
          "2 W panel at ~30% effective for ~6 h gives ~3.6 Wh.",
          f"- Tier A night: {pico_night * 12 / 3.0 / 1000 * 1000:.0f} mAh/night at 3 V from the L91 "
          "(~1200 mAh, half usable at -40 C) → ~{:.0f} nights.".format(600 / (pico_night * 12 / 3.0)),
          f"- Tier A day: {pico_day:.0f} mW from ~0.4 W of cells (≥4x margin with random panel attitude).", ""]
    # Tier S: Iridium on top of the Tier A/L electronics
    msg_j = 40.0     # ASSUMED per SBD message incl. ~10 s supercap charge at 0.5 A x 5 V after each power-up
    day_msgs, night_msgs = 4, 2   # per hour: every 15 min by day, every 30 min at night
    sat_day, sat_night = msg_j * day_msgs / 3.6, msg_j * night_msgs / 3.6   # mW
    s_day, s_night = pico_day + sat_day, pico_night + sat_night
    night_wh = s_night * 12 / 1000
    day_wh = (s_day * 12 + night_wh * 1000 / 0.85) / 1000 / 0.7   # 0.7 = linear charger + battery losses
    L += ["## Tier S power (Iridium shepherd)", "",
          f"- RockBLOCK 9603: {msg_j:.0f} J per message (ASSUMED), {day_msgs}/h by day and {night_msgs}/h at night → "
          f"{sat_day:.0f} mW day, {sat_night:.0f} mW night on top of the board's {pico_day:.0f}/{pico_night:.0f} mW.",
          f"- Night: {night_wh:.2f} Wh from the 1000 mAh LiPo (3.7 Wh) → {100 * night_wh / 3.7:.0f} % depth of discharge.",
          f"- Day harvest needed: {day_wh:.1f} Wh → 2 W of panel at ~30 % effective for ~8 h gives ~4.8 Wh.",
          "- Airtime is extra: Ground Control charges a monthly line rental plus credits per 50-byte message "
          "(check their current price list before budgeting).", ""]
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "mass_cost.md")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as fh:
        fh.write("\n".join(L))
    print("\n".join(L))
    return pico, valbal, tierl, tierh, tiers


if __name__ == "__main__":
    write()
