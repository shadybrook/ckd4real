"""Geometry helpers: a coarse India outline, distances, sun elevation, and the
LoRa link budget that sets coverage radius.

The outline is a hand-simplified ~70-vertex polygon used ONLY to count which
0.5 deg cells are "India" for coverage statistics (area check below: within a
few % of 3.29 M km^2). It is not a boundary map. Any map you publish must use
the Survey of India outline.
"""
from __future__ import annotations

import math

import numpy as np

R_E = 6371e3

# (lon, lat), clockwise from Kutch. Coarse: +-30 km at best.
INDIA = [
    (68.2, 23.7), (68.8, 24.3), (70.0, 24.4), (71.0, 24.6), (70.6, 25.7), (70.1, 26.6),
    (69.6, 27.2), (70.6, 28.0), (71.9, 27.9), (72.9, 29.0), (73.6, 29.9), (74.5, 30.9),
    (74.6, 32.0), (74.7, 32.5), (74.0, 33.2), (73.8, 34.4), (74.3, 35.3), (74.8, 36.1),
    (76.0, 36.7), (77.8, 35.5), (79.4, 35.4), (80.2, 34.8), (79.3, 33.2), (78.7, 32.3),
    (78.8, 31.3), (79.6, 30.9), (80.2, 30.3), (81.0, 30.0), (80.3, 29.0), (80.1, 28.8),
    (81.3, 28.1), (83.0, 27.4), (84.6, 27.3), (85.4, 26.7), (87.0, 26.4), (88.1, 26.5),
    (88.2, 27.9), (88.9, 27.3), (89.1, 26.8), (90.5, 26.8), (92.0, 26.8), (92.0, 27.8),
    (93.5, 28.6), (94.5, 29.2), (96.1, 29.4), (97.3, 28.2), (96.5, 27.2), (95.2, 26.6),
    (94.6, 25.2), (94.2, 23.8), (93.4, 23.6), (93.2, 22.2), (92.6, 21.9), (92.3, 23.7),
    (91.6, 23.3), (91.2, 23.5), (91.6, 24.1), (92.2, 24.6), (91.8, 25.2), (90.0, 25.2),
    (89.8, 25.9), (88.5, 26.4), (88.1, 25.5), (88.3, 24.8), (88.7, 24.3), (88.9, 23.2),
    (89.1, 22.0), (88.0, 21.6), (87.0, 21.4), (86.6, 20.4), (85.0, 19.4), (84.1, 18.3),
    (82.3, 16.6), (81.2, 15.8), (80.2, 15.3), (80.3, 13.3), (79.9, 11.5), (79.9, 10.3),
    (78.3, 8.9), (77.5, 8.1), (76.6, 8.9), (75.8, 11.3), (74.8, 12.9), (74.1, 15.0),
    (73.4, 16.9), (72.8, 19.0), (72.8, 20.8), (72.6, 21.4), (72.2, 21.2), (70.9, 20.7),
    (69.0, 22.3), (68.4, 23.5),
]
MUMBAI = (19.10, 72.88)  # lat, lon (launch site)


def point_in_poly(lon, lat, poly=INDIA):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def india_cells(step=0.5):
    """Centres (lat, lon) and areas [km^2] of grid cells inside the outline."""
    cells, areas = [], []
    for la in np.arange(6.0 + step / 2, 37.5, step):
        for lo in np.arange(68.0 + step / 2, 98.0, step):
            if point_in_poly(lo, la):
                cells.append((la, lo))
                areas.append((step * 111.2) ** 2 * math.cos(math.radians(la)))
    return np.array(cells), np.array(areas)


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R_E * np.arcsin(np.sqrt(np.minimum(a, 1.0)))


def sun_elevation(t_unix, lat, lon):
    """Approximate solar elevation [deg] (NOAA low-precision formulae)."""
    d = t_unix / 86400.0 - 10957.5  # days since J2000.0
    g = math.radians((357.529 + 0.98560028 * d) % 360)
    q = (280.459 + 0.98564736 * d) % 360
    L = math.radians((q + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)) % 360)
    e = math.radians(23.439 - 0.00000036 * d)
    dec = math.asin(math.sin(e) * math.sin(L))
    ra = math.atan2(math.cos(e) * math.sin(L), math.cos(L))
    gmst = (18.697374558 + 24.06570982441908 * d) % 24
    ha = math.radians(gmst * 15 + lon) - ra
    la = math.radians(lat)
    s = math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha)
    return math.degrees(math.asin(max(-1, min(1, s))))


# ---------------------------------------------------------------- geofence
# Segments of INDIA that are land borders (Pakistan, China, Nepal, Bhutan,
# Myanmar, Bangladesh): vertices 0..66 plus the closing Sir Creek segment.
# The rest (66..91) is coastline.
_COAST_START = INDIA.index((89.1, 22.0))
_SEG = np.array([(INDIA[i], INDIA[(i + 1) % len(INDIA)]) for i in range(len(INDIA))], float)
_IS_BORDER = np.array([i < _COAST_START or i == len(INDIA) - 1 for i in range(len(INDIA))])


