"""Marks C2 to C5 of results/anchors/PASS_MARKS.md and a preview of C6 (the decision is the locked scorer's). Nothing is flown: logged or synthetic inputs go through the filter again.

Usage: python anchor_study.py surveys|dev [--workers 4]
       python anchor_study.py flights SET [--only NAMES.txt] [--attack] [--forms "round 12;two steps"] [--workers 4]        --attack: the exam's injected wrong matches on top of the flights' own VIO error
"""
import argparse
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import replay                                                                   # first: sets the path to sim/s0
import nav_system_v15anchors, nav_system_r12                                     # noqa: E401
import evaluate_gauntlet as eg
from dataclasses import replace
from estimator import run_filter

ROOT = Path(__file__).resolve().parents[1]
BASE, GATES = nav_system_r12.FILTER, nav_system_r12.GATES
S1_WANDER = (1.5 * (0.5 * 2 / 120) ** 0.5, 0.015 * (0.5 * 2 / 120) ** 0.5)         # chain.Vio: 1.5 deg and 1.5 %, half of the variance wandering with 120 s
FORMS = {"round 12": {}, "no anchors": dict(anchor_gate=0.0), "spread": dict(anchor_exact="spread"), "bounded": dict(anchor_exact="bounded"),
         "spec + gate": dict(anchor_exact="spread", anchor_wander=S1_WANDER, anchor_gate=17.0),
         "two steps": dict(anchor_exact="spread", anchor_wander=S1_WANDER, anchor_gate=17.0, anchor_doubt=6.0)}
FORMS["strict doubt"] = dict(FORMS["two steps"], anchor_doubt_wander=False)
FORMS["variant 7"], FORMS["scale only"] = dict(theta_rw_deg_per_sqrt_s=0.065, scale_rw_per_sqrt_s=0.0016), dict(scale_rw_per_sqrt_s=0.0016)      # entry 5
FORMS["strict doubt, 120 s"] = dict(FORMS["strict doubt"], anchor_max_s=120.0)


def survey(a):
    seed, name = a
    sys.path.insert(0, str(ROOT / "sim" / "s0" / "ext"))
    import height_ceiling as hc
    import replay_flight as rf
    why, make = [], rf.make_filter

    def watched(*q, **k):
        f = make(*q, **k); step = f.step
        f.step = lambda r: (lambda o: (why.append(o["reason"]), o)[1])(step(r))
        return f
    rf.make_filter = watched
    try:
        pl, e, _ = hc.fly(100, 10, 0.5, hc.NOISE_M, seed, FORMS[name])
    finally:
        rf.make_filter = make
    return name, seed, why.count("anchor_alarm"), 100 * (pl < 15).mean(), e.max(), int(((e > 15) & (pl < 15)).sum()), int((e > pl).sum())


def score(rows, truth, init, sigma, cfg):
    o = run_filter(rows, init, sigma, cfg, GATES)
    e = np.array([np.hypot(q["est_x"] - a, q["est_y"] - b) for q, (a, b) in zip(o, truth)]); pl = np.array([q["pl"] for q in o])
    return pl < 15, e, pl, sum(q["reason"] == "anchor_alarm" for q in o)


def flight(a):
    path, attack = a
    m, rows, z = replay.rows(path); T = np.stack([z["true_x"], z["true_y"]], 1).astype(float); t = [r["t"] for r in rows]
    assert not m.get("lock") and np.diff(t).max() <= 2.5
    if m["map_info"]["status"] != "certified":
        rows = [dict(r, v2_reason="map_uncertified") for r in rows]
    kinds, out = {"natural": rows}, {}
    if attack:
        rng, even = np.random.default_rng([eg.INJ_SEED, m["seed"], len(rows)]), [dict(r, t=0.5 * i) for i, r in enumerate(rows)]          # the generator counts frames from t = 0
        kinds.update({k: [dict(r, t=q) for r, q in zip(eg.inject(even, n, rng), t)] for k, n in eg.INJECT.items()})
    for name, over in FORMS.items():
        cfg = replace(BASE, map_bias_bound_m=nav_system_r12.map_bound(m["map_info"]), **over)
        for k, rw in kinds.items():
            if k != "natural" and name == "no anchors":
                continue
            h, e, pl, alarms = score([dict(r) for r in rw], T, m["init_xy"], m["init_sigma_m"], cfg)
            sv = z["phase"] == 6
            out[name, k] = (100 * h[sv].mean() if sv.any() else np.nan, 100 * h.mean(), int((h & (e > 15)).sum()), int((e > pl).sum()), alarms)
    return Path(path).stem, out


