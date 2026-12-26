"""The warning against moving ground: choosing and judging on the records of weather_ground.py and weather_ground_warn.py. Marks: results/weather/PASS_MARKS.md, "warning against moving ground".
Per fit the second group of points gives an arrow of length 1, its direction against the first group; zero if the group has less than A of all points or is slower than LEAST. The arrows of the last M fits are averaged with their direction doubled, because the
two groups may swap roles from fit to fit, which turns the arrow round. On still ground the arrows are rare and point anywhere. Warning if the average is V or more in one of three parts: fits over 0.5 s, fits over 2 s (slow water), and fits over 0.5 s with a
very fast second group (traffic). It stands 10 s after that was last so.
Usage: python weather_ground_alarm.py tune | judge"""
import itertools
import sys

import weather_ground as wg                                                     # first: work folders
import numpy as np

import weather_fly as wf
from weather_ground_warn import MOVING

STEP, STAND_S, BAD, FIND_S = {"short": 0.5, "long": 2.0}, 10.0, 0.3, 10.0
LEAST = {"short": 0.7, "long": 0.35, "fast": 3.0}                               # m/s between the groups for an arrow to count, about 1.5, 3 and 6 pixels
PARTS = {"short": "short", "long": "long", "fast": "short"}                       # part of the warning: fits it reads
FORMS = {"short": list(itertools.product((0.06, 0.08, 0.1, 0.15), (10, 16), (0.5, 0.6, 0.7, 0.8))), "long": list(itertools.product((0.05, 0.08, 0.1), (3, 4, 5), (0.45, 0.55, 0.6, 0.7, 0.8))), "fast": list(itertools.product((0.02, 0.03, 0.05), (6, 10), (0.15, 0.3)))}
FORM = {"short": (0.06, 10, 0.6), "long": (0.08, 4, 0.6), "fast": (0.035, 6, 0.15)}   # (A, M, V) of each part, fixed on VER-1 and VER-2 before VER-3 and VER-4 were opened


def average(r, part, A, M):
    """Length of the averaged arrow after every fit. r: (rows, columns)."""
    d = np.nan_to_num(r[:, 5:7] / STEP[PARTS[part]]); v = np.hypot(*d.T); v = v >= LEAST[part]
    a = np.where(np.nan_to_num(r[:, 4]) >= A, v, 0) * np.exp(2j * np.arctan2(d[:, 1], d[:, 0])); return np.abs(np.convolve(a, np.ones(M))[:len(a)]) / M


def causes(z, j, form):
    """Times at which the cause of the warning is seen. form: {part: (A, M, V)}."""
    return np.sort(np.concatenate([z[PARTS[p]][j][:, 0][average(z[PARTS[p]][j], p, *f[:2]) >= f[2]] for p, f in form.items()]))


def raisings(t):
    return t[np.r_[True, np.diff(t) > STAND_S]] if len(t) else t


def false_speed(r):
    return float(np.hypot(*np.nansum(r[:, 1:3], 0)) / wg.SECONDS)


def bad_from(r, m):
    """First moment with a false speed of BAD or more over the last 4 s."""
    n = round(4 / STEP[m]); q = np.nan_to_num(r[:, 1:3]); s = np.hypot(*[np.convolve(q[:, i], np.ones(n))[:len(q)] / 4 for i in (0, 1)]); i = np.flatnonzero(s >= BAD); return r[i[0], 0] if len(i) else None


def found(t, t0):
    return bool(((t > t0 - STAND_S) & (t <= t0 + FIND_S)).any())


def load(what, blocks):
    return [(p.stem, np.load(p)) for b in blocks for p in sorted((wf.WORK / what).glob(b + "*.npz"))]


def unpack(q):
    return [(n, {m: z[m] for m in STEP}) for n, z in q]


