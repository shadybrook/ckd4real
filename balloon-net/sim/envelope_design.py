"""Size a home-made tetroon from plastic sheet you can buy online in India.

A tetroon is a tetrahedron made from a tube: seal the tube's two ends at 90 deg to each other.
From flat sheet that is two rectangles of a x h (h = a*sqrt(3)/2), or one sheet of 2a x h folded
in half, so every seam is a straight line an impulse sealer or an iron can do.

For each film this finds the edge a at which the balloon is just full at the target float height:
    V(a) * (rho_air(z) - rho_gas(z)) = m_envelope(a) + m_payload + m_ballast
with V = a^3 / (6 sqrt 2). It also says what sheet to buy, how much gas the launch needs, and
the weight to fill against (fill until the balloon just lifts it), so you never have to measure volume.

Run:  python3 sim/envelope_design.py   (standard library only)
Writes out/envelope_design.md and out/tetroon_pattern.svg.
"""
from __future__ import annotations

import math
import os

G = 9.80665
R = 287.053          # J/kg/K, dry air
M_AIR, M_H2, M_HE = 28.965, 2.016, 4.003
# Atmosphere over India: mean geopotential height and temperature of each GFS pressure level in the six
# cached wind months (data/gfs: Jan 2024/25, Apr 2025, Jul 2024/25, Oct 2025), plus a 27 C, 1009 hPa ground.
# Note the cold tropical tropopause: -75 C at 16-19 km, far colder than ISA's -56 C.
GFS_MEAN = [  # (hPa, m, C)
    (1009, 0, 27.0), (850, 1500, 18.7), (700, 3100, 9.2), (500, 5800, -6.7), (300, 9600, -31.3),
    (250, 10900, -40.5), (200, 12400, -51.0), (150, 14200, -63.5), (100, 16600, -75.5),
    (70, 18700, -73.7), (50, 20700, -66.2)]
STRAT_WARMING = 0.0025   # ASSUMED: K/m above 50 hPa (tropical stratosphere warms ~2.5 K/km to 25 km)

PAYLOAD_G = 170.0    # L1 board, cells, doser, antenna (Tier L)
BALLAST_G = 250.0
FREE_LIFT = 0.11     # launch free lift as a fraction of the system mass
APPENDIX_G = 8.0     # 30 cm lay-flat tube sleeve + tie
LOAD_PATCH_G = 10.0  # fibreglass tape star at the bottom corner + top valve patch
SEAM_TAPE_G_PER_M = 1.3   # ASSUMED: 24 mm clear packing tape over each seam (~54 g/m^2)
SEAM_OVERLAP_M = 0.012    # 12 mm overlap per seam (extra film in the cut sizes)

# Films. g/m^2 = density x thickness. "look for" is what to type into Amazon.in / Flipkart; the
# listings vary, so check thickness ("micron", or "gauge": 100 gauge = 25 um) and size before buying.
FILMS = [
    dict(key="hdpe10", name="HDPE 10 um painter's drop cloth", rho=0.95, um=10,
         look="\"plastic drop cloth 4 x 5 m\" / \"painting dust sheet\"",
         sheet=(4.0, 5.0), note="lightest; crinkly, tears easily from a nick, check for pinholes"),
    dict(key="ldpe20", name="LDPE/LLDPE 20-25 um packaging or agri film", rho=0.92, um=20,
         look="\"LDPE film roll 25 micron\" / \"100 gauge polythene roll\"",
         sheet=(3.0, 20.0), note="the design film: soft, stretchy, seals well (sizes vary, often bought by the kg)"),
    dict(key="ldpe30", name="LDPE 30 um drop cloth", rho=0.92, um=30,
         look="\"LDPE dust sheet 30 micron 4 x 5 m\"",
         sheet=(4.0, 5.0), note="tough and easy to seal, but heavier"),
    dict(key="lldpe15", name="LLDPE 15 um metallocene film, cold-rated", rho=0.92, um=15,
         look="a film converter, not a hardware store: \"mLLDPE blown film 15 micron\", ask for the brittleness temperature",
         sheet=(6.0, 100.0), note="for high floats: WindBorne-thin; must pass the dry-ice bend test (-78 C)"),
    dict(key="ldpe50", name="LDPE 50 um 'transparent polythene sheet'", rho=0.92, um=50,
         look="\"transparent plastic sheet 200 gauge\"",
         sheet=(3.0, 10.0), note="the commonest listing; too heavy for flight, fine for a practice balloon"),
]

TARGETS_KM = (8.0, 10.0, 12.0)
HIGH_KM = (16.0, 18.0, 20.0, 22.0)   # WindBorne-style floats, above all airline traffic (FL510 = 15.5 km)
DEFAULT_KM = 12.0


