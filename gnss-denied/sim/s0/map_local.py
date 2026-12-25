"""Is every part of a map photo in the right place, and can it be put right? The Sentinel-2 check of india_sentinel.py window by window, a smooth surface through the answers, and the photo straightened by it.
Marks: results/india_sets/LOCAL_MARKS.md. Only pictures that are already here; it never fetches.
Offsets as in india_sentinel.py: where the photo says a thing is, minus where Sentinel-2 says it is, metres east and north.
"Contains modified Copernicus Sentinel data 2022." Pictures: Satellogic EarthView, CC BY 4.0.
Usage: python map_local.py test [standing] > ../../results/india_sets/local.md"""
import math
import sys

import cv2
import numpy as np

import india_sentinel as I

sets = I.sets; WIN, STEP = 1024, 512                                             # metres = pixels
RULE, OUT_SD, SECOND, AGREE = "peak", 7.0, 0.60, 3                               # "peak": india_sentinel.offset, 0.45 in two scenes; "standing": see standing(), limits chosen on Veraval (true places 13.5 and more, wrong ones 4.9 at most)
FAULT_M = 5.0                                                                    # a window this far from the surface is a local fault


def no_net(*a):
    raise RuntimeError("this would be a new download")


def corridor(scene):
    z, e, n, nx, ny, S = sets.CORRIDOR; T = I.T; out = np.zeros((ny * T, nx * T), np.float32)
    for i in range(nx):
        for j in range(ny):
            q = sets.ev(z, e + T * i, n + T * j, scene)[1]; im = cv2.imread(str(q), cv2.IMREAD_UNCHANGED); assert im is not None, q; g = im[..., 1]; hole = (im[..., :3] == 0).any(-1)
            out[(ny - 1 - j) * T:(ny - j) * T, i * T:(i + 1) * T] = cv2.inpaint(g.copy(), hole.astype(np.uint8), 3, cv2.INPAINT_NS) if hole.any() else g
    return out, (e, n + (ny - 1) * T)                                            # tile names give the upper left corner


def spots(shape):
    return [(x, y) for y in range(0, shape[0] - WIN + 1, STEP) for x in range(0, shape[1] - WIN + 1, STEP)]


def local(photo, corner, cogs, at=None):
    """Sentinel's answer per window: rows (x, y of the window's middle in pixels, east, north, scenes); windows without an answer are left out."""
    out = []
    for x, y in at or spots(photo.shape):
        k = answer(photo[y:y + WIN, x:x + WIN], (corner[0] + x, corner[1] - y), cogs)
        if k:
            out.append((x + WIN / 2, y + WIN / 2, k["east"], k["north"], k["scenes"]))
    return np.array(out).reshape(-1, 5)


def heap(photo, corner, cog):
    """One scene's correlation surface over 100 m each way (as india_sentinel.against, but the whole of it), or None where the scene is empty. Returns (surface, place of zero shift in it, x, y)."""
    n = min(photo.shape) // I.PX; p = cv2.resize(photo[:n * I.PX, :n * I.PX], (n, n), interpolation=cv2.INTER_AREA); u, v = (corner[0] - cog.x0) / I.PX, (cog.y0 - corner[1]) / I.PX; c, r = math.floor(u) - I.SPARE, math.floor(v) - I.SPARE; w = cog.window(c, r, n + 2 * I.SPARE + 1)
    return None if (w == 0).mean() > 0.01 else (cv2.matchTemplate(I.flat(w), I.flat(p), cv2.TM_CCOEFF_NORMED), u - c, v - r)


def top(m):
    """Highest point of a surface, to a fraction of a pixel; None on the edge."""
    y, x = np.unravel_index(int(np.argmax(m)), m.shape)
    if not (0 < y < m.shape[0] - 1 and 0 < x < m.shape[1] - 1):
        return None
    sub = lambda a, b, d: 0.5 * (a - d) / (a - 2 * b + d); return x + sub(m[y, x - 1], m[y, x], m[y, x + 1]), y + sub(m[y - 1, x], m[y, x], m[y + 1, x])


def standing(photo, corner, cogs):
    """Second try of the check (results/india_sets/PHALODI_MARKS.md): not how high one scene's peak is, but how far the peak of all scenes together stands out, and how many scenes name the same place by themselves.
    dict(east, north, scenes, out: peak over the rest of the surface in its standard deviations, second: next peak 40 m or more away over the peak) or None."""
    H = [h for h in (heap(photo, corner, c) for c in cogs) if h]
    if len(H) < 2:
        return None
    m = np.mean([h[0] for h in H], 0); t = top(m)
    if t is None:
        return None
    Y, X = np.mgrid[0:m.shape[0], 0:m.shape[1]]; far = np.hypot(X - t[0], Y - t[1]) >= 4; best = float(m.max()); q = [k for k in (top(h[0]) for h in H) if k and math.hypot(k[0] - t[0], k[1] - t[1]) <= 1.0]
    if not q:
        return None
    x, y = np.median(np.array(q), 0); return dict(east=float((H[0][1] - x) * I.PX), north=float(-(H[0][2] - y) * I.PX), scenes=len(q), of=len(H), out=float((best - m[far].mean()) / m[far].std()), second=float(m[far].max() / best), peak=best)


