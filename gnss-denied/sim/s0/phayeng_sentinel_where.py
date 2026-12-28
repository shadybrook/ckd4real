"""Looked at after judging: where along the strip do the drone photos differ, directly and by Sentinel-2? Numbers only."""
import math
import sys

sys.path[:0] = [str(__import__('pathlib').Path(__file__).resolve().parent)]
import cv2
import numpy as np
import phayeng_sentinel as Q
import map_strip as S

C = Q.cogs(); F = {k: Q.photo(k) for k in Q.FILES}
hp = lambda a: a - cv2.GaussianBlur(a, (0, 0), 12)
B = [F[k][3].box() for k in ('feb07', 'mar05')]
w, s, e, n = math.floor(max(b[0] for b in B)), max(b[1] for b in B), min(b[2] for b in B), math.ceil(min(b[3] for b in B)); m = int(max(e - w, n - s))
G = {k: F[k][3].on(w, n, 1.0, m) for k in F}
print('grid from', w, n, 'size', m, flush=True)


def direct(a, b, step=125, t=250, s=20):
    X, Y = (hp(cv2.GaussianBlur(G[k][0], (0, 0), 1.0)) for k in (a, b)); ok = (G[a][1] & G[b][1]).astype(np.float32); I = cv2.integral(ok); out = []
    for y in range(s, m - t - s, step):
        for x in range(s, m - t - s, step):
            q = t + 2 * s; full = (I[y - s + q, x - s + q] - I[y - s, x - s + q] - I[y - s + q, x - s] + I[y - s, x - s]) / q ** 2
            if full < .98:
                continue
            r = cv2.matchTemplate(Y[y - s:y + t + s, x - s:x + t + s], X[y:y + t, x:x + t], cv2.TM_CCOEFF_NORMED); j, i = np.unravel_index(r.argmax(), r.shape)
            if r[j, i] < .25 or not (0 < i < 2 * s and 0 < j < 2 * s):
                continue
            f = lambda p, q, t: .5 * (p - t) / (p - 2 * q + t); out.append((x + t / 2, y + t / 2, -(i + f(r[j, i - 1], r[j, i], r[j, i + 1]) - s), (j + f(r[j - 1, i], r[j, i], r[j + 1, i]) - s), r[j, i]))
    return np.array(out).reshape(-1, 5)


for a, b in (('feb07', 'mar05'), ('feb07', 'mar26'), ('mar05', 'mar26')):
    d = direct(a, b); both = G[a][1] & G[b][1]; u = [S.answer(*S.coarse(G[k][0], both, 1.0), (w, n), C) for k in (a, b)]; p = lambda v, q: np.percentile(v, q)
    print(f'\n{a} minus {b}: {len(d)} tiles; median {np.median(d[:, 2]):+.1f}/{np.median(d[:, 3]):+.1f}, east 10-90 % {p(d[:, 2], 10):+.1f}..{p(d[:, 2], 90):+.1f}, north {p(d[:, 3], 10):+.1f}..{p(d[:, 3], 90):+.1f}; Sentinel, common ground {u[0]["east"] - u[1]["east"]:+.1f}/{u[0]["north"] - u[1]["north"]:+.1f}', flush=True)
    for lo in range(0, m, 400):
        q = d[(d[:, 1] >= lo) & (d[:, 1] < lo + 400)]
        if len(q) < 3:
            continue
        M = np.zeros((m, m), bool); M[max(0, lo - 200):lo + 600] = True; v = [S.answer(*S.coarse(G[k][0], both & M, 1.0), (w, n), C) for k in (a, b)]
        print(f'  {lo:5d}-{lo + 400} m from north: {len(q):3d} tiles, direct {np.median(q[:, 2]):+.1f}/{np.median(q[:, 3]):+.1f} (spread {np.median(np.hypot(q[:, 2] - np.median(q[:, 2]), q[:, 3] - np.median(q[:, 3]))):.1f}) | Sentinel ' + (f'{v[0]["east"] - v[1]["east"]:+.1f}/{v[0]["north"] - v[1]["north"]:+.1f}' if all(v) else 'no answer'), flush=True)
