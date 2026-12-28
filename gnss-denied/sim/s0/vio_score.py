"""Scores of the flights of vio_fly.py. Usage: python vio_score.py check|gaps|drift|trust|off"""
import json
import math
import sys

import numpy as np

import india_real as R
from vio_fly import GAPS_S, OFF, OUT

LEVELS = ("day", "dusk", "winter", "monsoon", "hard"); pc = lambda e, q=(50, 95, 100): " / ".join(f"{v:.1f}" for v in np.percentile(e, q))


def flights(level):
    return [(json.loads(p.with_suffix(".json").read_text()), np.load(p)) for p in sorted((OUT / level).glob("*.npz"))]


def check():
    """Today's part against the stored practice flights: position, level, odometry."""
    for l in LEVELS:
        for w, z in flights(l):
            p = R.india.ROOT / "results" / "india_live" / "practice" / f"{l}_seen" / f"{w['name'][:5]}.npz"
            if p.exists() and f"{w['name']}/{w['k']}/rows" in (s := np.load(p)).files:
                r = s[f"{w['name']}/{w['k']}/rows"]; print(l, w["name"], "largest difference", float(np.abs(z["old"][:, [1, 2, 3, 5, 6]] - r[:, [3, 4, 5, 9, 10]]).max()))


def gaps():
    print("| Weather | Gap | Course | Gaps | Error of the way, median / 95 % / largest | heading before the gap known | what the filter says, 1 sigma, median; heading known | within 2 sigma (86 % would be honest); heading known | last speed laid on (today) | Way flown, median |\n|" + "---|" * 10)
    for l in LEVELS:
        F = flights(l); A = np.concatenate([z["gaps"] for _, z in F if len(z["gaps"])]) if F else []
        for i, G in enumerate(GAPS_S) if len(A) else ():
            a = A[:, 1 + 11 * i:12 + 11 * i]; e, k, h = (np.hypot(a[:, j], a[:, j + 1]) for j in (1, 3, 7))
            for n, s in (("all", a[:, 9] > -1), ("under 2 deg/s", a[:, 9] < 2), ("turns, over 2 deg/s", a[:, 9] >= 2)):
                if s.any():
                    print(f"| {l} | {G} s | {n} | {s.sum()} | {pc(e[s])} m | {pc(k[s])} m | {np.median(a[s, 5]):.1f}; {np.median(a[s, 6]):.1f} m | {100 * np.mean(e[s] < 2 * a[s, 5]):.0f} %; {100 * np.mean(k[s] < 2 * a[s, 6]):.0f} % | {pc(h[s])} m | {np.median(a[s, 10]):.0f} m |")


def fit(way, true):
    """Heading (deg) and scale (%) error of a way against the true one, and what is left, 1 sigma per axis in m."""
    a, b = (q @ [1, 1j] for q in (way - way[0], true - true[0])); a, b = a - a.mean(), b - b.mean(); s = (a @ b.conj()) / (b @ b.conj()).real; return math.degrees(np.angle(s)), 100 * (abs(s) - 1), float(np.sqrt((np.abs(a - s * b) ** 2).mean() / 2))


def drift():
    print("Heading and scale error of the way; 10 s: error of the way over 10 s. 'aligned': heading right at the start; 'compass': new version starting with the compass's error. Lost steps are in the way as each version bridges them.\n\n| Weather | Version | whole flight: heading, 1 sigma (largest) | scale | 60 s pieces: heading, 1 sigma (largest) | scale | left over, m | says itself: heading, scale (median) | pieces within 2 of its sigma: heading, scale | 10 s: median / 95 % | over 1.5 m/s wrong and not said | lost |\n|" + "---|" * 12)
    rms = lambda v: math.sqrt(np.mean(np.square(v)))
    for l in LEVELS:
        F = flights(l)
        for n in ("today, aligned", "new, aligned", "new, compass") if F else ():
            W, Q, E, U, X, I, lo = [], [], [], [], [], [], []
            for _, z in F:
                t = z["true"][:, 1:]; o = z["note"]; way, lost, d = (z["old"][:, 5:7], z["old"][:, 7], None) if n[0] == "t" else (o[:, 0:2], o[:, 9], o[:, 6:8]) if "aligned" in n else (o[:, 12:14], o[:, 21], o[:, 18:20])
                W.append(fit(way, t)); D = way - t; E += list(np.hypot(*(D[20:] - D[:-20]).T)); s = np.hypot(*np.diff(D, axis=0).T); U += list((s > 0.75) & (lost[1:] == 0)); lo += list(lost)
                for i in range(0, len(t) - 119, 60):
                    f = fit(way[i:i + 120], t[i:i + 120]); Q.append(f)
                    if d is not None:
                        m = d[i + 60]; X.append([math.degrees(m[0]), 100 * m[1]]); I.append([abs(f[0]) < 2 * math.degrees(m[0]), abs(f[1]) < 200 * m[1]])
            W, Q = np.array(W), np.array(Q); print(f"| {l} | {n} | {rms(W[:, 0]):.1f} ({np.abs(W[:, 0]).max():.1f}) deg | {rms(W[:, 1]):.1f} ({np.abs(W[:, 1]).max():.1f}) % | {rms(Q[:, 0]):.1f} ({np.abs(Q[:, 0]).max():.1f}) deg | {rms(Q[:, 1]):.1f} ({np.abs(Q[:, 1]).max():.1f}) % | {rms(Q[:, 2]):.1f} | " + ("- | - |" if not X else f"{np.median(X, 0)[0]:.1f} deg, {np.median(X, 0)[1]:.1f} % | {100 * np.mean(I, 0)[0]:.0f} %, {100 * np.mean(I, 0)[1]:.0f} % of {len(I)} |") + f" {np.percentile(E, 50):.1f} / {np.percentile(E, 95):.1f} m | {100 * np.mean(U):.2f} % | {100 * np.mean(lo):.1f} % |")