def answer(photo, corner, cogs):
    if RULE == "peak":
        return I.offset(photo, corner, cogs)
    k = standing(photo, corner, cogs); return k if k and k["out"] >= OUT_SD and k["second"] <= SECOND and k["scenes"] >= AGREE else None


class Surface:
    """Offset over the photo: a tilted plane per direction (a constant if there are fewer than 12 windows), fitted so that single bad windows have little say."""

    def __init__(self, r):
        self.plane = len(r) >= 12; self.c = r[:, :2].mean(0); A, w = self.basis(r[:, 0], r[:, 1]), np.ones(len(r))
        for _ in range(20):
            self.k = np.linalg.lstsq(A * w[:, None], r[:, 2:4] * w[:, None], rcond=None)[0]; d = np.hypot(*(r[:, 2:4] - A @ self.k).T); w = np.sqrt(1 / np.maximum(1.0, d / 1.0))
        self.rest = d

    def basis(self, x, y):
        one = np.ones_like(np.asarray(x, float)); return np.stack([one, (x - self.c[0]) / 1000, (y - self.c[1]) / 1000], -1) if self.plane else one[..., None]

    def __call__(self, x, y):
        v = self.basis(np.asarray(x, float), np.asarray(y, float)) @ self.k; return v[..., 0], v[..., 1]


