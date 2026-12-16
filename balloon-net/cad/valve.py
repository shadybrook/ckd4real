"""Universal gas vent valve: one printed rotary cartridge, two adapters, fits any balloon.

    cad/.venv/bin/python cad/valve.py     # -> cad/stl/valve_*.stl, cad/valve_preview.html, flow table

How it works (rotary shear valve, the same idea as the sand doser):

    cage + N20 motor (shaft down)      the N20 turns the rotor 60 deg: rotor ports line up with
          |                            the base ports (open) or sit over the lands (closed).
    [ rotor, 3 ports ]  magnet --+     A magnet on the rotor sits under a hall sensor when CLOSED,
    [ base,  3 ports ]           |     so the board knows the valve really shut.
          |  gas                 hall  No spring, no gasket to freeze: the faces shear any ice off,
    adapter A or B                     and with the motor off the valve stays as it is.

    A  film clamp ring: for polyethylene (tetroon) envelopes. Cut a 44 mm hole near the top,
       sandwich the film between base and ring with butyl tape, 6 x M3. Gas vents upward.
    B  neck spigot: for latex (or any balloon with a neck). Push the neck over the barbs and
       cable-tie it. Payload hangs from the two eyelets on the base. Gas vents downward.

Leak when closed: a 0.1 mm face gap at the ~5 Pa a zero-pressure envelope has at its top leaks
~5 % of what hydrogen already loses through 20 um film (see flow table). Put PTFE tape on the
rotor face; in neck mode (valve upside down) add a 0.5 mm PTFE or silicone washer on the hub.
All dimensions mm. PETG or ASA; nylon (PA12) for the neck spigot if it carries the payload.
"""
from __future__ import annotations

import math
import os

from manifold3d import Manifold

from doser import at, cyl, preview, write_stl

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- parameters
PORTS = 3
PORT_DEG = 36.0         # angular width of each port; closed = rotate 60 deg (180/PORTS)
PORT_RIN, PORT_ROUT = 9.0, 17.0
BASE_R, BASE_T = 34.0, 3.0      # base doubles as the clamp flange
SEAL_H = 0.4            # raised, lapped seal land the rotor slides on
ROTOR_R, ROTOR_T = 20.0, 2.4
HUB_R = 3.2
SHAFT_D, SHAFT_FLAT = 3.0, 2.5  # N20 D-shaft
SHAFT_LEN = 10.0        # N20 shaft length below the gearbox face
N20_W, N20_H = 12.0, 10.0
PLATE_T = 2.0
POST_R, POST_D = 24.0, 5.0
M2, M3 = 2.2, 3.3
CLAMP_R = 29.0          # 6 x M3 bolt circle for both adapters
MAGNET_D, MAGNET_H, MAGNET_R = 3.0, 1.5, 18.5
HALL_W, HALL_L, HALL_T = 6.4, 10.4, 1.8   # SOT-23 hall on a 10 x 6 mm breakout
SPIGOT_OD, SPIGOT_ID, SPIGOT_L = 26.0, 22.0, 30.0
WALL = 1.2

Z_ROT = BASE_T + SEAL_H                 # rotor underside
Z_ROT_TOP = Z_ROT + ROTOR_T
Z_PLATE_TOP = 1.5 + SHAFT_LEN           # shaft tip rides 1.5 mm above the base bottom
Z_PLATE = Z_PLATE_TOP - PLATE_T
Z_HUB_TOP = Z_PLATE_TOP - 0.5


def sector(r_in, r_out, deg, h, a0):
    """Annular sector (extruded), centred on angle a0 (radians)."""
    n = max(8, int(deg / 3))
    a = [a0 + math.radians(deg) * (i / n - 0.5) for i in range(n + 1)]
    pts = [(r_out * math.cos(t), r_out * math.sin(t)) for t in a] + \
          [(r_in * math.cos(t), r_in * math.sin(t)) for t in reversed(a)]
    from manifold3d import CrossSection
    return Manifold.extrude(CrossSection([pts]), h)


def ports(h, z, offset):
    m = None
    for k in range(PORTS):
        s = at(sector(PORT_RIN, PORT_ROUT, PORT_DEG, h, offset + 2 * math.pi * k / PORTS), 0, 0, z)
        m = s if m is None else m + s
    return m


def bolt_holes(r, d, n, h, z, a0=0.0, seg=24):
    m = None
    for k in range(n):
        a = a0 + 2 * math.pi * k / n
        c = at(cyl(h, d / 2, seg=seg), r * math.cos(a), r * math.sin(a), z)
        m = c if m is None else m + c
    return m