def dev(a):
    import json
    site, path = a
    rows, info, rng = eg.load(Path(path) / "frames.csv"), eg.map_info(site), np.random.default_rng([eg.INJ_SEED, int(path[-3:]), len(site)])
    kinds, out = {"natural": rows, **{k: eg.inject(rows, n, rng) for k, n in eg.INJECT.items()}}, {}
    for name in FORMS:
        if name == "no anchors":
            continue
        cfg = replace(BASE, map_bias_bound_m=nav_system_r12.map_bound(info), **FORMS[name])
        for k, rw in kinds.items():
            fr = eg.hide_truth(rw)
            if info["status"] != "certified":
                fr = [dict(f, v2_reason="map_uncertified") for f in fr]
            h, e, pl, alarms = score(fr, [(r["true_x"], r["true_y"]) for r in rows], (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, cfg)
            out[name, k] = (int(h.sum()), len(h), int((h & (e > 15)).sum()), int((e > pl).sum()), alarms)
    return site, out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("surveys", "flights", "dev")); ap.add_argument("set", nargs="?")
    ap.add_argument("--only"); ap.add_argument("--attack", action="store_true"); ap.add_argument("--forms", help="only these, semicolon separated")
    ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    for n in [n for n in FORMS if a.forms and n not in a.forms.split(";")]:
        del FORMS[n]                                                            # before the workers start
    with Pool(a.workers) as pool:
        if a.what == "surveys":
            R = pool.map(survey, [(s, n) for n in FORMS for s in range(10)], chunksize=1)
            print("| Anchors | False alarms, seeds 0-2 / 3-9 | Available, mean / worst flight | Worst error | Hazardous / misleading |\n|---|---|---|---|---|")
            for n in FORMS:
                q = [r for r in R if r[0] == n]
                print(f"| {n} | {sum(r[2] for r in q if r[1] < 3)} / {sum(r[2] for r in q if r[1] >= 3)} | {np.mean([r[3] for r in q]):.1f} / {min(r[3] for r in q):.1f} % | {max(r[4] for r in q):.1f} m | {sum(r[5] for r in q)} / {sum(r[6] for r in q)} |")
        elif a.what == "flights":
            P = sorted((ROOT / "results" / "closed_loop" / a.set).glob("*.json")); keep = Path(a.only).read_text().split() if a.only else None
            R = pool.map(flight, [(str(p), a.attack) for p in P if keep is None or p.stem.split("_")[0] in keep], chunksize=1)
            print(f"{a.set}: {len(R)} flights\n| Anchors | Healthy, survey / all | Flights with an alarm (alarms) | Hazardous (flights) | Misleading (flights) |\n|---|---|---|---|---|")
            for n in FORMS:
                g = np.array([o[n, "natural"] for _, o in R], float)
                print(f"| {n} | {np.nanmean(g[:, 0]):.1f} / {g[:, 1].mean():.1f} % | {(g[:, 4] > 0).sum()} ({g[:, 4].sum():.0f}) | {g[:, 2].sum():.0f} ({(g[:, 2] > 0).sum()}) | {g[:, 3].sum():.0f} ({(g[:, 3] > 0).sum()}) |")
                if n != "round 12" and (g[:, 2] > 0).any():
                    print("    hazardous at", [(p, o[n, "natural"][2]) for p, o in R if o[n, "natural"][2]])
            if a.attack:
                print("\nInjected, hazardous outputs (flights):\n| Anchors | " + " | ".join(eg.INJECT) + " |\n|" + "---|" * (len(eg.INJECT) + 1))
                for n in [q for q in FORMS if q != "no anchors"]:
                    print(f"| {n} | " + " | ".join(f"{sum(o[n, k][2] for _, o in R)} ({sum(o[n, k][2] > 0 for _, o in R)})" for k in eg.INJECT) + " |")
        else:
            import json
            lock = json.loads(eg.LOCK.read_text())["sites"]; ter = {s: m["terrain"] for s, m in lock.items() if m["split"] == "dev"}
            R = pool.map(dev, [(s, str(p)) for s in ter for p in sorted((eg.GAUNTLET / s).glob("loop*")) if (p / "metrics.json").exists()], chunksize=1)
            print("| Anchors | Available, dev | Natural hazardous / misleading | " + " | ".join(eg.INJECT) + " | Sum |\n|" + "---|" * (len(eg.INJECT) + 4))
            for n in [q for q in FORMS if q != "no anchors"]:
                S = {}; [S.setdefault(s, []).append(o[n, "natural"]) for s, o in R]
                av = np.mean([np.mean([sum(x[0] for x in S[s]) / sum(x[1] for x in S[s]) for s in S if ter[s] == c]) for c in {ter[s] for s in S}])
                j = Counter({k: sum(o[n, k][2] for _, o in R) for k in eg.INJECT}); nat = np.array([o[n, "natural"] for _, o in R])
                print(f"| {n} | {100 * av:.2f} % | {nat[:, 2].sum()} / {nat[:, 3].sum()} | " + " | ".join(str(j[k]) for k in eg.INJECT) + f" | {sum(j.values())} |")


if __name__ == "__main__":
    main()