def each():
    """Every flight: how long lost, how long more than 1.5 m/s wrong without saying so, measured on the way over 0.5, 1 and 2 s (errors that swing to and fro drop out over 2 s) and on the new filter's own speed, and its gaps."""
    print("| Weather | Flight | wind, sight, camera late | lost: today / new | over 1.5 m/s wrong and not said, 0.5; 1; 2 s: today | new; its own speed | begun again | gaps, left out because lost | 4 s: median / 95 % / largest | 10 s | 20 s | within 2 sigma: 4, 10, 20 s |\n|" + "---|" * 12)
    for l in LEVELS:
        for w, z in flights(l):
            t = z["true"]; o = z["note"]; q = w["draws"]; bad = []
            for way, lost in ((z["old"][:, 5:7], z["old"][:, 7]), (o[:, 0:2], o[:, 9])):
                D = way - t[:, 1:]; bad.append((100 * np.mean(lost), "; ".join(f"{100 * np.mean((np.hypot(*(D[m:] - D[:-m]).T) > 0.75 * m) & np.array([not lost[i + 1:i + 1 + m].any() for i in range(len(D) - m)])):.1f}" for m in (1, 2, 4))))
            g = z["gaps"].reshape(len(z["gaps"]), -1); due = int(((t[:, 0] >= 15) & (t[:, 0] % 5 == 0)).sum()); c, n = [], []
            for j in range(3) if len(g) else ():
                b = g[:, 1 + 11 * j:12 + 11 * j]; e = np.hypot(b[:, 1], b[:, 2]); c.append(f"{np.median(e):.1f} / {np.percentile(e, 95):.1f} / {e.max():.1f} m"); n.append(f"{100 * np.mean(e < 2 * b[:, 5]):.0f}")
            print(f"| {l} | {w['name']} | {q['wind_mps']:.1f} m/s, {q['visibility_km']:.1f} km, {q['delay_ms']:.0f} ms | {bad[0][0]:.1f} / {bad[1][0]:.1f} % | {bad[0][1]} % | {bad[1][1]}; {100 * np.mean((np.hypot(*(o[:, 3:5] - o[:, 25:27]).T) > 1.5) & (o[:, 9] == 0)):.1f} % | {int(o[-1, 33]) if o.shape[1] > 33 else '-'} | {len(g)}, {due - len(g)} | " + " | ".join(c or ["-"] * 3) + f" | {', '.join(n) or '-'} % |")


def told(a, t):
    e = np.hypot(a[:, 1] - t[:, 1], a[:, 2] - t[:, 2]); T = a[:, 3] < 15; return len(a), T.sum(), (T & (e > 15)).sum(), (e > a[:, 3]).sum(), e


def trust():
    print("| Weather | Flights | today: trusted, hazardous / misleading | new | gain, points | today: off the planned route*, median / 95 % / largest | new |\n|" + "---|" * 7); al = []
    for l in (*LEVELS, "all"):
        F = flights(l); al += F; F = al if l == "all" else F
        if F:
            S = [[told(z[n], z["true"]) for _, z in F] for n in ("old", "new")]; C = [np.sum([s[:4] for s in q], 0) for q in S]; E = [np.concatenate([s[4] for s in q]) for q in S]; print(f"| {l} | {len(F)} | " + " | ".join(f"{100 * c[1] / c[0]:.1f} %, {c[2]} / {c[3]}" for c in C) + f" | {100 * (C[1][1] - C[0][1]) / C[0][0]:+.1f} | " + " | ".join(pc(e) + " m" for e in E) + " |")
    print("\n* No autopilot in these flights: the distance between where the drone is and where its navigator believes it is, which is how far off the route an autopilot following it would steer it.")


def off():
    print("| Source off | Version | Flights | trusted while off | after | hazardous / misleading | off the route while off, median / 95 % / largest | from its return to the end |\n|" + "---|" * 8); F = [f for l in LEVELS for f in flights(l)]
    for w, s in OFF.items():
        for n in ("old", "new"):
            A = []
            for _, z in F:
                if (k := f"off_{w}_{n}") in z.files and len(a := z[k]):
                    t = z["true"][len(z["true"]) - len(a):]; c, T, h, m, e = told(a, t); g = a[:, 0] <= t[0, 0] - 0.5 + s; A.append((T, h, m, e[g], e[~g], (a[g, 3] < 15), (a[~g, 3] < 15)))
            if A:
                J = lambda i: np.concatenate([a[i] for a in A]); print(f"| {w}, {'to the end' if s > 1e3 else f'{s} s'} | {'today' if n == 'old' else 'new'} | {len(A)} | {100 * J(5).mean():.1f} % | " + (f"{100 * J(6).mean():.1f} %" if len(J(6)) else "-") + f" | {sum(a[1] for a in A)} / {sum(a[2] for a in A)} | {pc(J(3))} m | " + (f"{pc(J(4))} m |" if len(J(4)) else "- |"))


if __name__ == "__main__":
    globals()[sys.argv[1]]()
