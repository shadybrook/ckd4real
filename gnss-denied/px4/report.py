"""Tables from results/closed_loop/. Usage: python report.py exam|vertical|control|bias|bias_control|attack|shadow|follow:<set> [...]"""
import json
import math
import sys

import numpy as np

import chain                                                                    # noqa: F401  (path)
import evaluate_gauntlet as eg
import nav_system
from evaluate_v2 import load
from flight import PHASES, summarise
from gates import stage1

OUT = eg.ROOT / "results" / "closed_loop"


def flights(name):
    return [(p, json.loads(p.read_text())) for p in sorted((OUT / name).glob("*.json"))]


def fmt(x, n=1):
    return "–" if x is None else f"{x:.{n}f}"


def holds(name):
    fl, bad = flights(name), 0
    print(f"\n### {name}: {len(fl)} flights\n\n| Site | Seed | Max distance from commanded point, hold / survey (m) | PL median / max (m) | Filter error median / max (m) | Healthy, hold / survey | Hazardous | Misleading | Outcome |\n|---|---|---|---|---|---|---|---|---|")
    tot = dict(hmi=0, mi=0, frames=0, within=0)
    for _, o in fl:
        h, s = o.get("hold"), o.get("survey") if isinstance(o.get("survey"), dict) else None
        if h is None:
            print(f"| `{o['site']}` | {o['seed']} | | | | | | | {o['outcome']} |"); continue
        ph = [x for x in (h, s) if x]
        hmi, mi = sum(x["hmi"] for x in ph), sum(x["mi"] for x in ph)
        tot["hmi"] += hmi; tot["mi"] += mi; tot["frames"] += sum(x["frames"] for x in ph)
        ok = h["max_dist"] <= 15 and h["seconds"] >= 299; tot["within"] += ok
        print(f"| `{o['site']}` | {o['seed']} | {h['max_dist']:.1f} / {fmt(s and s['max_dist'])} | {np.median([x['pl_median'] for x in ph]):.1f} / {max(x['pl_max'] for x in ph):.1f} | "
              f"{np.median([x['err_median'] for x in ph]):.1f} / {max(x['err_max'] for x in ph):.1f} | {100 * h['healthy']:.0f}% / {fmt(s and 100 * s['healthy'], 0)}% | {hmi} | {mi} | {o['outcome']} |")
    print(f"\n{tot['within']} of {len(fl)} held within 15 m for 5 min; {tot['hmi']} hazardous and {tot['mi']} misleading outputs in {tot['frames']}")


def follow(name):
    """Does PX4 follow our healthy fixes? Gap between PX4's position and our filter's while healthy, and longest time without a fix."""
    print("\n| Site | Seed | PX4 minus our filter, healthy frames: median / max (m) | PX4 error median / max (m) | Longest time not healthy (s) | Frames with a fix |\n|---|---|---|---|---|---|")
    for p, o in flights(name):
        z = np.load(p.with_suffix(".npz")); off = z["phase"] >= PHASES.index("hold"); ok = off & (z["pl"] < 15)
        gap, err = np.hypot(z["px4_x"] - z["est_x"], z["px4_y"] - z["est_y"]), np.hypot(z["px4_x"] - z["true_x"], z["px4_y"] - z["true_y"])[off]
        run = best = 0
        for q in ok[off]:
            run = 0 if q else run + 1; best = max(best, run)
        g = f"{np.median(gap[ok]):.1f} / {gap[ok].max():.1f}" if ok.any() else "–"
        print(f"| `{o['site']}` | {o['seed']} | {g} | {np.median(err):.1f} / {err.max():.1f} | {best / 2:.0f} | {100 * (z['source'][off] != '').mean():.0f}% |")