POST_A0 = math.radians(30)              # posts between the hall (at 0 deg) and the clamp bolts


def base():
    b = cyl(BASE_T, BASE_R) + at(cyl(SEAL_H, ROTOR_R + 0.5) - cyl(SEAL_H + 0.1, PORT_RIN - 1.5), 0, 0, BASE_T - 0.01)
    for s in (-1, 1):                    # payload / tether eyelets
        lug = at(Manifold.cube((10, 12, BASE_T), True), s * (BASE_R + 3), 0, BASE_T / 2)
        b = b + lug - at(cyl(BASE_T + 0.2, 2.2, seg=24), s * (BASE_R + 4), 0, -0.1)
    b -= ports(BASE_T + SEAL_H + 0.2, -0.1, 0.0)
    b -= at(cyl(BASE_T + SEAL_H, SHAFT_D / 2 + 0.25, seg=32), 0, 0, 1.0)  # blind bearing for the shaft tip
    b -= bolt_holes(CLAMP_R, M3, 6, BASE_T + 0.2, -0.1)
    b -= bolt_holes(POST_R, 1.8, 3, BASE_T + 0.2, -0.1, POST_A0)          # M2 self-tapping into the base
    return b


def rotor():
    r = cyl(ROTOR_T, ROTOR_R) + cyl(Z_HUB_TOP - Z_ROT, HUB_R, seg=48)
    r -= ports(ROTOR_T + 0.2, -0.1, math.pi / PORTS)                     # offset: closed at 0 deg
    d = cyl(Z_HUB_TOP - Z_ROT + 0.2, SHAFT_D / 2 + 0.1, seg=32) ^ \
        at(Manifold.cube((SHAFT_D + 1, SHAFT_FLAT + 0.1, 40), True), SHAFT_D / 2 - SHAFT_FLAT / 2 - 0.05, 0, 0)
    r -= at(d, 0, 0, -0.1)
    r -= at(cyl(MAGNET_H + 0.1, MAGNET_D / 2 + 0.1, seg=24), MAGNET_R, 0, ROTOR_T - MAGNET_H)  # magnet on top, 0 deg
    return at(r, 0, 0, Z_ROT)


def cage():
    """Three posts + top plate with the N20 clip and the hall-sensor boss. Gas leaves between posts."""
    c = at(cyl(PLATE_T, ROTOR_R + 6), 0, 0, Z_PLATE)
    for k in range(3):
        a = POST_A0 + 2 * math.pi * k / 3
        c = c + at(cyl(Z_PLATE - BASE_T, POST_D / 2, seg=32), POST_R * math.cos(a), POST_R * math.sin(a), BASE_T)
    clip_h = 10.0
    c = c + at(Manifold.cube((N20_W + 2 * WALL, N20_H + 2 * WALL, clip_h), True), 0, 0, Z_PLATE_TOP + clip_h / 2)
    c -= at(Manifold.cube((N20_W + 0.3, N20_H + 0.3, clip_h + 0.2), True), 0, 0, Z_PLATE_TOP + clip_h / 2 + 0.1)
    c -= at(Manifold.cube((N20_W + 2 * WALL + 1, 3, 1.6), True), 0, 0, Z_PLATE_TOP + clip_h - 3)  # zip-tie slot
    c -= at(cyl(PLATE_T + 0.2, HUB_R + 0.5, seg=48), 0, 0, Z_PLATE - 0.1)
    boss_z0 = Z_ROT_TOP + 0.6
    boss = at(Manifold.cube((HALL_L + 2 * WALL, HALL_W + 2 * WALL, Z_PLATE - boss_z0 + 0.01), False),
              MAGNET_R - (HALL_L + 2 * WALL) / 2, -(HALL_W + 2 * WALL) / 2, boss_z0)
    pocket = at(Manifold.cube((HALL_L, HALL_W, HALL_T), False), MAGNET_R - HALL_L / 2, -HALL_W / 2, boss_z0 - 0.01)
    wire = at(cyl(PLATE_T + Z_PLATE - boss_z0 + 1, 1.0, seg=16), MAGNET_R + 3, 0, boss_z0)
    c = c + boss - pocket - wire
    c -= bolt_holes(POST_R, M2, 3, Z_PLATE_TOP, 0, POST_A0)
    return c


def clamp_ring():
    """Adapter A: goes inside the envelope; film is sandwiched between it and the base."""
    r = cyl(2.5, BASE_R) - at(cyl(2.7, PORT_ROUT + 3.5), 0, 0, -0.1)
    r -= bolt_holes(CLAMP_R, M3, 6, 2.7, -0.1)
    return at(r, 0, 0, -2.5 - 3)          # drawn 3 mm below the base (exploded)


