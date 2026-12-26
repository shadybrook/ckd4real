"""Forms of the level of nav_system_motion2.py on the harder test (weather_motion_hard.py) and on flights without a planted speed. Marks and rule: results/weather/PASS_MARKS.md, "harder test".
Usage: python weather_motion_hard2.py check | tune | judge V GRACE GAIN FREE ONLY_USED"""
import itertools
import sys
from multiprocessing import Pool

import weather_motion_hard as h
import weather_vio as wv
import nav_system_motion2 as m2
import numpy as np

GRID = [(v, g, *p) for v, g in itertools.product((0.5, 0.8, 1.0), (5, 8, 10, 12, 15)) for p in [(0.0, 0.0, 0)] + list(itertools.product((1.0, 2.0), (2.0, 3.0), (0, 1)))]
FREE = ("clear main", "clear check", "day", "hard")


def features(t, x):
    """Time since the last used match, and the pull from all and from used matches: (runs, frames) each. The same as extra(), for many runs at once."""
    F, u, o = len(t), x[:, 0] > 0, []; k = np.arange(F); age = t - t[np.maximum.accumulate(np.where(u, k, 0), 1)]; w = int(round(m2.WINDOW_S / np.median(np.diff(t)))); a = np.maximum(k + 1 - w, 0)
    for only in (0, 1):
        ok = np.isfinite(x[:, 3]) & (u | (not only)); s = [np.pad(np.cumsum(np.where(ok, q, 0.0), 1), ((0, 0), (1, 0))) for q in (1.0, x[:, 3].astype(float), x[:, 4].astype(float))]; n, sx, sy = (q[:, k + 1] - q[:, a] for q in s); m = np.hypot(sx, sy) / np.maximum(n, 1); y = np.maximum.accumulate(np.where(n >= m2.FEWEST, k, -1), 1); o.append(np.where(y >= 0, np.take_along_axis(m, np.maximum(y, 0), 1), 0.0))
    return age, o


def higher(x, age, pull, form):
    v, g, gain, free, only = form; return x[:, 1] + v * np.maximum(0, age - g) + gain * np.maximum(0, pull[only] - free)


def joint(level, blocks):
    for p in sorted((h.WORK / "india_real" / level).glob("VER-*.npz")):
        z = np.load(p)
        for q in z.files if p.stem in blocks else ():
            if q.endswith("/rows"):
                r = z[q]; ok = r[:, -1] > 0; nan = np.where(ok, 0, np.nan); yield r[:, 0], np.stack([r[:, 6], r[:, 5], np.hypot(r[:, 3] - r[:, 1], r[:, 4] - r[:, 2]), r[:, 15] - r[:, 7] + nan, r[:, 16] - r[:, 8] + nan])[None]


def parts(a):
    """One stored flight against all forms: {set: array forms x (frames, trusted, hazardous outputs, misleading outputs, runs with a hazardous one, with a misleading one, largest error while trusted)}."""
    kind, forms = a[0], a[-1]; sets = {}
    if kind == "planted":
        z = np.load(a[1]); g = a[1].stem.rsplit("_", 1)[1]; P = z["plan"]
        for b, how in enumerate(("main", "check")):
            x = z["x"][b]; sets[f"planted {how}"] = z["t"], x[P[:, 0] > h.SPEC_MPS]; sets[f"spec {how}"] = z["t"], x[P[:, 1] == 999]; sets[f"{'clear' if g == 'clear' else 'water'} {how}"] = z["t"], x[:1]
    else:
        sets[kind] = a[1]
    out = {}
    for name, (t, x) in sets.items():
        age, pull = features(t, x); R = []
        for f in forms:
            H, M, T, W = h.bad(x, x[:, 1] if f is None else higher(x, age, pull, f)); R.append((x.shape[0] * len(t), T.sum(), H.sum(), M.sum(), (H > 0).sum(), (M > 0).sum(), W.max()))
        out[name] = np.array(R, float)
    return out


def table(part, forms):
    J = [("planted", p, forms) for b in h.PART[part] for p in sorted((h.HARD / b).glob("*.npz"))] + [(q, x, forms) for q in ("day", "hard") for x in joint(q, h.PART[part])]; S = {}
    with Pool(4) as pool:
        for d in pool.imap(parts, J):
            for q, r in d.items():
                S[q] = np.column_stack([S[q][:, :6] + r[:, :6], np.maximum(S[q][:, 6], r[:, 6])]) if q in S else r
    return S


