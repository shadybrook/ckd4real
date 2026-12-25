"""Second try of the warning against moving ground: the arrows of weather_ground_alarm.py and, new, the odometry's velocity against the inertial sensor, which does not feel a false speed. Marks and sensor model: results/weather/PASS_MARKS.md, "second try".
The difference of the two velocities is compared, over the last N fits, with its values at earlier times without a warning, up to MEMORY_S back. Warning if it changed by more than V0 + A times the time between. As long as the odometry stays wrong the difference stays,
so the warning stands until the odometry is right again or the limit has grown past it.
Usage: python weather_inertial.py tune | judge"""
import itertools
import math
import sys

import weather_ground as wg                                                     # first: work folders
import numpy as np

import gauntlet
import run_s0
import weather_fly as wf
import weather_ground_alarm as wa
from trajectory import Loop
from weather_ground_warn import MOVING

TILT, TILT_TAU_S, BIAS, NOISE, SEED = 9.81 * math.radians(0.2), 60.0, 0.05, dict(calm=0.005, gust=0.02), 20261231
MEMORY_S, BEFORE_S, DT, LEAD_S = 60.0, 3.0, 0.5, 10.0
FORM = dict(arrows={"short": (0.7, 0.06, 10, 0.7), "long": (0.45, 0.05, 5, 0.45), "fast": (3.0, 0.025, 6, 0.3)}, inertial=(3, 0.3, 0.3))      # (LEAST, A, M, V) of each part; (N, V0, A). Fixed on the flights opened before


def velocity(k, t):
    """The flight's true velocity; the height plays no part in it."""
    p = Loop(gauntlet.random_loop_params(np.random.default_rng([gauntlet.BASE_SEED, k]), 200.0)); return np.array([p.state(x)[1][:2] for x in t])


def errors(k, t, air, draw=0, own=None):
    """What the odometry's step errors and the inertial sensor's errors add to the difference of the two velocities, m/s, at the fits' times t. own: the odometry's step errors if the flight has its own."""
    rng = np.random.default_rng([SEED, k, len(air), draw]); n = len(t); v = velocity(k, t - DT / 2); yaw = np.arctan2(v[:, 1], v[:, 0]); a = run_s0.ODO_YAW_DRIFT_RAD_PER_S * t; J = np.stack([-v[:, 1], v[:, 0]], 1)
    odo = run_s0.ODO_SCALE_ERR * v + a[:, None] * J + rng.normal(0, run_s0.ODO_STEP_SIGMA_M / DT, (n, 2)); odo = odo if own is None else own; f = math.exp(-DT / TILT_TAU_S); tilt = np.empty((n, 2)); tilt[0] = rng.normal(0, TILT, 2)
    for i in range(1, n):
        tilt[i] = f * tilt[i - 1] + rng.normal(0, TILT * math.sqrt(1 - f * f), 2)
    b = rng.normal(0, BIAS, 2); c, s = np.cos(yaw), np.sin(yaw); acc = tilt + np.stack([c * b[0] - s * b[1], s * b[0] + c * b[1]], 1); return odo - np.cumsum(acc * DT + rng.normal(0, NOISE[air] * math.sqrt(DT), (n, 2)), 0)


def difference(r, k, air, draw=0, own=None):
    """r: rows of the short fits. Odometry velocity minus inertial velocity, up to a constant."""
    return np.nan_to_num(r[:, 1:3]) / DT + errors(k, r[:, 0].astype(float), air, draw, own)


def changed(d, form):
    """For every fit: has the difference d changed too much against a time without a warning?"""
    N, V0, A = form; n = len(d); c = np.cumsum(np.r_[np.zeros((1, 2)), d], 0); m = np.full((n, 2), np.nan); m[N - 1:] = (c[N:] - c[:-N]) / N; free, on, far, back = np.zeros(n, bool), np.zeros(n, bool), int(MEMORY_S / DT), int(BEFORE_S / DT)
    for i in range(N - 1, n):                                                   # m[i]: mean over fits i - N + 1 .. i; free[i]: may serve as an earlier time
        q = np.flatnonzero(free[max(i - far, 0):max(i - N + 1, 0)]) + max(i - far, 0); on[i] = len(q) > 0 and bool((np.hypot(*(m[i] - m[q]).T) > V0 + A * DT * (i - q)).any()); free[i] = not on[i]
        if on[i] and not on[i - 1]:
            free[max(i - N - back, 0):i] = False
    return on