def attacks(name="attack"):
    print("\n| Site | Phase | Stuck (s) | Seed | Wrong fixes used | Max PL during (m) | Filter error max (m) | True distance: before / during / 60 s after (m) | Hazardous | Healthy before / during / after |\n|---|---|---|---|---|---|---|---|---|---|")
    for p, o in flights(name):
        a, z = o["attack"], np.load(p.with_suffix(".npz"))
        att, t, T = z["attacked"].astype(bool), z["t"], z["track"]
        if not att.any():
            print(f"| `{o['site']}` | {a['phase']} | {a['seconds']:.0f} | {o['seed']} | {o['outcome']} |"); continue
        t0, t1 = t[att][0], t[att][-1]
        e, pl = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"]), z["pl"]
        d = np.hypot(T[:, 1] - T[:, 4], T[:, 2] - T[:, 5])
        w = lambda q, lo, hi: q[0][(q[1] >= lo) & (q[1] <= hi)]                    # noqa: E731
        off = z["phase"] >= PHASES.index("hold")
        m = lambda q: fmt(float(q.max())) if len(q) else "–"                       # noqa: E731
        h = lambda q: f"{100 * (q < 15).mean():.0f}%" if len(q) else "–"           # noqa: E731
        D, P = (d, T[:, 0]), (pl, t)
        print(f"| `{o['site']}` | {a['phase']} | {a['seconds']:.0f} | {o['seed']} | {int((z['used'].astype(bool) & att).sum())} / {att.sum()} | {m(w(P, t0, t1))} | {e[off & (t >= t0)].max():.1f} | "
              f"{m(w(D, t0 - 25, t0))} / {m(w(D, t0, t1))} / {m(w(D, t1, t1 + 60))} | {int(((e > 15) & (pl < 15) & off).sum())} | {h(w(P, t0 - 25, t0 - .1))} / {h(w(P, t0, t1))} / {h(w(P, t1 + .1, t1 + 60))} |")


def shadow():
    """Our chain's errors in the PX4 flights against the exam's logged flights of the same sites."""
    print("\n| Site | Flights | Frames with a fix | Fix error median / 95% (m) | Healthy | Filter error when healthy median / 95% / max (m) | Hazardous |\n|---|---|---|---|---|---|---|")
    fl = flights("shadow")
    for site in dict.fromkeys(o["site"] for _, o in fl):
        for kind in ("exam", "shadow"):
            fe, n, e, pl, k = [], 0, [], [], 0
            if kind == "exam":
                for d in sorted((eg.GAUNTLET / site).glob("loop*")):
                    rows = load(d / "frames.csv"); k += 1
                    out = nav_system.navigate(eg.hide_truth(rows), (rows[0]["prior_x"], rows[0]["prior_y"]), 25.0, map_info=eg.map_info(site))
                    fe += [math.hypot(r["v2_est_x"] - r["true_x"], r["v2_est_y"] - r["true_y"]) for r in rows if stage1(r, nav_system.GATES)[0]]
                    n += len(rows); pl += [x["pl"] for x in out]; e += [math.hypot(x["est_x"] - r["true_x"], x["est_y"] - r["true_y"]) for x, r in zip(out, rows)]
            else:
                for p, o in fl:
                    if o["site"] == site:
                        z = np.load(p.with_suffix(".npz")); k += 1; ok = z["source"] != ""
                        fe += np.hypot(z["fix_x"] - z["true_x"], z["fix_y"] - z["true_y"])[ok].tolist(); n += len(ok)
                        pl += z["pl"].tolist(); e += np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"]).tolist()
            pl, e = np.array(pl), np.array(e); h = pl < 15
            q = "–" if not h.any() else f"{np.median(e[h]):.1f} / {np.percentile(e[h], 95):.1f} / {e[h].max():.1f}"
            print(f"| `{site}` {kind} | {k} | {100 * len(fe) / n:.0f}% | {np.median(fe):.1f} / {np.percentile(fe, 95):.1f} | {100 * h.mean():.0f}% | {q} | {int((h & (e > 15)).sum())} |")


if __name__ == "__main__":
    for q in sys.argv[1:]:
        if q.startswith("follow:"):
            follow(q[7:]); continue
        {"attack": attacks, "attack_lost": lambda: attacks("attack_lost"), "shadow": shadow}.get(q, lambda: holds(q))()