def _seg_dist_m(lat, lon, segs):
    """Distance [m] from a point to each segment (local equirectangular)."""
    kx = 111195.0 * math.cos(math.radians(lat))
    ky = 111195.0
    a = (segs[:, 0, :] - (lon, lat)) * (kx, ky)
    b = (segs[:, 1, :] - (lon, lat)) * (kx, ky)
    ab = b - a
    tt = np.clip(-(a * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0.0, 1.0)
    c = a + ab * tt[:, None]
    return np.sqrt((c * c).sum(1))


def border_distance(lat, lon):
    """(distance to nearest land border [m], distance to nearest coast [m])."""
    d = _seg_dist_m(lat, lon, _SEG)
    return float(d[_IS_BORDER].min()), float(d[~_IS_BORDER].min())


def geofence_violation(lat, lon, border_m=150e3, offshore_m=250e3):
    """Cut-down rule flown by the payload: terminate within `border_m` of a land
    border (either side), or more than `offshore_m` out to sea, or anywhere
    outside India that is not open sea near the coast. Returns a reason or ''."""
    db, dc = border_distance(lat, lon)
    if db < border_m:
        return "geofence_border"
    if not point_in_poly(lon, lat):
        if dc > offshore_m or db < dc:
            return "geofence_sea" if dc > offshore_m else "geofence_border"
    return ""


# ---------------------------------------------------------------- link budget
F_MHZ = 866.0


def fspl_db(d_m, f_mhz=F_MHZ):
    return 20 * math.log10(d_m / 1000) + 20 * math.log10(f_mhz) + 32.44


# SX1262 datasheet sensitivity at BW 125 kHz (dBm)
SX1262_SENS = {7: -124.0, 8: -127.0, 9: -130.0, 10: -133.0, 11: -135.5, 12: -137.0}
# LoRa time on air for a 32-byte payload at 125 kHz, CR4/5, explicit header (s)


def lora_toa(sf, payload=32, bw=125e3, cr=1, preamble=8):
    tsym = (2 ** sf) / bw
    de = 1 if (sf >= 11 and bw <= 125e3) else 0
    n = 8 + max(math.ceil((8 * payload - 4 * sf + 28 + 16) / (4 * (sf - 2 * de))) * (cr + 4), 0)
    return (preamble + 4.25) * tsym + n * tsym


def ground_range_for_elevation(h_m, elev_deg):
    """Ground (great-circle) distance at which a balloon at height h is seen at
    elevation elev from a ground node (spherical Earth, 4/3 refraction ignored)."""
    e = math.radians(elev_deg)
    # central angle: psi = acos(R cos e / (R + h)) - e
    psi = math.acos(R_E * math.cos(e) / (R_E + h_m)) - e
    return R_E * psi


def slant_range(h_m, ground_m):
    psi = ground_m / R_E
    return math.sqrt(R_E ** 2 + (R_E + h_m) ** 2 - 2 * R_E * (R_E + h_m) * math.cos(psi))


def horizon_balloon_to_balloon(h_m):
    """Max line-of-sight between two balloons at height h, grazing the Earth
    with 5 km (or h/2 if lower) of clearance above the surface (terrain, cloud)."""
    clear = min(5e3, 0.5 * h_m)
    return 2 * math.sqrt((R_E + h_m) ** 2 - (R_E + clear) ** 2)


def link_margin(d_m, sf, tx_dbm=22, g_tx=2.15, g_rx=2.15, losses=6.0):
    """Margin [dB] over SX1262 sensitivity. losses = cable+connector+polarisation
    mismatch + body/fading allowance."""
    rx = tx_dbm + g_tx + g_rx - fspl_db(d_m) - losses
    return rx - SX1262_SENS[sf]


def coverage_radius(h_m, sf=10, elev_min=3.0, margin_min=10.0, **kw):
    """Ground radius served by one balloon: the smaller of the elevation-mask
    radius and the link-budget radius."""
    r_geo = ground_range_for_elevation(h_m, elev_min)
    lo, hi = 1e3, r_geo
    if link_margin(slant_range(h_m, hi), sf, **kw) >= margin_min:
        return r_geo
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if link_margin(slant_range(h_m, mid), sf, **kw) >= margin_min:
            lo = mid
        else:
            hi = mid
    return lo


def b2b_range(h_m, sf=10, margin_min=6.0):
    """Balloon-to-balloon range: line of sight, capped by the link budget
    (3 dB losses, two 2.15 dBi dipoles)."""
    los = horizon_balloon_to_balloon(h_m)
    if link_margin(los, sf, losses=3.0) >= margin_min:
        return los
    lo, hi = 1e3, los
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if link_margin(mid, sf, losses=3.0) >= margin_min else (lo, mid)
    return lo


def link_table(heights=(10e3, 12e3, 16e3, 20e3)):
    rows = []
    for h in heights:
        for sf in (7, 9, 10, 12):
            r_cov = coverage_radius(h, sf)
            bb = horizon_balloon_to_balloon(h)
            rows.append(dict(h_km=h / 1e3, sf=sf,
                             r_ground_elev0_km=ground_range_for_elevation(h, 0) / 1e3,
                             r_cov_km=r_cov / 1e3,
                             bb_los_km=bb / 1e3, bb_range_km=b2b_range(h, sf) / 1e3,
                             bb_margin_db=link_margin(bb, sf, losses=3.0),
                             toa_ms=lora_toa(sf) * 1e3))
    return rows


if __name__ == "__main__":
    cells, areas = india_cells()
    print(f"India outline area: {areas.sum() / 1e6:.2f} M km^2 (official 3.287), cells={len(cells)}")
    print("h_km sf  r(elev0) r_cov  b2b_LOS  b2b_margin@LOS b2b_range  ToA32B")
    for r in link_table():
        print(f"{r['h_km']:4.0f} {r['sf']:2d} {r['r_ground_elev0_km']:7.0f} {r['r_cov_km']:6.0f} "
              f"{r['bb_los_km']:8.0f} {r['bb_margin_db']:9.1f}dB {r['bb_range_km']:8.0f} {r['toa_ms']:6.0f}ms")
