"""Low sun with cast shadows, Veraval only. Wraps realism.flying without changing realism.py: only its step "the ground under another sun" is replaced while a flight runs. Marks: results/weather/PASS_MARKS.md, "low sun".

Standing things come from the camera photo itself: dark structures narrower than 13 m (crowns, hedges) and bright compact spots (roofs), found with the closing and the opening of the picture.
Each gets a height of 3 to 12 m by a fixed seed. Shadow: a point is dark if, looking towards the sun, something reaches above the ray. Tops stay lit. Shadow gets the sky's light only.
The ground's slope is lit by the new sun instead of the photo's own (computed from its date and time). The photo's own shadows cannot be taken out and stay.
Usage: python weather_sun.py check      tests on made-up ground;      python weather_sun.py look VER-1 out.png      pictures of one place"""
import contextlib
import datetime as dt
import math
import sys

import swarm                                                                    # first: one OpenCV thread, work folders
import cv2
import numpy as np

import india
import realism
from world import Layer

SEED, HEIGHTS_M, CELL_M = 20261226, (3.0, 12.0), 6.0                              # one height per cell of 6 m in crowns and hedges, one per roof
WIDE_M, DARK, BRIGHT, ROOF_M2, ROOF_LONG = 13.0, 0.25, 0.5, (20.0, 400.0), 3.0
SLOPE_SMOOTH_M, LAT, LON = 15.0, 20.96, 70.40
_seen = {}


def sun_at(when):
    """Azimuth (clockwise from north) and elevation in degrees at Veraval, to about 0.1 deg. when: UTC."""
    n = (when - dt.datetime(2000, 1, 1, 12)).total_seconds() / 86400; g = math.radians(357.528 + 0.9856003 * n); q = 280.460 + 0.9856474 * n
    lam = math.radians(q + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)); e = math.radians(23.439); ra = math.atan2(math.cos(e) * math.sin(lam), math.cos(lam)); dec = math.asin(math.sin(e) * math.sin(lam))
    h = math.radians((18.697374558 + 24.06570982441908 * n) % 24 * 15 + LON) - ra; f = math.radians(LAT); el = math.asin(math.sin(f) * math.sin(dec) + math.cos(f) * math.cos(dec) * math.cos(h))
    return math.degrees(math.atan2(-math.sin(h), math.tan(dec) * math.cos(f) - math.sin(f) * math.cos(h))) % 360, math.degrees(el)


def setting(k, el):
    """From the flight's number: photo, side of the day (half the flights each, the same at every level), azimuth of that day at this height of the sun."""
    b, p, w = (k // 1000) % 10, (k // 100) % 10, (k // 10) % 10; s = india.SITES["veraval"]; cam = s["pairs"][p][1]; t = dt.datetime.strptime(s["dates"][cam][:15], "%Y%m%d_%H%M%S"); side = "morning" if (b + p + w) % 2 == 0 else "evening"
    day = t.replace(hour=0, minute=0, second=0); S = [sun_at(day + dt.timedelta(minutes=i)) for i in range(0, 15 * 60)]; noon = int(np.argmax([q[1] for q in S])); part = S[:noon] if side == "morning" else S[noon:]
    az = min(part, key=lambda q: abs(q[1] - el))[0]; return dict(photo_sun=sun_at(t), side=side, azimuth_deg=az, elevation_deg=el)


def direct(el):
    """Share of the light on flat ground that comes straight from the sun in clear air: beam times sin(elevation), and a sky that gives a tenth of the beam (Meinel's rule of thumb)."""
    s = math.sin(math.radians(el)); return s / (s + 0.1)


def standing(g, res, rng):
    """Height map (m) of what stands on the ground, and counts."""
    s = cv2.GaussianBlur(g, (0, 0), 1.0 / res); disc = lambda m: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * int(m / 2 / res) + 1,) * 2); up, down = cv2.morphologyEx(s, cv2.MORPH_CLOSE, disc(WIDE_M)), cv2.morphologyEx(s, cv2.MORPH_OPEN, disc(2 * WIDE_M))
    tree = ((up - s) > DARK * up).astype(np.uint8); n, lab, st, _ = cv2.connectedComponentsWithStats(tree); tree = (st[:, 4] * res * res >= 6)[lab] & (lab > 0)
    c = int(math.ceil(max(g.shape) * res / CELL_M)) + 1; cell = rng.uniform(*HEIGHTS_M, (c, c)); i = ((np.arange(g.shape[0]) + 0.5) * res / CELL_M).astype(int); j = ((np.arange(g.shape[1]) + 0.5) * res / CELL_M).astype(int); H = np.where(tree, cell[i][:, j], 0).astype(np.float32)
    hot = ((s - down) > BRIGHT * np.maximum(down, 1e-3)).astype(np.uint8); m, lab, st, _ = cv2.connectedComponentsWithStats(hot); roofs = 0
    for q in range(1, m):
        a = st[q, 4] * res * res
        if ROOF_M2[0] <= a <= ROOF_M2[1]:
            x, y, w, h = st[q, :4]; on = lab[y:y + h, x:x + w] == q; _, (l1, l2), _ = cv2.minAreaRect(np.argwhere(on).astype(np.float32))
            if (max(l1, l2) + 1) / (min(l1, l2) + 1) < ROOF_LONG and on.sum() > 0.5 * (l1 + 1) * (l2 + 1):
                H[y:y + h, x:x + w][on] = rng.uniform(*HEIGHTS_M); roofs += 1
    ha = g.size * res * res / 1e4; return H, dict(crowns_and_hedges_share=float(tree.mean()), roofs_per_ha=roofs / ha)