def isa(z_m: float):
    """Pressure (Pa), temperature (K) and density at height z over India (GFS_MEAN, log-p interpolation)."""
    pts = GFS_MEAN
    if z_m <= pts[-1][1]:
        k = max(i for i in range(len(pts) - 1) if pts[i][1] <= z_m) if z_m > 0 else 0
        (p0, z0, t0), (p1, z1, t1) = pts[k], pts[k + 1]
        w = (z_m - z0) / (z1 - z0)
        T = t0 + w * (t1 - t0) + 273.15
        p = math.exp(math.log(p0) + w * (math.log(p1) - math.log(p0))) * 100
    else:
        p0, z0, t0 = pts[-1]
        T0 = t0 + 273.15
        T = T0 + STRAT_WARMING * (z_m - z0)
        p = p0 * 100 * (T / T0) ** (-G / (R * STRAT_WARMING))
    return p, T, p / (R * T)


def tetra_volume(a):
    return a ** 3 / (6 * math.sqrt(2))


def tetra_area(a):
    return math.sqrt(3) * a ** 2


def envelope_mass_g(a, film):
    h = a * math.sqrt(3) / 2
    film_m2 = tetra_area(a) + (2 * h + 2 * a) * SEAM_OVERLAP_M
    seams_m = 2 * h + 2 * a
    return film_m2 * film["rho"] * film["um"] + seams_m * SEAM_TAPE_G_PER_M + APPENDIX_G + LOAD_PATCH_G


def size(film, z_km, gas=M_H2):
    """Edge a (m) at which the balloon is just full at z_km, by bisection."""
    _, _, rho = isa(z_km * 1000)
    lift_per_m3 = rho * (1 - gas / M_AIR) * 1000  # g per m^3
    f = lambda a: tetra_volume(a) * lift_per_m3 - (envelope_mass_g(a, film) + PAYLOAD_G + BALLAST_G)
    lo, hi = 0.5, 12.0
    if f(hi) < 0:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return hi


# High-float builds (Tier H). Payloads from sim/mass_cost.py: LoRa-only = Tier L electronics + valve + Mylar;
# Iridium = the Tier S fixed parts. Valved, so no appendix.
HIGH_BUILDS = [("Tier H (LoRa only)", 230.0, 300.0), ("Tier H-S (Iridium shepherd)", 331.0, 300.0)]


def size_for(film, z_km, payload_g, ballast_g, appendix_g):
    """size() for another payload, without leaving the module globals changed."""
    global PAYLOAD_G, BALLAST_G, APPENDIX_G
    saved = PAYLOAD_G, BALLAST_G, APPENDIX_G
    PAYLOAD_G, BALLAST_G, APPENDIX_G = payload_g, ballast_g, appendix_g
    try:
        a = size(film, z_km)
        return (a, plan(film, a)) if a else (None, None)
    finally:
        PAYLOAD_G, BALLAST_G, APPENDIX_G = saved


def plan(film, a):
    h = a * math.sqrt(3) / 2
    env = envelope_mass_g(a, film)
    sys_g = env + PAYLOAD_G + BALLAST_G
    lift_g = sys_g * (1 + FREE_LIFT)
    bucket_g = lift_g - env  # the envelope carries itself, so it is not in the bucket
    _, _, rho0 = isa(0)
    gas = {}
    for name, M in (("H2", M_H2), ("He", M_HE)):
        gas[name] = lift_g / (rho0 * (1 - M / M_AIR) * 1000)
    W, L = film["sheet"]
    cut = a + SEAM_OVERLAP_M, h + SEAM_OVERLAP_M
    one_piece = (2 * a + SEAM_OVERLAP_M <= max(W, L) and h + SEAM_OVERLAP_M <= min(W, L)) or \
                (2 * a + SEAM_OVERLAP_M <= min(W, L) and h + SEAM_OVERLAP_M <= max(W, L))
    fits_two = (cut[0] <= W and 2 * cut[1] <= L) or (cut[0] <= L and 2 * cut[1] <= W) or \
               (2 * cut[0] <= L and cut[1] <= W) or (2 * cut[0] <= W and cut[1] <= L)
    return dict(a=a, h=h, V=tetra_volume(a), area=tetra_area(a), env_g=env, sys_g=sys_g,
                lift_g=lift_g, bucket_g=bucket_g, gas=gas, one_piece=one_piece, fits_two=fits_two, cut=cut,
                fill_fraction=gas["H2"] / tetra_volume(a))