def lines(S, forms):
    pc = {q: 100 * r[:, 1] / r[:, 0] for q, r in S.items()}; R = []
    print("| time: v, grace | pull: gain, free m, from | Hazardous runs, 4 m / check | Misleading runs, 4 m / check | Largest error when trusted, m, 4 m / check | " + " | ".join(f"Trusted %, {q}" for q in (*FREE, "water main", "spec main", "planted main")) + " | Hazardous + misleading, no planted speed | the same, spec's 0.05 m/s |\n|" + "---|" * 14)
    for i, f in enumerate(forms):
        a, b = S["planted main"], S["planted check"]; loss = max(pc[q][0] - pc[q][i] for q in FREE); free = int(sum(S[q][i, 2:4].sum() for q in FREE)); R.append(dict(form=f, h=(a[i, 4], b[i, 4]), m=(a[i, 5], b[i, 5]), cut=[1 - z[i, c] / max(z[0, c], 1) for z in (a, b) for c in (4, 5)], loss=loss, free=free, worst=max(a[i, 6], b[i, 6])))
        print("| " + ("round 12 | - | " if f is None else f"{f[0]}, {f[1]:g} | " + (f"{f[2]:g}, {f[3]:g}, {'used' if f[4] else 'all'}" if f[2] else "none") + " | ") + f"{a[i, 4]:.0f} / {b[i, 4]:.0f} | {a[i, 5]:.0f} / {b[i, 5]:.0f} | {a[i, 6]:.1f} / {b[i, 6]:.1f} | " + " | ".join(f"{pc[q][i]:.1f} (-{pc[q][0] - pc[q][i]:.2f})" for q in (*FREE, "water main", "spec main", "planted main")) + f" | {free} | {sum(S[f'spec {q}'][i, 2:4].sum() for q in ('main', 'check')):.0f} |")
    return R


def check():
    J = [j for j in h.wm.jobs() if j[0].startswith("VER-1")][3:5]; form = m2.FORM = (0.8, 5, 1.0, 0.5, 1); n = 0
    for name, k, g, c, infos in J:
        t = c["t"].astype(float); inc = np.diff(np.stack([c["odo_x"], c["odo_y"]], 1).astype(float), axis=0); old = wv.system
        for v in (0.0, 0.3):
            for only in (0, 1):
                m2.FORM = (*form[:4], only); rows = wv.rows_of(c, h.planted(inc, t, v, 60, 0.0, 60, 1.0))
                for info in infos.values():
                    o = wv.navigate(rows, info); wv.system = m2; q = wv.navigate(rows, info); wv.system = old; x = h.fly(rows, info)[None]; assert all(a[z] == b[z] for a, b in zip(o, q) for z in ("est_x", "est_y", "used"))
                    d = np.array([b["pl"] for b in q]) - higher(x, *features(t, x), m2.FORM)[0]; assert np.abs(d).max() < 0.01 and max(b["pl"] - a["pl"] for a, b in zip(o, q)) > 1, np.abs(d).max(); n += 1
    print("the layer gives the same as the scoring, estimate and use of matches unchanged:", n, "runs;", len(GRID), "forms in the grid")


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check()
    elif sys.argv[1] == "tune":
        F = [None, *GRID]; R = lines(table("tune", F), F)[1:]; ok = [r for r in R if r["form"][2] and r["h"] == (0, 0) and min(r["cut"][1], r["cut"][3]) >= 0.85 and r["loss"] <= 0.7 and not r["free"]]; b = min(ok, key=lambda r: (-r["form"][2], r["form"][3], r["form"][4], sum(r["m"]), r["worst"])) if ok else None; print(f"\n{len(ok)} of {len(R)} forms are allowed. Chosen: {b['form'] if b else 'none'}")
    else:
        F = [None, tuple(float(q) for q in sys.argv[2:6]) + (int(sys.argv[6]),)]; r = lines(table("judge", F), F)[1]; print(f"\nHazardous runs fewer by {100 * r['cut'][0]:.1f} % (4 m), {100 * r['cut'][2]:.1f} % (check); misleading runs by {100 * r['cut'][1]:.1f} % and {100 * r['cut'][3]:.1f} %; largest loss of trusted time {r['loss']:.2f} points; bad outputs without a planted speed {r['free']}")
