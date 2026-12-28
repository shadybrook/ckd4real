"""A flight plan as a file: the area to be seen, height, speed, take-off and landing. From it the lines are made, the turns, and afterwards what was seen and whether every turn went the right way. Marks: results/mission/PLAN_AND_MARKS.md
The file (JSON): name, takeoff [lat, lon], takeoff_sigma_m, landing [lat, lon], area [[lat, lon], ...], height_m (above the highest ground of the area), speed_mps, side_overlap (0 to 0.8), optional heading_deg (of the lines, east = 0, against the clock), map_id (number of the packed map).
Local metres east and north come from a frame with to_xy(lat, lon) and to_latlon(x, y), as px4/geo.SiteFrame. No step here knows the true position; judge the flown track with seen() and turns_flown()."""
import json
import math
from dataclasses import dataclass

import numpy as np

NEED = ("name", "takeoff", "takeoff_sigma_m", "landing", "area", "height_m", "speed_mps", "side_overlap")
LIMITS = dict(takeoff_sigma_m=(0.5, 5.0), height_m=(30.0, 400.0), speed_mps=(1.0, 20.0), side_overlap=(0.0, 0.8))      # beyond 5 m of start error the filter has not been tested
RIGHT_DEG, EDGE_M = 20.0, 20.0                                                  # a turn counts as flown right within this many degrees; headings are taken from this many metres of way


@dataclass
class Leg:
    kind: str                                                                    # out, line, cross, home
    a: np.ndarray
    b: np.ndarray

    @property
    def length(self):
        return float(np.hypot(*(self.b - self.a)))

    @property
    def heading(self):
        return math.degrees(math.atan2(*(self.b - self.a)[::-1]))


wrap = lambda d: (d + 180.0) % 360.0 - 180.0


def read(path):
    p = json.loads(open(path).read()); check(p); return p


def check(p):
    miss = [k for k in NEED if k not in p]
    if miss:
        raise ValueError("plan refused, missing: " + ", ".join(miss))
    for k, (lo, hi) in LIMITS.items():
        if not (isinstance(p[k], (int, float)) and lo <= p[k] <= hi):
            raise ValueError(f"plan refused, {k} = {p[k]} is not between {lo} and {hi}")
    for q in (p["takeoff"], p["landing"], *p["area"]):
        if len(q) != 2 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in q) or abs(q[0]) > 90 or abs(q[1]) > 180:
            raise ValueError(f"plan refused, {q} is no place")
    if len(p["area"]) < 3:
        raise ValueError("plan refused, the area needs three corners or more")


def on_map(points, size_m, margin_m):
    """Is the whole route, with the search window around it, inside a square map from 0 to size_m? Asked before take-off."""
    q = np.asarray(points, float); return bool((q >= margin_m).all() and (q <= size_m - margin_m).all())


def footprint(cam, height):
    """Ground seen straight down: (across the way, along the way), metres. The long side of the picture lies across."""
    return cam.width / cam.fx * height, cam.height / cam.fy * height


def lines(area, spacing, heading_deg=None):
    """Parallel lines, not more than spacing apart, that cover the area; without a heading along its longest side. Each line is as long as the area is anywhere in its strip."""
    P = np.asarray(area, float)
    if heading_deg is None:
        d = np.roll(P, -1, 0) - P; k = int(np.hypot(*d.T).argmax()); heading_deg = math.degrees(math.atan2(d[k, 1], d[k, 0]))
    c, s = math.cos(math.radians(heading_deg)), math.sin(math.radians(heading_deg)); R = np.array([[c, s], [-s, c]]); Q = P @ R.T; lo, hi = Q[:, 1].min(), Q[:, 1].max(); n = max(1, math.ceil((hi - lo) / spacing - 1e-9)); w = (hi - lo) / n; out = []
    for i in range(n):
        y0, y1 = lo + i * w, lo + (i + 1) * w; xs = [q[0] for q in Q if y0 <= q[1] <= y1]
        for y in np.linspace(y0, y1, 9):
            for a, b in zip(Q, np.roll(Q, -1, 0)):
                if (a[1] - y) * (b[1] - y) <= 0 and a[1] != b[1]:
                    xs.append(a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0]))
        out.append(np.array([[min(xs), y0 + w / 2], [max(xs), y0 + w / 2]]) @ R)
    return out