def write_md(path, rows, best):
    L = ["# Home-made tetroon sizing (generated by `sim/envelope_design.py`)", "",
         f"Payload {PAYLOAD_G:.0f} g + sand {BALLAST_G:.0f} g, hydrogen, free lift {FREE_LIFT:.0%}. "
         "Atmosphere: mean of six months of GFS levels over India (`GFS_MEAN`). "
         "Edge *a* is the size at which the balloon is just full at that height (it floats there).", "",
         "| film | float | edge a | volume | envelope | system | buy (one sheet / two pieces) |",
         "|---|---|---|---|---|---|---|"]
    for film, z, p in rows:
        if p is None:
            L.append(f"| {film['name']} | {z:.0f} km | — | — | too heavy: never floats this high | | |")
            continue
        buy = "1 sheet folded" if p["one_piece"] else ("2 pieces" if p["fits_two"] else "join strips")
        L.append(f"| {film['name']} | {z:.0f} km | {p['a']:.2f} m | {p['V']:.2f} m³ | {p['env_g']:.0f} g | "
                 f"{p['sys_g']:.0f} g | {film['sheet'][0]:.0f}×{film['sheet'][1]:.0f} m: {buy} |")
    f, z, p = best
    L += ["", f"## Recommended build: {f['name']}, full at {z:.0f} km", "",
          f"- **Edge a = {p['a']:.2f} m**, panel height h = a·√3/2 = **{p['h']:.2f} m**.",
          f"- **Cut** one sheet {2 * p['a'] + SEAM_OVERLAP_M:.2f} × {p['cut'][1]:.2f} m and fold it in half "
          f"(one side seam), or two pieces {p['cut'][0]:.2f} × {p['cut'][1]:.2f} m (two side seams). "
          f"Sizes include a {SEAM_OVERLAP_M * 1000:.0f} mm seam overlap.",
          f"- Seams: {2 * p['h'] + 2 * p['a']:.1f} m in all, every one a straight line.",
          f"- Envelope {p['env_g']:.0f} g; system {p['sys_g']:.0f} g; volume {p['V']:.2f} m³; film area {p['area']:.1f} m².",
          f"- **Launch gas: {p['gas']['H2']:.2f} m³ H₂ or {p['gas']['He']:.2f} m³ He**, only "
          f"{p['fill_fraction']:.0%} of the bag. It looks like a limp, wrinkled sack at launch; that is correct. "
          f"The gas expands {1 / p['fill_fraction']:.1f}× on the way up and fills the bag at float.",
          f"- **Fill to weight, not volume:** tie the balloon's neck to a bucket weighing **{p['bucket_g']:.0f} g** "
          f"(payload {PAYLOAD_G:.0f} g + sand {BALLAST_G:.0f} g + {FREE_LIFT:.0%} free lift on the "
          f"{p['sys_g']:.0f} g system; the envelope carries itself) and fill until the bucket just leaves the ground.", ""]
    L += ["## High floats (Tier H): where WindBorne flies", "",
          "Above FL510 (15.5 km) a balloon is above every airliner and business jet. WindBorne keeps most of its "
          "fleet out of the airline cruise band and reaches about 25 km. Our wind data stops at 50 hPa (20.7 km), "
          "so the flight simulator steers Tier H between 16 and 20.5 km. Valved, no appendix; hydrogen.", "",
          "| build | film | full at | edge a | volume | envelope | system | launch H₂ | fill % |",
          "|---|---|---|---|---|---|---|---|---|"]
    for name, pay, bal in HIGH_BUILDS:
        for key in ("lldpe15", "ldpe20"):
            film = next(x for x in FILMS if x["key"] == key)
            for z in HIGH_KM:
                a, p = size_for(film, z, pay, bal, 0.0)
                if p is None:
                    L.append(f"| {name} | {film['um']} µm | {z:.0f} km | — | too heavy | | | | |")
                    continue
                L.append(f"| {name} | {film['um']} µm | {z:.0f} km | {a:.2f} m | {p['V']:.1f} m³ | {p['env_g']:.0f} g | "
                         f"{p['sys_g']:.0f} g | {p['gas']['H2']:.2f} m³ | {p['fill_fraction']:.0%} |")
    L += ["", "- **Film:** the 16–19 km tropopause over India averages −74 to −76 °C (GFS), the coldest air anywhere "
          "on the flight. Ordinary agri film is not rated for it; use a cold-rated metallocene LLDPE and pass "
          "the dry-ice bend test first.",
          "- **Sheet width:** a 5–6 m edge needs a 10–12 m wide sheet for the one-seam fold (greenhouse film "
          "comes this wide), or two pieces of a × h.",
          "- **GNSS:** most consumer GPS chips stop reporting above 18 km (export rules). Fit a u-blox MAX-M10S, "
          "which drops into the L1's u-blox MAX footprint, and set its airborne dynamic model.", ""]
    L += ["## Films to look for", "", "| film | g/m² | search terms | note |", "|---|---|---|---|"]
    for film in FILMS:
        L.append(f"| {film['name']} | {film['rho'] * film['um']:.1f} | {film['look']} | {film['note']} |")
    L += ["", "Listings vary and their thickness claims are often wrong: weigh a 1 m × 1 m piece on a kitchen "
          "scale. 9–10 g is 10 µm HDPE, 18–23 g is 20–25 µm LDPE, ~46 g is 50 µm.", ""]
    with open(path, "w") as fh:
        fh.write("\n".join(L))