def tune():
    B = ("VER-1", "VER-2"); mov, still = unpack(load("ground", B)), {w: unpack(load(f"ground_warn/{w}", B)) for w in ("calm", "gust")}; S = wg.setting()
    R = [(z, j, m, bad_from(z[m][j], m)) for _, z in mov for j in range(len(S)) if S[j] in MOVING for m in STEP if false_speed(z[m][j]) >= BAD]; v = np.array([q[2] for q in R]); print({m: int((v == m).sum()) for m in STEP}, "bad records")
    C = {}
    for p, m in PARTS.items():
        for A, M in sorted({f[:2] for f in FORMS[p]}):
            av = [average(z[m][j], p, A, M) for z, j, _, _ in R]; sa = {w: [average(z[m][0], p, A, M) for _, z in q] for w, q in still.items()}
            for V in sorted({f[2] for f in FORMS[p] if f[:2] == (A, M)}):
                n = {w: [z[m][0][:, 0][s >= V] for (_, z), s in zip(q, sa[w])] for w, q in still.items()}
                if max(sum(len(raisings(t)) for t in q) for q in n.values()) <= 1:
                    C[p, (A, M, V)] = np.array([found(z[m][j][:, 0][a >= V], t0) for (z, j, _, t0), a in zip(R, av)]), n
    F = {p: [f for q, f in C if q == p] for p in PARTS}; print({p: len(f) for p, f in F.items()}, "forms allowed alone"); L = []
    for a, b, c in itertools.product(*F.values()):
        q = [C[p, f] for p, f in zip(PARTS, (a, b, c))]; f = q[0][0] | q[1][0] | q[2][0]; L.append((f[v == "short"].mean(), f[v == "long"].mean(), a, b, c))
    L.sort(key=lambda q: (-round(min(q[:2]), 4), -sum(q[:2]))); D = {0: [], 1: []}
    for q in L:
        n = [sum(len(raisings(np.sort(np.concatenate(t)))) for t in zip(*[C[p, f][1][w] for p, f in zip(PARTS, q[2:])])) for w in still]; [D[k].append((*q[:2], *n, *q[2:])) for k in D if max(n) <= k and len(D[k]) < 15]
        if min(map(len, D.values())) == 15:
            break
    for k, q in D.items():
        print(f"at most {k} false alarms in each"); [print("short {:.3f} long {:.3f} calm {} gust {} {} {} {}".format(*r)) for r in q]


def score(moving, S, still):
    """Prints the marks and the tables behind them."""
    L = []; R = [(n, z, j, m, false_speed(z[m][j])) for n, z in moving for j in range(len(S)) for m in STEP]; bad = [(n, z, j, m, v, bad_from(z[m][j], m)) for n, z, j, m, v in R if v >= BAD]; hit = [found(causes(z, j, FORM), t0) for _, z, j, _, _, t0 in bad]
    for m in STEP:
        h = [x for x, q in zip(hit, bad) if q[3] == m]; L.append(f"G1, fits over {STEP[m]:g} s: {sum(h)} of {len(h)} bad records found within {FIND_S:g} s, {100 * np.mean(h):.1f} %")
    for w, q in still.items():
        t = {n: raisings(causes(z, 0, FORM)) for n, z in q}; H = sum(len(z["short"][0]) for _, z in q) * STEP["short"] / 3600; L.append(f"G2, still ground, {w}: {sum(map(len, t.values()))} false alarms in {H:.2f} h, {sum(map(len, t.values())) / H:.2f} an hour {[(n, x.tolist()) for n, x in t.items() if len(x)]}")
    L += ["", "| Ground | Share | Bad records, 0.5 s: found | Bad records, 2 s: found | Time under warning, all flights |", "|" + "---|" * 5]
    for j, s in enumerate(S):
        c = [f"{sum(x)} of {len(x)}" if (x := [h for h, q in zip(hit, bad) if q[2] == j and q[3] == m]) else "-" for m in STEP]; T = [np.arange(z["short"][j][0, 0], z["short"][j][-1, 0], 0.5) for _, z in moving]
        L.append(f"| {s[0]} | {100 * s[2]:.0f} % | {c[0]} | {c[1]} | {100 * np.mean([[((t0 := causes(z, j, FORM)) <= t).any() and t - t0[t0 <= t].max() < STAND_S for t in q] for (_, z), q in zip(moving, T)]):.0f} % |")
    L += ["", "Missed (false speed; first bad moment; next cause after it):"] + [f"- {n}, {S[j][0]} {100 * S[j][2]:.0f} %, fits over {STEP[m]:g} s: {v:.2f} m/s; {t0:g} s; {next(iter(x[x > t0]), None)}; {100 * np.nanmean(z[m][j][:, 9]):.0f} % of the picture moves" for h, (n, z, j, m, v, t0) in zip(hit, bad) if not h and (x := causes(z, j, FORM)) is not None]
    print("\n".join(L)); return L


def judge():
    B = ("VER-3", "VER-4"); L = score(unpack(load("ground_warn/moving", B)), MOVING, {w: unpack(load(f"ground_warn/{w}", B)) for w in ("calm", "gust")}); (wf.OUT / "ground_warn.md").write_text("# Warning against moving ground: judging part (VER-3, VER-4)\n\n" + "\n".join(L) + "\n")


if __name__ == "__main__":
    {"tune": tune, "judge": judge}[sys.argv[1]]()