def legs(p, frame, cam):
    """The whole way: out, line, cross, line, ..., home. Of the four ways through the lines the one with the shortest way out and home is flown."""
    a, z = (np.array(frame.to_xy(*p[k]), float) for k in ("takeoff", "landing")); L = lines([frame.to_xy(*q) for q in p["area"]], footprint(cam, p["height_m"])[0] * (1 - p["side_overlap"]), p.get("heading_deg")); ways = []
    for order in (L, L[::-1]):
        for flip in (0, 1):
            W = [l[::-1] if (i + flip) % 2 else l for i, l in enumerate(order)]; ways.append((np.hypot(*(W[0][0] - a)) + np.hypot(*(z - W[-1][1])), W))
    W = min(ways, key=lambda q: q[0])[1]; out = [Leg("out", a, W[0][0])]
    for i, l in enumerate(W):
        out.append(Leg("line", l[0], l[1])); out.append(Leg("cross", l[1], W[i + 1][0]) if i + 1 < len(W) else Leg("home", l[1], z))
    return [l for l in out if l.length > 0.5]


def turns(L):
    """Commanded turn at the end of every leg but the last, degrees; left is positive."""
    return [wrap(b.heading - a.heading) for a, b in zip(L[:-1], L[1:])]


def turns_flown(L, tracks):
    """tracks: for every leg the way really flown (n x 2). Per corner: commanded, flown, right or not. A leg that was not flown gives None."""
    def heading(q, end):
        q = np.asarray(q, float)
        if len(q) < 2:
            return None
        d = np.hypot(*(q - q[-1 if end else 0]).T); far = np.flatnonzero(d >= EDGE_M)
        if not len(far):
            return None
        u = q[-1] - q[far[-1]] if end else q[far[0]] - q[0]; return math.degrees(math.atan2(u[1], u[0]))
    out = []
    for i, want in enumerate(turns(L)):
        h0, h1 = heading(tracks[i], True), heading(tracks[i + 1], False); got = None if h0 is None or h1 is None else wrap(h1 - h0)
        out.append(dict(corner=i + 1, after=L[i].kind, commanded_deg=round(want, 1), way="left" if want > 0 else "right", flown_deg=None if got is None else round(got, 1), right=None if got is None else abs(wrap(got - want)) <= RIGHT_DEG))
    return out


def off_route(L, i, xy):
    """Distance of places from leg i, metres."""
    a, b = L[i].a, L[i].b; q = np.asarray(xy, float).reshape(-1, 2); u = (b - a) / max(L[i].length, 1e-9); s = np.clip((q - a) @ u, 0, L[i].length); return np.hypot(*(q - a - s[:, None] * u).T)


def seen(area, places, headings_deg, cam, height, cell=5.0):
    """Share of the area that was in at least one picture taken straight down at these places."""
    import cv2
    P = np.asarray(area, float); lo = P.min(0); n = np.ceil((P.max(0) - lo) / cell).astype(int) + 1; inside = np.zeros((n[1], n[0]), np.uint8); hit = inside.copy(); px = lambda q: np.round((np.asarray(q) - lo) / cell * 16).astype(np.int32)
    cv2.fillPoly(inside, [px(P)], 1, shift=4); w, l = footprint(cam, height)
    for q, h in zip(np.asarray(places, float), np.radians(headings_deg)):
        u, v = np.array([math.cos(h), math.sin(h)]) * l / 2, np.array([-math.sin(h), math.cos(h)]) * w / 2; cv2.fillPoly(hit, [px([q + u + v, q + u - v, q - u - v, q - u + v])], 1, shift=4)
    return float((hit & inside).sum() / max(inside.sum(), 1))
