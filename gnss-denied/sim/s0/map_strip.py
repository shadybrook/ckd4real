"""The Sentinel-2 map check for a photo that covers no square but a strip (Phayeng). As map_local.standing: the correlation surfaces of all scenes together, how far their peak stands out, how many scenes name the same place by themselves;
here only the ground the photo covers counts, and the photo is moved as a whole. Marks: results/india_sets/PHAYENG_STRAIGHT_MARKS.md. It never fetches (data/fetch_sentinel_phayeng.py does).
Offsets: where the photo says a thing is, minus where Sentinel-2 says it is, metres east and north. "Contains modified Copernicus Sentinel data."
Usage: python map_strip.py practice      Veraval's photos cut to the shape of Phayeng's coverage; no picture of Phayeng is opened, only its outline"""
import functools
import math
from multiprocessing import Pool

import cv2
import numpy as np

import india_sentinel as I
import map_local as M

I.Cog.tile = functools.lru_cache(64)(I.Cog.tile)                               # unpacked once, not at every window
PX, SPARE = I.PX, I.SPARE; OUT_SD, SECOND, AGREE = 7.0, 0.60, 3                  # M.standing's limits; checked for this shape by practice()


def coarse(photo, mask, res):
    """Photo and mask (res metres a pixel) on Sentinel's pixel size: mean of the covered ground, slow brightness taken off with covered ground only; mask where at least 90 % is covered."""
    k = round(PX / res); assert abs(k * res - PX) < 1e-9; h, w = (s // k for s in photo.shape); f = lambda a: cv2.resize(a[:h * k, :w * k].astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)
    m = f(mask.astype(np.float32)); p = f(photo * mask) / np.maximum(m, 1e-6); ok = m >= 0.9; g = ok.astype(np.float32); b = cv2.GaussianBlur(p * g, (0, 0), I.BLUR) / np.maximum(cv2.GaussianBlur(g, (0, 0), I.BLUR), 1e-6); return np.where(ok, p - b, 0.0).astype(np.float32), ok


def surface(p, ok, corner, cog):
    """One scene's correlation over 100 m each way, covered ground only: (surface, place of zero shift x, y), or None where the scene has no data."""
    u, v = (corner[0] - cog.x0) / PX, (cog.y0 - corner[1]) / PX; c, r = math.floor(u) - SPARE, math.floor(v) - SPARE; h, w = p.shape; n = max(h, w) + 2 * SPARE + 1; W = cog.window(c, r, n)[:h + 2 * SPARE + 1, :w + 2 * SPARE + 1]
    if (W == 0).mean() > 0.01:
        return None
    W = I.flat(W); g = ok.astype(np.float32); q = np.where(ok, p - p[ok].mean(), 0.0).astype(np.float32); cc = lambda a, b: cv2.matchTemplate(a, b, cv2.TM_CCORR).astype(np.float64); s1, s2, k = cc(W, g), cc(W * W, g), float(ok.sum())
    return cc(W, q) / (np.sqrt(np.maximum(s2 - s1 ** 2 / k, 1e-9)) * math.sqrt(float((q ** 2).sum()))), u - c, v - r


def answer(p, ok, corner, cogs, strict=True):
    """dict(east, north, scenes, of, out, second, peak, each: every scene's own answer) or None. strict: only an answer that meets the three limits."""
    H = [h for h in (surface(p, ok, corner, c) for c in cogs) if h]
    if len(H) < 2:
        return None
    m = np.mean([h[0] for h in H], 0); t = M.top(m)
    if t is None:
        return None
    Y, X = np.mgrid[0:m.shape[0], 0:m.shape[1]]; far = np.hypot(X - t[0], Y - t[1]) >= 4; best = float(m.max()); own = [M.top(h[0]) for h in H]; q = [k for k in own if k and math.hypot(k[0] - t[0], k[1] - t[1]) <= 1.0]
    if not q:
        return None
    x, y = np.median(np.array(q), 0); put = lambda a, b: (float((H[0][1] - a) * PX), float(-(H[0][2] - b) * PX)); e, n = put(x, y)
    r = dict(east=e, north=n, scenes=len(q), of=len(H), out=float((best - m[far].mean()) / m[far].std()), second=float(m[far].max() / best), peak=best, each=[put(*k) if k else None for k in own])
    return r if not strict or (r["out"] >= OUT_SD and r["second"] <= SECOND and r["scenes"] >= AGREE) else None


def phase(p, ok, corner, cogs):
    """A second way to measure, sharing only the pictures: phase correlation of the whitened spectra, summed over the scenes. (east, north) or None."""
    acc = None; h, w = p.shape; N = (cv2.getOptimalDFTSize(h + 2 * SPARE + 1), cv2.getOptimalDFTSize(w + 2 * SPARE + 1)); P = np.fft.rfft2(np.where(ok, p - p[ok].mean(), 0.0), N)
    for cog in cogs:
        u, v = (corner[0] - cog.x0) / PX, (cog.y0 - corner[1]) / PX; c, r = math.floor(u) - SPARE, math.floor(v) - SPARE; W = cog.window(c, r, max(h, w) + 2 * SPARE + 1)[:h + 2 * SPARE + 1, :w + 2 * SPARE + 1]
        if (W == 0).mean() > 0.01:
            continue
        W = I.flat(W); g = cv2.dilate(ok.astype(np.uint8), np.ones((2 * SPARE + 1,) * 2, np.uint8), borderType=cv2.BORDER_CONSTANT); B = np.zeros_like(W); B[SPARE:SPARE + h, SPARE:SPARE + w] = g; Q = np.fft.rfft2(np.where(B > 0, W - W[B > 0].mean(), 0.0), N); X = Q * np.conj(P); X /= np.abs(X) + 1e-9
        fy, fx = np.fft.fftfreq(N[0])[:, None], np.fft.rfftfreq(N[1])[None]; X = X * np.exp(-((np.hypot(fx, fy) / 0.18) ** 2)); s = np.fft.irfft2(X, N)[:2 * SPARE + 2, :2 * SPARE + 2]; acc = s if acc is None else acc + s; at = (u - c, v - r)
    t = M.top(acc) if acc is not None else None; return None if t is None else (float((at[0] - t[0]) * PX), float(-(at[1] - t[1]) * PX))


def outlines():
    """Phayeng's coverage at 2 m a pixel, one mask per date: shape only."""
    z = np.load("/home/user/india/phayeng/masks.npz"); return {k: z[k] for k in ("feb07", "mar05", "mar26")}, float(z["r"])


def parts(mask, res):
    """The covered ground as a whole, and its northern and southern half (equal ground)."""
    if mask.shape[1] > mask.shape[0]:
        return {k: v.T for k, v in parts(mask.T, res).items()}
    r = np.cumsum(mask.sum(1)); mid = int(np.searchsorted(r, r[-1] / 2)); a, b = mask.copy(), mask.copy(); a[mid:] = False; b[:mid] = False; return dict(whole=mask, north=a, south=b)


def place(i):
    """One draw of practice(): the outline laid on a Veraval photo, in its place and beside it."""
    C, F, Z, r, S = _P; rng = np.random.default_rng([20261228, i]); out = []
    s = S[i % len(S)]; g, c = F[s]; k = list(Z)[i // len(S) % 3]; z = Z[k]; q = np.argwhere(z); z = z[q[:, 0].min():q[:, 0].max() + 1, q[:, 1].min():q[:, 1].max() + 1]
    if (z.shape[0] > z.shape[1]) != (g.shape[0] > g.shape[1]):
        z = z.T                                                              # Veraval's photos are long the other way
    z = z[:g.shape[0] - 41, :g.shape[1] - 41]
    y, x = int(rng.integers(20, g.shape[0] - z.shape[0] - 19)), int(rng.integers(20, g.shape[1] - z.shape[1] - 19)); cogs = [C[j] for j in rng.permutation(len(C))[:6]]; a, d = rng.uniform(0, 2 * math.pi), rng.uniform(300, 1500)
    for name, w in parts(z, r).items():
        p, ok = coarse(g[y:y + z.shape[0], x:x + z.shape[1]], w, r); at = (c[0] + x * r, c[1] - y * r); t = answer(p, ok, at, cogs, False); f = phase(p, ok, at, cogs)
        try:
            u = answer(p, ok, (at[0] + d * math.sin(a), at[1] + d * math.cos(a)), cogs, False)
        except RuntimeError:
            u = "no picture"
        out.append((name, (s, k, t, f, u)))
    return out


def practice():
    I.get = M.no_net; C = [I.Cog("cogs/" + d.name) for d in sorted(I.KEEP.iterdir())]; Z, r = outlines(); assert r == 2.0, r; S = I.sets.CORRIDOR[5]; rows = {}
    F = {s: M.corridor(s) for s in S}; F = {s: (cv2.resize(g, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA), c) for s, (g, c) in F.items()}
    print(f"{len(C)} scenes at Veraval, 6 drawn each time, photos of {next(iter(F.values()))[0].shape} pixels of 2 m; covered ground, km2: " + ", ".join(f"{k} {v.sum() * 4e-6:.2f}" for k, v in Z.items()))
    global _P
    _P = C, F, Z, r, S
    with Pool(4) as pool:
        for one in pool.imap_unordered(place, range(240), chunksize=5):
            for name, q in one:
                rows.setdefault(name, []).append(q)
    for name, R in rows.items():
        good = [q[2] for q in R if q[2]]; wrong = [q[4] for q in R if isinstance(q[4], dict)]; far = [math.hypot(q[2]["east"] - q[3][0], q[2]["north"] - q[3][1]) if q[2] and q[3] else math.inf for q in R]; ans = lambda t: t["out"] >= OUT_SD and t["second"] <= SECOND and t["scenes"] >= AGREE
        print(f"{name}: {len(R)} in place: answered {sum(map(ans, good))}; stands out min {min(t['out'] for t in good):.1f}, 5 % {np.percentile([t['out'] for t in good], 5):.1f}, second peak 95 % {np.percentile([t['second'] for t in good], 95):.2f}, scenes agreeing 5 % {np.percentile([t['scenes'] for t in good], 5):.0f} | beside: {len(wrong)}, answered {sum(map(ans, wrong))}, out max {max(t['out'] for t in wrong):.1f}")
        print(f"    second way against the first: median {np.median(far):.2f} m, 95 % {np.percentile(far, 95, method='higher'):.2f} m")
        for s in S:                                                              # one photo's offsets over all places: they should be nearly one number
            e = np.array([(q[2]["east"], q[2]["north"]) for q in R if q[0] == s and q[2] and ans(q[2])]); m = np.median(e, 0); print(f"    {s[:8]}: offset {m[0]:+.1f} / {m[1]:+.1f}, places differ from it by median {np.median(np.hypot(*(e - m).T)):.2f}, 95 % {np.percentile(np.hypot(*(e - m).T), 95):.2f} m ({len(e)})")


if __name__ == "__main__":
    practice()
