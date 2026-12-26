"""What the warning against moving ground (weather_ground_alarm.py) costs in trusted time when the filter is told of it as of a lost odometry (odo_lost). Replay of the 48 clear Veraval flights with their stored matches, no pictures.
The filter is nav_system.py of branch gnss-denied at commit REV, unpacked into the ignored work folder; no file of it is changed. Usage: python weather_ground_cost.py"""
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent.parent; OUT = ROOT / "results" / "weather"; REV = "10d6d6d"; DIR = ROOT / "data" / "swarm_work" / "filter_odo_lost"
CASES, PLACES, STAND_S, SEED = ("no warning", "warnings of the calm records", "warnings of the gust records", "one false alarm of 11 s", "warning all the time from 20 s on"), 3, 11.0, 20261230


def job(a):
    name, k, c, info, bound, seen = a; import nav_system as system; import evaluate_gauntlet as eg
    t = c["t"].astype(float); num = [q for q in c if q in eg.VISIBLE or q.startswith(("fix_", "v2_", "prior_"))]; R = []
    base = [dict({q: (str(c[q][i]) if c[q].dtype.kind in "US" else None if np.isnan(c[q][i]) else float(c[q][i])) for q in num}, t=float(t[i]), odo_x=float(c["odo_x"][i]), odo_y=float(c["odo_y"][i])) for i in range(len(t))]
    init = float(c["prior_x"][0]), float(c["prior_y"][0]); rng = np.random.default_rng([SEED, k]); mark = lambda q: np.array([((q <= x) & (q > x - 10)).any() for x in t]) if len(q) else np.zeros(len(t), bool)
    L = [(0, np.zeros(len(t), bool)), (1, mark(seen["calm"])), (2, mark(seen["gust"]))] + [(3, (t >= s) & (t < s + STAND_S)) for s in 20 + (t[-1] - 65) * (np.arange(PLACES) + rng.uniform(size=PLACES)) / PLACES] + [(4, t >= 20)]
    for q, lost in L:
        rows = [dict({x: v for x, v in r.items() if x in eg.VISIBLE}, **({"odo_lost": True} if w else {})) for r, w in zip(base, lost)]; o = system.navigate(rows, init, eg.INIT_SIGMA_M, map_info=info)
        pl = np.array([x["pl"] for x in o]); err = np.hypot([x["est_x"] for x in o] - c["true_x"], [x["est_y"] for x in o] - c["true_y"]); av = pl < eg.ALERT_M; R.append((q, len(t), av.sum(), (av & (err > eg.ALERT_M)).sum(), (err > pl).sum(), lost.sum()))
    return bound, R


def main():
    import json
    import weather_ground_alarm as wa, weather_fly as wf                        # first with this branch's own modules
    chk = json.loads((OUT / "veraval_map_check.json").read_text()); J = []
    for b in wf.BLOCKS:
        for name, k, *_ in wf.prepare(b):
            seen = {w: wa.causes({m: np.load(wf.WORK / "ground_warn" / w / f"{name}_{k}.npz")[m] for m in wa.STEP}, 0, wa.FORM) for w in ("calm", "gust")}
            J += [(name, k, wf.stored(name, k), i, h, seen) for h, i in (("4 m", dict(status="certified", map_bias_bound_m=4.0)), ("map check", chk[name]))]
    L = ["| Map bound | Case | Trusted time | against no warning | Hazardous / misleading outputs | Steps told as lost |", "|" + "---|" * 6]
    with Pool(4, initializer=ready) as pool:
        R = pool.map(job, J, chunksize=2)
    for h in ("4 m", "map check"):
        T = [np.sum([r[1:] for b, q in R if b == h for r in q if r[0] == c], 0) for c in range(len(CASES))]; one = T[0][1] / T[0][0]
        for c, s in zip(CASES, T):
            extra = f"; {(one * s[0] - s[1]) / 2 / (48 * PLACES):.0f} s per alarm" if c == CASES[3] else ""; L.append(f"| {h} | {c} | {100 * s[1] / s[0]:.2f} % | {100 * (s[1] / s[0] - one):+.2f} points{extra} | {s[2]} / {s[3]} | {100 * s[4] / s[0]:.1f} % |")
    print("\n".join(L)); (OUT / "ground_warn_cost.md").write_text("# Trusted time lost to the warning against moving ground, 48 clear Veraval flights\n\n" + "\n".join(L) + "\n")


def ready():
    """Worker: forget this branch's modules and take those of REV."""
    for q in [q for q, m in sys.modules.items() if str(getattr(m, "__file__", "") or "").startswith(str(HERE)) and q not in ("__main__", "__mp_main__")]:
        del sys.modules[q]
    sys.path.insert(0, str(DIR / "gnss-denied" / "sim" / "s0")); import nav_system; assert str(DIR) in nav_system.__file__


if __name__ == "__main__":
    if not (DIR / REV).exists():
        DIR.mkdir(parents=True, exist_ok=True); top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, text=True).strip()
        a = subprocess.run(["git", "archive", REV, "gnss-denied/sim/s0"], cwd=top, capture_output=True, check=True); subprocess.run(["tar", "x", "-C", DIR], input=a.stdout, check=True); (DIR / REV).touch()
    main()