def neck_spigot():
    """Adapter B: barbed tube for a balloon neck, bolts under the base."""
    flange = cyl(3.0, BASE_R) - bolt_holes(CLAMP_R, M3, 6, 3.2, -0.1)
    tube = at(cyl(SPIGOT_L, SPIGOT_OD / 2, seg=96), 0, 0, -SPIGOT_L)
    for z in (-SPIGOT_L + 4, -SPIGOT_L + 12):     # two barbs, sharp edge facing the flange
        tube = tube + at(cyl(4, SPIGOT_OD / 2 + 1.6, SPIGOT_OD / 2, seg=96), 0, 0, z)
    m = flange + tube - at(cyl(SPIGOT_L + 3.4, SPIGOT_ID / 2, seg=96), 0, 0, -SPIGOT_L - 0.2)
    return at(m, 0, 0, -3.0 - 3)


# ---------------------------------------------------------------- flow
def flow_table():
    """Vent rate at full open, orifice model mdot = Cd A sqrt(2 dp rho_gas)."""
    a_open = PORTS * math.radians(PORT_DEG) / 2 * (PORT_ROUT ** 2 - PORT_RIN ** 2) * 1e-6   # m^2
    cd, g = 0.6, 9.81
    rows = []
    # name, rho_air, p, T, gas molar mass, dp source
    for name, rho_a, p, t, mg, dp_kind, h in (
        ("Tier L+ (4.8 m PE tetroon, top mount, 17 km, H2)", 0.1405, 8850, 216.65, 0.002016, "column", 0.816 * 4.8),
        ("Tier L (2.65 m PE tetroon, top mount, 12 km, H2)", 0.312, 19400, 216.65, 0.002016, "column", 0.816 * 2.65),
        ("Tier B (latex, neck mount, 17 km, He)", 0.1405, 8850, 216.65, 0.004003, "latex", 0.0),
    ):
        rho_g = p * mg / (8.314 * t)
        dp = (rho_a - rho_g) * g * h if dp_kind == "column" else 100.0   # latex overpressure: ASSUMED, measure
        mdot = cd * a_open * math.sqrt(2 * dp * rho_g)
        lift_g_min = mdot * (rho_a / rho_g - 1) * 1000 * 60
        gap_leak = PORTS * 2 * (PORT_ROUT - PORT_RIN) * 1e-3 * (0.1e-3) ** 3 * dp / (12 * 9e-6 * 3.8e-3) * rho_g
        rows.append((name, dp, mdot * 1e6, lift_g_min, gap_leak * 1e6))
    return a_open, rows


if __name__ == "__main__":
    PETG = 1.27
    parts = {"valve_base": (base(), "#38bdf8"), "valve_rotor": (rotor(), "#f59e0b"),
             "valve_cage": (cage(), "#a78bfa"), "valve_clamp_ring": (clamp_ring(), "#94a3b8"),
             "valve_neck_spigot": (neck_spigot(), "#34d399")}
    explode = {"valve_base": 0, "valve_rotor": 8, "valve_cage": 20, "valve_clamp_ring": -6, "valve_neck_spigot": -30}
    shown, total = {}, 0.0
    for name, (m, col) in parts.items():
        path, v, t = write_stl(m, name)
        grams = m.volume() / 1000 * PETG
        if name != "valve_neck_spigot":
            total += grams
        vv = v.copy()
        vv[:, 2] += explode[name]
        shown[name] = (vv, t, col)
        print(f"{name:18s} {grams:5.1f} g  {len(t):6d} triangles  -> {os.path.relpath(path, HERE)}")
    preview(shown, os.path.join(HERE, "valve_preview.html"), title="Universal vent valve",
            caption="Universal vent valve, exploded: cage + N20 (purple), rotor (orange), base (blue), "
                    "film clamp ring (grey) or neck spigot (green). Drag to rotate.", zoff=0)
    a_open, rows = flow_table()
    print(f"film-mount valve: {total:.0f} g printed + N20 10 g + magnet + hall board + screws ~ {total + 16:.0f} g")
    print(f"open area {a_open * 1e6:.0f} mm^2 (= a {2 * math.sqrt(a_open / math.pi) * 1000:.1f} mm hole); "
          f"rotate {180 / PORTS:.0f} deg to open or close")
    print(f"{'case':52s} {'dp Pa':>6s} {'mg/s':>7s} {'lift g/min':>10s} {'closed leak mg/s':>16s}")
    for name, dp, mg_s, lift, leak in rows:
        print(f"{name:52s} {dp:6.1f} {mg_s:7.1f} {lift:10.1f} {leak:16.4f}")