def lit(H, res, az, el):
    """1 where the sun reaches the surface (top of what stands there), 0 in shadow, edges a little soft. Rows go north, columns east."""
    a, t = math.radians(az), math.tan(math.radians(el)); top = np.zeros_like(H); n = int(math.ceil(float(H.max()) / t / res)) + 1
    for i in range(1, n + 1):
        M = np.float32([[1, 0, i * math.sin(a)], [0, 1, i * math.cos(a)]])         # the value i pixels towards the sun
        np.maximum(top, cv2.warpAffine(H, M, H.shape[::-1], flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP) - i * res * t, out=top)
    return cv2.GaussianBlur((top <= H + 0.1).astype(np.float32), (0, 0), 0.6 / res)


def ground(tex, dem, q, k):
    d = cv2.GaussianBlur(dem.data, (0, 0), SLOPE_SMOOTH_M / dem.res); gy, gx = np.gradient(d, dem.res); nz = 1 / np.sqrt(1 + gx * gx + gy * gy)

    def sunny(az, el):                                                          # beam on the slope against beam on flat ground
        a, e = math.radians(az), math.radians(el); return np.clip((-gx * math.sin(a) * math.cos(e) - gy * math.cos(a) * math.cos(e) + math.sin(e)) * nz, 0, None) / math.sin(e)
    H, info = standing(tex.data, tex.res, np.random.default_rng([SEED, k])); L = lit(H, tex.res, q["azimuth_deg"], q["elevation_deg"]); fit = lambda A: A if A.shape == H.shape else cv2.resize(A.astype(np.float32), H.shape[::-1])
    b, p = direct(q["elevation_deg"]), direct(q["photo_sun"][1]); f = (1 - b + b * fit(sunny(q["azimuth_deg"], q["elevation_deg"])) * L) / (1 - p + p * fit(sunny(*q["photo_sun"])))
    info.update(shadow_share=float(1 - L.mean()), shadow_brightness=1 - b); return Layer((tex.data * np.clip(f, 0.05, 3.0)).astype(np.float32), tex.res), info


@contextlib.contextmanager
def flying(spec, k):
    """realism.flying with no other weather, the ground under a sun spec["sun_deg"] high."""
    q = setting(k, spec["sun_deg"]); old = realism.light

    def light(tex, dem, _spec, _k):
        t, info = ground(tex, dem, q, k); _seen.clear(); _seen.update(q, **info); return t
    realism.light = light
    try:
        with realism.flying({}, k) as log:
            yield log
    finally:
        realism.light = old


def check():
    for d, st in india.SITES["veraval"]["dates"].items():
        print(d, st, "photo's sun: azimuth %.0f, elevation %.0f" % sun_at(dt.datetime.strptime(st[:15], "%Y%m%d_%H%M%S")))
    az, el = sun_at(dt.datetime(2022, 6, 21, 7, 20)); assert 86 < el < 88.5, el                          # midsummer noon: 90 - 20.96 + 23.44 is 87.5
    H = np.zeros((400, 400), np.float32); H[200:206, 200:206] = 10.0
    for az, (dy, dx) in ((180.0, (1, 0)), (90.0, (0, -1))):                                              # sun in the south: shadow to the north (rows up); in the east: to the west
        for el in (45, 15):
            S = lit(H, 0.6, az, el) < 0.5; r, c = np.nonzero(S); far = (r.max() - 205) if dy else (200 - c.min()); print(f"sun {az:.0f} deg, {el} high: shadow {far * 0.6:.1f} m long, expected {10 / math.tan(math.radians(el)):.1f}"); assert abs(far * 0.6 - 10 / math.tan(math.radians(el))) < 0.7 + 0.1 / math.tan(math.radians(el)) and not S[202, 202]
            assert (c.min() >= 199 and c.max() <= 206) if dy else (r.min() >= 199 and r.max() <= 206)
    assert all(abs(setting(200000 + 1000 * b + 100 * p + 10 * w, e)["azimuth_deg"] % 180 - 90) < 90 for b in range(4) for p in range(3) for w in range(4) for e in (45,)); Q = [setting(200000 + 1000 * b + 100 * p + 10 * w, 15) for b in range(4) for p in range(3) for w in range(4)]
    print("sides:", sum(q["side"] == "morning" for q in Q), "morning of", len(Q), "; azimuth at 15 deg", sorted({round(q["azimuth_deg"]) for q in Q})); print("shadow brightness against sunlit:", {e: round(1 - direct(e), 2) for e in (45, 25, 15, 8)})


def look(block, out):
    import sites
    jobs, _ = india.build("veraval", block, 100); P = []
    for j in (jobs[0], jobs[4]):
        s = sites.GauntletSite(j[0]); c = slice(500, 1000); t = s.world_tex; H, info = standing(t.data, t.res, np.random.default_rng([SEED, j[1]])); row = [t.data[c, c], H[c, c] / 12 * t.data.max()]
        for e in (45, 15, 8):
            T, i = ground(t, s.world_dem, setting(j[1], e), j[1]); row.append(T.data[c, c] * t.data.mean() / T.data.mean()); print(j[0], e, {a: (round(b, 2) if isinstance(b, float) else b) for a, b in dict(setting(j[1], e), **i).items()})
        P.append(np.hstack([r[::-1] for r in row]) / t.data.max() * 255)
    cv2.imwrite(out, np.clip(np.vstack(P), 0, 255).astype(np.uint8))


if __name__ == "__main__":
    check() if sys.argv[1] == "check" else look(*sys.argv[2:4])