def arrows(z, j, parts):
    T = []
    for p, (least, A, M, V) in parts.items():
        wa.LEAST[p] = least; r = z[wa.PARTS[p]][j]; T.append(r[:, 0][wa.average(r, p, A, M) >= V])
    return np.concatenate(T)


def causes(z, j, k, air, form=None, own=None):
    form = form or FORM; r = z["short"][j]; return np.sort(np.r_[arrows(z, j, form["arrows"]), r[:, 0][changed(difference(r, k, air, 0, own), form["inertial"])]])


K = lambda n: int(n.rsplit("_", 1)[1])


def with_lead(mov, calm):
    """Puts the LEAD_S before the moving ground, still ground of the same flight, in front of every record."""
    C = dict(calm); out = []
    for n, z in mov:
        q = {}
        for m in wa.STEP:
            r = C[n][m][0]; r = r[(r[:, 0] > wg.START_S - LEAD_S) & (r[:, 0] <= wg.START_S)]; q[m] = np.stack([np.r_[r, x] for x in z[m]])
        out.append((n, q))
    return out


def bad_records(mov, S):
    """(name, record with lead, setting, kind of fit, false speed, first bad moment) of all records with a false speed of BAD or more over the 60 s of moving ground."""
    R = []
    for n, z in mov:
        for j in range(len(S)):
            for m in wa.STEP:
                r = z[m][j][z[m][j][:, 0] > wg.START_S]; v = wa.false_speed(r)
                if v >= wa.BAD:
                    R.append((n, z, j, m, v, wa.bad_from(r, m)))
    return R


ARROWS = {"short": itertools.product((0.7, 1.0), (0.06, 0.1), (6, 10), (0.5, 0.6, 0.7, 0.8)), "long": itertools.product((0.3, 0.35, 0.4, 0.45), (0.05, 0.08), (2, 3, 4, 5), (0.45, 0.6, 0.7, 0.8)), "fast": itertools.product((3.0,), (0.025, 0.035, 0.05, 0.08, 9), (6,), (0.15, 0.3))}
INERTIAL = list(itertools.product((3, 4, 6), (0.2, 0.3, 0.4, 0.6), (0.2, 0.25, 0.3, 0.4)))


def tune():
    B = ("VER-1", "VER-2", "VER-3", "VER-4"); S = wg.setting(); I = [j for j, s in enumerate(S) if s in MOVING]; still = {w: wa.unpack(wa.load(f"ground_warn/{w}", B)) for w in ("calm", "gust")}
    mov = with_lead([(n, {m: z[m][I] for m in z}) for n, z in wa.unpack(wa.load("ground", B))] + wa.unpack(wa.load("ground_warn/moving", B)), still["calm"]); S = [S[j] for j in I]; R = bad_records(mov, S); v = np.array([q[3] for q in R]); C = {p: {} for p in (*ARROWS, "inertial")}
    def put(p, f, hits, alarms):
        n = [sum(len(wa.raisings(t)) for t in a) for a in alarms]
        if max(n) <= 2:
            C[p][f] = np.array(hits), alarms, n
    for p, g in ARROWS.items():
        for f in g:
            put(p, f, [wa.found(arrows(z, j, {p: f}), t0) for _, z, j, _, _, t0 in R], [[np.sort(arrows(z, 0, {p: f})) for _, z in q] for q in still.values()])
    D = {}
    for n, z, j, *_ in R:
        D.setdefault((n, j), (z["short"][j][:, 0], difference(z["short"][j], K(n), "calm")))
    E = [[(z["short"][0][:, 0], difference(z["short"][0], K(n), w)) for n, z in q] for w, q in still.items()]
    for f in INERTIAL:
        a = [[t[changed(d, f)] for t, d in q] for q in E]
        if max(sum(len(wa.raisings(t)) for t in q) for q in a) <= 2:
            c = {q: t[changed(d, f)] for q, (t, d) in D.items()}; put("inertial", f, [wa.found(c[n, j], t0) for n, _, j, _, _, t0 in R], a)
    print(len(R), "bad records;", {p: len(c) for p, c in C.items()}, "forms allowed alone")
    for f, (h, _, n) in C["inertial"].items():
        print("inertial alone", f, f"{h[v == 'short'].mean():.3f} {h[v == 'long'].mean():.3f}", n)
    return C, R, v, S