def straight(photo, f):
    """The photo with every place put where the surface says it belongs."""
    V, U = np.mgrid[0:photo.shape[0], 0:photo.shape[1]].astype(np.float32); e, n = f(U, V); return cv2.remap(photo, U + e.astype(np.float32), V - n.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def direct(a, b, x, y):
    """Photo a against photo b in the 1 km window at x, y: a's places minus b's, metres east and north, or None."""
    import certify_maps as cm
    from india_maps import window
    k = [q for q in cm.register(window(a, x, y), window(b, x, y)) if q["counted"]]; return (I.SIGN * float(np.median([q["east_m"] for q in k])), I.SIGN * float(np.median([q["north_m"] for q in k])), len(k)) if len(k) >= cm.MIN_TILES else None


def bulge(photo, x, y, e, n):
    """Places within 500 m of x, y moved by (e, n) metres, fading to nothing at 1000 m."""
    V, U = np.mgrid[0:photo.shape[0], 0:photo.shape[1]].astype(np.float32); w = np.clip((1000 - np.hypot(U - x, V - y)) / 500, 0, 1); w = w * w * (3 - 2 * w)
    return cv2.remap(photo, U - w * e, V + w * n, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


grey = lambda g: np.clip(g / np.percentile(g, 99.5) * 255, 0, 255).astype(np.float32)


def test():
    I.get = no_net; C = [I.Cog("cogs/" + d.name) for d in sorted(I.KEEP.iterdir())]; S = sets.CORRIDOR[5]; print(f"# The map check part by part, Veraval\n\n{len(C)} Sentinel-2 scenes, October and November 2022. Windows of {WIN} m every {STEP} m.\n")
    P, R, F = {}, {}, {}
    for s in S:
        g, c = corridor(s); P[s], R[s] = g, local(g, c, C); F[s] = Surface(R[s])
        k = F[s].k; print(f"- Corridor, {s}: {len(R[s])} of {len(spots(g.shape))} windows answered; offset in the middle {k[0, 0]:+.1f} / {k[0, 1]:+.1f} m, change per km to the south {k[2, 0]:+.2f} / {k[2, 1]:+.2f} m, to the east {k[1, 0]:+.2f} / {k[1, 1]:+.2f} m; from the surface: median {np.median(F[s].rest):.2f}, 95 % {np.percentile(F[s].rest, 95):.2f}, largest {F[s].rest.max():.2f} m; over {FAULT_M:.0f} m: {(F[s].rest > FAULT_M).sum()}")
    a, b = S; ga, gb = grey(P[a]), grey(P[b]); sa, sb = straight(ga, F[a]), straight(gb, F[b]); la, lb = ({(r[0], r[1]): r for r in R[s]} for s in S); d1, before, after, table = [], [], [], []
    for x, y in spots(ga.shape):
        m = (x + WIN / 2, y + WIN / 2); d = direct(ga, gb, x + 12, y + 12)
        if d is None:
            continue
        before.append(math.hypot(*d[:2])); t = direct(sa, sb, x + 12, y + 12); after.append(math.hypot(*t[:2]) if t else math.nan); e = math.nan
        if m in la and m in lb:
            e = math.hypot(la[m][2] - lb[m][2] - d[0], la[m][3] - lb[m][3] - d[1]); d1.append(e)
        table.append((m, d, t, e))
    d1, before, after = map(np.array, (d1, before, after)); q = lambda v: f"median {np.nanmedian(v):.2f}, 95 % {np.nanpercentile(v, 95):.2f}, largest {np.nanmax(v):.2f} m"
    print(f"\n| # | Measure | Mark | Result |\n|---|---|---|---|\n| M1 | {len(d1)} corridor windows: two Sentinel answers against the direct comparison | 95 % within 3 m | {100 * (d1 <= 3).mean():.1f} % within 3 m; {q(d1)} |")
    print(f"| M2 | {len(after)} windows, photo against photo after straightening each by its own surface | 95 % within 3 m, none over 4 m | {100 * (after <= 3).mean():.1f} % within 3 m, {(~(after <= 4)).sum()} over 4 m or lost; {q(after)}. Before: {100 * (before <= 3).mean():.1f} %, {(before > 4).sum()} over 4 m; {q(before)} |")
    rng = np.random.default_rng(20261226); found, miss = 0, []; g, c = corridor(a); n = 100
    for _ in range(n):
        x, y, z, u = rng.uniform(512, g.shape[1] - 512), rng.uniform(1000, g.shape[0] - 1000), rng.uniform(0, 2 * math.pi), rng.uniform(12, 20); top, end = int(max(0, y - 2048)), int(min(g.shape[0], y + 2048)); part = bulge(g[top:end], x, y - top, u * math.sin(z), u * math.cos(z))
        at = [(i, j) for i, j in spots(g.shape) if j >= top and j + WIN <= end and math.hypot(i + WIN / 2 - x, j + WIN / 2 - y) < 1500]; new = local(part, (c[0], c[1] - top), C, [(i, j - top) for i, j in at]); new[:, 1] += top; keys = {(r[0], r[1]) for r in new}
        r = np.array([k for k in R[a] if (k[0], k[1]) not in {(i + WIN / 2, j + WIN / 2) for i, j in at}] + list(new)); f = Surface(r); near = np.hypot(r[:, 0] - x, r[:, 1] - y) < 1000; lost = [p for p in at if (p[0] + WIN / 2, p[1] + WIN / 2) not in keys and (p[0] + WIN / 2, p[1] + WIN / 2) in la]
        hit = bool((f.rest[near] > FAULT_M).any()); found += hit; miss += [] if hit else [(round(x), round(y), round(u, 1), len(lost))]
    print(f"| M3 | {n} local faults put in, 12 to 20 m over a spot of 500 m radius, found | at least 95 % | {100 * found / n:.0f} % |")
    wrong, all_ = sum(int((F[s].rest > FAULT_M).sum()) for s in S), sum(len(R[s]) for s in S); rows = []
    for name in list(I.OLD) + ["VER-5", "VER-6", "VER-7", "VER-8"]:
        for s in sets.VER:
            g, c = I.green(name, s); r = local(g, c, C); w = I.offset(g, c, C)
            if len(r) and w:
                e = np.hypot(r[:, 2] - w["east"], r[:, 3] - w["north"]); wrong += int((e > FAULT_M).sum()); all_ += len(r); rows.append((name, s, len(r), e.max()))
    print(f"| M4 | windows of all photos as they are, called a local fault | at most 1 % | {wrong} of {all_} ({100 * wrong / all_:.1f} %) |")
    print("\nNot found in M3 (x, y, size, windows that lost their answer):", miss or "none", "\n\nBlocks, largest difference of a window from the whole block:", ", ".join(f"{n} {s[4:]} {e:.1f}" for n, s, _, e in rows))
    print("\n| Middle of the window, km from the north end | side | Before, east / north | After | Two Sentinel answers off by |\n|---|---|---|---|---|")
    for m, d, t, e in table[::4]:
        print(f"| {m[1] / 1000:.1f} | {'west' if m[0] < 768 else 'east'} | {d[0]:+.1f} / {d[1]:+.1f} | " + (f"{t[0]:+.1f} / {t[1]:+.1f}" if t else "-") + f" | {e:.1f} |")


if __name__ == "__main__":
    RULE = "standing" if "standing" in sys.argv else RULE; test()
