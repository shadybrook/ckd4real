"""Try the level of nav_system_motion1.py on the planted-speed runs of weather_motion.py and on flights without a planted speed. Marks: results/weather/PASS_MARKS.md, "level against silent odometry errors".
The term only adds to the level afterwards, so round 12 runs once per run and every form is worked out from its time, use of matches, level and error (kept in the ignored work folder).
Usage: python weather_motion_fix.py cache [--fresh] | tune | final V GRACE (add --fresh for the fresh starts)"""
import json
import sys
from multiprocessing import Pool

import weather_motion as wm
import weather_vio as wv
import weather_fly as wf
import evaluate_gauntlet as eg
import nav_system_motion1 as m1
import numpy as np

WORK, FRESH, TUNE = wf.OUT.parent.parent / "data" / "swarm_work", 20261227, ("VER-1", "VER-2")
SPEEDS, GRACES = (0.1, 0.2, 0.5), (0, 2, 5, 10, 15, 20, 30)
if "--fresh" in sys.argv:
    wm.SEED = FRESH
CACHE = WORK / f"motion_fix_{wm.SEED}.npz"


def job(a):
    name, k, ground, c, infos = a; t = c["t"].astype(float); inc = np.diff(np.stack([c["odo_x"], c["odo_y"]], 1).astype(float), axis=0); R = []

    def one(rows, info):
        out = wv.navigate(rows, info); m, pl, _, e = wv.measure(rows, out); return m, np.array([t, [o["used"] for o in out], pl, e], np.float64)
    for bound, info in infos.items():
        head = dict(name=name, ground=ground, bound=bound, k=k); R.append((dict(head, speed=0.0, sec=0), one(wv.rows_of(c, inc), info)[1]))
        for j, (i0, w) in enumerate(wm.draws(k, t)):
            for sec in wm.LENGTHS:
                for v in wm.SPEEDS:
                    bad, _ = wm.moved(inc, t, i0, sec, v, w); m, x = one(wv.rows_of(c, bad), info); q = dict(head, speed=v, sec=sec, start=j, t0=float(t[i0])); R.append((q, x))
                    if m["far"]:                                                 # counted beside it: without matches where the filter's own prediction is over 60 m off
                        R.append((dict(q, near=True), one(wv.near(c, bad, info)[0], info)[1]))
    return R


def cache():
    with Pool(4) as pool:
        R = [r for q in pool.imap(job, wm.jobs()) for r in q]
    np.savez_compressed(CACHE, head=json.dumps([h for h, _ in R]), n=[x.shape[1] for _, x in R], x=np.concatenate([x for _, x in R], 1)); print(CACHE.name, len(R), "runs")


def planted():
    z = np.load(CACHE); at = np.r_[0, np.cumsum(z["n"])]; x = z["x"]; return [(h, x[:, a:b]) for h, a, b in zip(json.loads(str(z["head"])), at, at[1:])]


def joint(level):
    """Flights with everything at once (results/india_real of gnss-denied at 10d6d6d, places VER-* only), as stored by the software that flew them."""
    R = []
    for p in sorted((WORK / "india_real" / level).glob("VER-*.npz")):
        z = np.load(p)
        for q in z.files:
            if q.endswith("/rows"):
                r = z[q]; R.append((dict(name=q.split("/")[0], k=int(q.split("/")[1]), ground=level, bound="main", speed=0.0, sec=0), np.array([r[:, 0], r[:, 6], r[:, 5], np.hypot(r[:, 3] - r[:, 1], r[:, 4] - r[:, 2])])))
    return R


def count(R, v, g):
    o = dict(runs=len(R), frames=0, trusted=0, hmi=0, mi=0, bad=0, mibad=0, worst=0.0)
    for _, (t, u, pl, e) in R:
        pl = pl + np.array(m1.extra(t, u, v, g)); a = pl < eg.ALERT_M; h, m = int((a & (e > eg.ALERT_M)).sum()), int((e > pl).sum())
        o["frames"] += len(t); o["trusted"] += int(a.sum()); o["hmi"] += h; o["mi"] += m; o["bad"] += h > 0; o["mibad"] += m > 0; o["worst"] = max(o["worst"], float(e[a].max()) if a.any() else 0.0)
    return o