def write_svg(path, p):
    a, h = p["a"], p["h"]
    s = 70 / a  # px per m for the panel drawings
    W, H = 1000, 480
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Helvetica,Arial,sans-serif" font-size="12">',
         '<rect width="100%" height="100%" fill="#fff"/>',
         '<style>.f{fill:#dbeefb;stroke:#2a6f97;stroke-width:1.5}.seal{stroke:#d1495b;stroke-width:4;fill:none}'
         '.fold{stroke:#2a6f97;stroke-dasharray:5 4;stroke-width:1.5}.t{fill:#222}.s{fill:#555;font-size:11px}'
         '.h{font-weight:bold;font-size:13px}</style>',
         f'<text x="20" y="26" class="h">Home tetroon: edge a = {a:.2f} m, h = {h:.2f} m. Red = heat seal, dashed = fold.</text>']
    # step 1: one sheet 2a x h folded
    x0, y0 = 30, 70
    w1, h1 = 2 * a * s, h * s
    o += [f'<text x="{x0}" y="{y0 - 12}" class="h">1. Cut {2 * a:.2f} × {h:.2f} m</text>',
          f'<rect x="{x0}" y="{y0}" width="{w1:.0f}" height="{h1:.0f}" class="f"/>',
          f'<line x1="{x0 + w1 / 2:.0f}" y1="{y0}" x2="{x0 + w1 / 2:.0f}" y2="{y0 + h1:.0f}" class="fold"/>',
          f'<text x="{x0}" y="{y0 + h1 + 16:.0f}" class="s">2a = {2 * a:.2f} m (+12 mm overlap)</text>',
          f'<text x="{x0}" y="{y0 + h1 + 30:.0f}" class="s">or 2 pieces a × h, two side seams</text>']
    # step 2: fold, seal side -> tube
    x0 = 210
    w2 = a * s
    o += [f'<text x="{x0}" y="{y0 - 12}" class="h">2. Fold, seal side</text>',
          f'<rect x="{x0}" y="{y0}" width="{w2:.0f}" height="{h1:.0f}" class="f"/>',
          f'<line x1="{x0 + w2:.0f}" y1="{y0}" x2="{x0 + w2:.0f}" y2="{y0 + h1:.0f}" class="seal"/>',
          f'<text x="{x0}" y="{y0 + h1 + 16:.0f}" class="s">a tube, lay-flat width a</text>']
    # step 3: seal bottom with appendix gap
    x0 = 340
    gap = 0.10 * s
    o += [f'<text x="{x0}" y="{y0 - 12}" class="h">3. Seal bottom</text>',
          f'<rect x="{x0}" y="{y0}" width="{w2:.0f}" height="{h1:.0f}" class="f"/>',
          f'<line x1="{x0 + 18 + gap:.0f}" y1="{y0 + h1:.0f}" x2="{x0 + w2:.0f}" y2="{y0 + h1:.0f}" class="seal"/>',
          f'<line x1="{x0}" y1="{y0 + h1:.0f}" x2="{x0 + 18:.0f}" y2="{y0 + h1:.0f}" class="seal"/>',
          f'<rect x="{x0 + 18:.0f}" y="{y0 + h1 - 8:.0f}" width="{gap:.0f}" height="40" fill="#f6e7c1" stroke="#a07c2c"/>',
          f'<text x="{x0}" y="{y0 + h1 + 50:.0f}" class="s">seal in a 10 cm appendix</text>',
          f'<text x="{x0}" y="{y0 + h1 + 64:.0f}" class="s">sleeve, 15 cm from a corner</text>']
    # step 4: twist 90 deg, seal top
    x0 = 500
    cx = x0 + w2 / 2
    o += [f'<text x="{x0}" y="{y0 - 12}" class="h">4. Turn top 90°, seal</text>',
          f'<path d="M{x0},{y0 + h1:.0f} L{x0 + w2:.0f},{y0 + h1:.0f} L{cx:.0f},{y0:.0f} Z" class="f"/>',
          f'<line x1="{cx - w2 * 0.22:.0f}" y1="{y0 - 10:.0f}" x2="{cx + w2 * 0.22:.0f}" y2="{y0 + 10:.0f}" class="seal"/>',
          f'<text x="{x0}" y="{y0 + h1 + 16:.0f}" class="s">top seal runs front-to-back,</text>',
          f'<text x="{x0}" y="{y0 + h1 + 30:.0f}" class="s">at 90° to the bottom seal:</text>',
          f'<text x="{x0}" y="{y0 + h1 + 44:.0f}" class="s">that makes the tetrahedron</text>']
    # step 5: flight picture
    x0, y0b = 700, 60
    A = (x0 + 120, y0b + 20)
    B = (x0 + 30, y0b + 150)
    C = (x0 + 230, y0b + 135)
    D = (x0 + 125, y0b + 260)
    o += [f'<text x="{x0}" y="{y0 - 12}" class="h">5. Flight: hangs corner-down</text>',
          f'<path d="M{A[0]},{A[1]} L{B[0]},{B[1]} L{D[0]},{D[1]} Z" fill="#cfe6f7" stroke="#2a6f97"/>',
          f'<path d="M{A[0]},{A[1]} L{C[0]},{C[1]} L{D[0]},{D[1]} Z" fill="#b5d8f1" stroke="#2a6f97"/>',
          f'<line x1="{B[0]}" y1="{B[1]}" x2="{C[0]}" y2="{C[1]}" class="seal"/>',
          f'<line x1="{A[0]}" y1="{A[1]}" x2="{D[0]}" y2="{D[1]}" stroke="#2a6f97" stroke-dasharray="3 3"/>',
          f'<circle cx="{A[0] + 25}" cy="{A[1] + 60}" r="9" fill="#888" stroke="#333"/>',
          f'<text x="{A[0] + 38}" y="{A[1] + 64}" class="s">valve (L+ only)</text>',
          f'<path d="M{D[0] - 30},{D[1] - 30} q-25,10 -30,40" stroke="#a07c2c" stroke-width="5" fill="none"/>',
          f'<text x="{D[0] - 120}" y="{D[1] + 18}" class="s">open appendix</text>',
          f'<line x1="{D[0]}" y1="{D[1]}" x2="{D[0]}" y2="{D[1] + 70}" stroke="#333"/>',
          f'<rect x="{D[0] - 22}" y="{D[1] + 70}" width="44" height="30" fill="#4a7c59" stroke="#222"/>',
          f'<text x="{D[0] + 28}" y="{D[1] + 90}" class="s">payload + sand ({PAYLOAD_G + BALLAST_G:.0f} g)</text>',
          f'<text x="{D[0] + 8}" y="{D[1] - 2}" class="s">tape star</text>']
    o += [f'<text x="20" y="{H - 40}" class="s">Launch: only {p["fill_fraction"]:.0%} full ({p["gas"]["H2"]:.2f} m³ H₂), a limp sack. '
          f'Fill until it lifts a {p["bucket_g"]:.0f} g bucket. It is full at float, and extra gas spills out of the appendix.</text>',
          f'<text x="20" y="{H - 22}" class="s">Seams: impulse sealer in overlapping bites, or a clothes iron on low over baking paper along a straight edge; '
          f'packing tape over every seam.</text>', '</svg>']
    with open(path, "w") as fh:
        fh.write("\n".join(o))


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out = os.path.join(here, "..", "out")
    rows = []
    for film in FILMS:
        for z in TARGETS_KM:
            a = size(film, z)
            rows.append((film, z, plan(film, a) if a else None))
    best_film = next(f for f in FILMS if f["key"] == "ldpe20")
    best = (best_film, DEFAULT_KM, plan(best_film, size(best_film, DEFAULT_KM)))
    write_md(os.path.join(out, "envelope_design.md"), rows, best)
    write_svg(os.path.join(out, "tetroon_pattern.svg"), best[2])
    for film, z, p in rows:
        if p:
            print(f"{film['key']:7s} {z:4.0f} km  a={p['a']:.2f} m  V={p['V']:.2f} m3  env={p['env_g']:.0f} g  "
                  f"one-sheet={p['one_piece']} H2={p['gas']['H2']:.2f} m3 bucket={p['bucket_g']:.0f} g")
        else:
            print(f"{film['key']:7s} {z:4.0f} km  never floats this high")


if __name__ == "__main__":
    main()