def best(C, v, lim, top=12):
    L = []; P = list(C)
    for q in itertools.product(*[C[p] for p in P]):
        h = np.logical_or.reduce([C[p][f][0] for p, f in zip(P, q)]); L.append((min(h[v == "short"].mean(), h[v == "long"].mean()), h[v == "short"].mean(), h[v == "long"].mean(), q))
    L.sort(key=lambda q: -q[0]); out = []
    for m, a, b, q in L:
        n = [sum(len(wa.raisings(np.sort(np.concatenate(t)))) for t in zip(*[C[p][f][1][w] for p, f in zip(P, q)])) for w in (0, 1)]
        if max(n) <= lim:
            out.append((round(a, 4), round(b, 4), n, q))
            if len(out) == top:
                break
    return out


def judge(what="ground_new"):
    B = ("VER-1", "VER-2", "VER-3", "VER-4"); still = {w: wa.unpack(wa.load(f"{what}/{w}", B)) for w in ("calm", "gust")}; mov = with_lead(wa.unpack(wa.load(f"{what}/moving", B)), still["calm"]); R = bad_records(mov, MOVING); L = ["# Warning against moving ground, second try: judging part (new flights)", ""]
    T = [causes(z, j, K(n), "calm") for n, z, j, *_ in R]; hit = np.array([wa.found(t, q[5]) for t, q in zip(T, R)]); old = np.array([wa.found(arrows(z, j, FORM["arrows"]), t0) for _, z, j, _, _, t0 in R]); v = np.array([q[3] for q in R])
    L += ["| Mark | Result | the arrows alone |", "|---|---|---|"] + [f"| G1, fits over {wa.STEP[m]:g} s | {hit[v == m].sum()} of {(v == m).sum()}, {100 * hit[v == m].mean():.1f} % | {100 * old[v == m].mean():.1f} % |" for m in wa.STEP]
    for w, q in still.items():
        H = sum(len(z["short"][0]) for _, z in q) * DT / 3600; a, b = ({n: wa.raisings(f(n, z)) for n, z in q} for f in (lambda n, z: causes(z, 0, K(n), w), lambda n, z: np.sort(arrows(z, 0, FORM["arrows"])))); n = sum(map(len, a.values()))
        L.append(f"| G2, {w} | {n} false alarms in {H:.2f} h, {n / H:.2f} an hour | {sum(map(len, b.values()))} |"); L += [f"<!-- {x}: {t.tolist()} -->" for x, t in a.items() if len(t)]
    L += ["", "| Ground | Share | Found, 0.5 s | Found, 2 s |", "|" + "---|" * 4] + [f"| {s[0]} | {100 * s[2]:.0f} % | " + " | ".join(f"{sum(x)} of {len(x)}" if (x := [h for h, q in zip(hit, R) if q[2] == j and q[3] == m]) else "-" for m in wa.STEP) + " |" for j, s in enumerate(MOVING)]
    L += ["", "Missed:"] + [f"- {n}, {MOVING[j][0]} {100 * MOVING[j][2]:.0f} %, fits over {wa.STEP[m]:g} s: {x:.2f} m/s, bad from {t0:g} s, next cause {next(iter(t[t > t0]), None)}" for h, t, (n, z, j, m, x, t0) in zip(hit, T, R) if not h]
    print("\n".join(L)); (wf.OUT / "ground_warn2.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    if sys.argv[1] == "judge":
        judge(); raise SystemExit
    C, R, v, S = tune()
    for lim in (0, 1):
        print("at most", lim, "false alarms, calm and gusts each, in 2.2 h each"); [print(*q) for q in best(C, v, lim)]