def table(blocks):
    P, J, inside = planted(), {q: joint(q) for q in ("day", "hard")}, lambda R: [r for r in R if r[0]["name"].split("_")[0] in blocks]; sets = {}
    for b in ("main", "check"):
        sets[f"planted {b}"] = inside([r for r in P if r[0]["bound"] == b and r[0]["sec"] and "near" not in r[0]]); sets[f"near {b}"] = inside([r for r in P if r[0]["bound"] == b and "near" in r[0]]); sets[f"clear {b}"] = inside([r for r in P if r[0]["bound"] == b and r[0]["ground"] == "clear" and not r[0]["sec"]])
        sets[f"water {b}"] = inside([r for r in P if r[0]["bound"] == b and r[0]["ground"] != "clear" and not r[0]["sec"]])
    return dict(sets, **{q: inside(R) for q, R in J.items()})


def line(S, v, g):
    C = {q: count(R, v, g) for q, R in S.items()}; B = {q: count(R, 0.0, 0) for q, R in S.items()} if (v, g) != (0.0, 0) else C; pc = lambda c: 100 * c["trusted"] / max(c["frames"], 1); loss = {q: pc(B[q]) - pc(C[q]) for q in S}
    s = lambda x, *q: sum(C[p][x] for p in q); free = ("clear main", "clear check", "day", "hard")
    r = dict(v=v, grace=g, hmi=s("hmi", "planted main", "planted check", "near main", "near check"), mi_main=C["planted main"]["mi"], mi_check=C["planted check"]["mi"], worst=max(C["planted main"]["worst"], C["planted check"]["worst"]), loss={q: loss[q] for q in S if not q.startswith("near")}, free={q: (C[q]["hmi"], C[q]["mi"]) for q in free})
    print(f"| {v} | {g} | {C['planted main']['hmi']} ({C['planted main']['bad']}) / {C['planted check']['hmi']} ({C['planted check']['bad']}) | {C['near main']['hmi']} / {C['near check']['hmi']} | {r['mi_main']} ({C['planted main']['mibad']}) / {r['mi_check']} ({C['planted check']['mibad']}) | {r['worst']:.1f} | "
          + " | ".join(f"{pc(C[q]):.1f} (-{loss[q]:.2f})" for q in (*free, "water main", "planted main")) + " | " + ", ".join(f"{a}/{b}" for a, b in r["free"].values()) + " |", flush=True); return r


HEAD = "| v, m/s | grace, s | Hazardous (runs), 4 m / check bound | the same without far matches | Misleading (runs) | Largest error when trusted, m | " + " | ".join(f"Trusted %, {q}" for q in ("clear 4 m", "clear check", "day", "hard", "water 4 m", "planted 4 m")) + " | Hazardous/misleading without planted speed: clear 4 m, clear check, day, hard |\n|" + "---|" * 13

if __name__ == "__main__":
    if sys.argv[1] == "cache":
        cache()
    elif sys.argv[1] == "tune":
        S = table(TUNE); print(f"Tuning part {', '.join(TUNE)}, starts {wm.SEED}: {len(S['planted main'])} runs per bound, {len(S['clear main'])} clear flights, {len(S['day'])} day, {len(S['hard'])} hard\n\n{HEAD}"); line(S, 0.0, 0); R = [line(S, v, g) for v in SPEEDS for g in GRACES]
        ok = [r for r in R if not r["hmi"] and all(r["loss"][q] <= 0.8 for q in r["free"]) and not any(map(sum, r["free"].values()))]; b = min(ok, key=lambda r: (r["mi_main"] + r["mi_check"], max(r["loss"][q] for q in r["free"]))) if ok else None
        print(f"\n{len(ok)} of {len(R)} forms pass on this part. Chosen: " + (f"v {b['v']} m/s, grace {b['grace']} s" if b else "none"))
    else:
        S = table(wf.BLOCKS + type(wf.BLOCKS)(q for q in ("VER-5", "VER-7", "VER-8"))); print(f"All flights, starts {wm.SEED}: {len(S['planted main'])} runs per bound, {len(S['clear main'])} clear, {len(S['day'])} day, {len(S['hard'])} hard\n\n{HEAD}"); line(S, 0.0, 0); line(S, float(sys.argv[2]), float(sys.argv[3]))
