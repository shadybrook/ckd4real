"""Weak matches as witnesses against round 12, with the locked scorer's functions. Usage: python witness_eval.py dev | random [--workers N]"""
import argparse
import json
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
import nav_system as nav
from evaluate_v2 import load
from seq_surfaces import dev_sites
from strip_eval import SWARM, npz_rows
from witness import watch


def pair(rows, info):
    """(round 12, with witnesses): [available, hazardous, misleading] each, from one run of the filter."""
    vis = eg.hide_truth(rows); vis = vis if info["status"] == "certified" else [dict(f, v2_reason="map_uncertified") for f in vis]; a = nav.navigate(vis, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, info); b = watch(vis, a, nav.GATES); r = []
    assert all(x["est_x"] == y["est_x"] and x["est_y"] == y["est_y"] and x["used"] == y["used"] and y["pl"] >= x["pl"] for x, y in zip(a, b))
    e = np.array([np.hypot(o["est_x"] - f["true_x"], o["est_y"] - f["true_y"]) for o, f in zip(a, rows)])
    for o in (a, b):
        pl = np.array([q["pl"] for q in o]); ok = pl < eg.ALERT_M; r.append([int(ok.sum()), int((ok & (e > eg.ALERT_M)).sum()), int((e > pl).sum())])
    return r


def flight(rows, info, k, name):
    rng = np.random.default_rng([eg.INJ_SEED, k, len(name)]); nat = pair(rows, info); att = [pair(eg.inject(rows, s, rng), info) for s in eg.INJECT.values()]
    return dict(site=name, frames=len(rows), nat=nat, hmi=[[q[v][1] for q in att] for v in (0, 1)])


def job(a):
    kind, name, k, bound = a
    if kind == "dev":
        return flight(load(eg.GAUNTLET / name / f"loop{k:03d}" / "frames.csv"), eg.map_info(name), k, name)
    z = np.load(SWARM / "wave1" / f"{name}.npz"); return flight(npz_rows(z, str(k)), dict(status="certified", map_bias_bound_m=bound), k, "r000")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["dev", "random"]); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    if a.what == "dev":
        J = [("dev", s, k, None) for s in dev_sites() for k in range(6)]
    else:
        S = [json.loads(p.read_text()) for p in sorted((SWARM / "wave2_strips").glob("r*.json"))]; J = [("random", d["site"], q["k"], d["map_bound_m"]) for d in S if d.get("map_status") == "certified" and "error" not in d for q in d["flights"]]
    with Pool(a.workers) as pool:
        R = pool.map(job, J, chunksize=1)
    names = sorted({r["site"] for r in R}) if a.what == "dev" else sorted({j[1] for j in J}); by = {s: [r for r, j in zip(R, J) if j[1] == s] for s in names}; terrain = json.loads(eg.LOCK.read_text())["sites"]
    print(f"{len(R)} flights\n\n| | Available | Hazardous / misleading | " + " | ".join(eg.INJECT) + " | Sum |\n|" + "---|" * (len(eg.INJECT) + 4))
    for v, t in enumerate(("round 12", "with witnesses")):
        av = {s: sum(r["nat"][v][0] for r in q) / sum(r["frames"] for r in q) for s, q in by.items()}; I = np.sum([r["hmi"][v] for r in R], 0)
        if a.what == "dev":
            C = {}; [C.setdefault(terrain[s]["terrain"], []).append(x) for s, x in av.items()]; m = np.mean([np.mean(x) for x in C.values()])
        else:
            m = np.mean(list(av.values()))
        print(f"| {t} | {100 * m:.2f} % | {sum(r['nat'][v][1] for r in R)} / {sum(r['nat'][v][2] for r in R)} | " + " | ".join(map(str, I)) + f" | {I.sum()} |")
    D = [(100 * (sum(r["nat"][1][0] - r["nat"][0][0] for r in q)) / sum(r["frames"] for r in q), sum(sum(r["hmi"][1]) - sum(r["hmi"][0]) for r in q), s, sum(sum(r["hmi"][0]) for r in q)) for s, q in by.items()]
    d = np.array([x[0] for x in D]); print(f"\nPer site: available {d.mean():+.2f} points (+- {1.96 * d.std() / len(d) ** 0.5:.2f}), worst {min(D)[2]} {min(D)[0]:+.1f}; attack hazards fewer at {sum(x[1] < 0 for x in D)} sites, more at {sum(x[1] > 0 for x in D)}")
    if a.what == "dev":
        print("\n| Site | Available, change | Attacks before -> after |\n|---|---|---|\n" + "\n".join(f"| {s} | {x:+.1f} | {b} -> {b + y} |" for x, y, s, b in sorted(D, key=lambda q: q[1])))


if __name__ == "__main__":
    main()
