"""Compare filter settings on the exam's DEV flights with the locked scorer's own functions. Diagnostic only.

Usage: python dev_grid.py [--flights DIR] 'name: {"field": value, ...}' ...   (overrides of the champion's FilterConfig)
"""
import argparse
import json
from collections import Counter
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import evaluate_gauntlet as eg
import nav_system as champ
from estimator import run_filter
from evaluate_v2 import load


def job(a):
    site, path, settings = a
    rows, out = load(Path(path) / "frames.csv"), []
    for over in settings:
        def navigate(frames, init, sig, map_info=None):
            if map_info["status"] != "certified":
                frames = [dict(f, v2_reason="map_uncertified") for f in frames]
            cfg = replace(champ.FILTER, map_bias_bound_m=float(map_info["map_bias_bound_m"]), **over)
            return run_filter(frames, init, sig, cfg, champ.GATES)
        sysm = SimpleNamespace(navigate=navigate)
        r, rng = eg.score_loop(sysm, rows, site), np.random.default_rng([eg.INJ_SEED, int(path[-3:]), len(site)])
        out.append((r, Counter({k: eg.score_loop(sysm, eg.inject(rows, n, rng), site)["hmi"] for k, n in eg.INJECT.items()})))
    return site, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("settings", nargs="+"); ap.add_argument("--flights", default=str(eg.GAUNTLET))
    a = ap.parse_args()
    names, S = zip(*[(x.split(":", 1)[0], json.loads(x.split(":", 1)[1])) for x in a.settings])
    lock = json.loads(eg.LOCK.read_text())["sites"]
    dev = [s for s, m in lock.items() if m["split"] == "dev"]
    with Pool(4) as pool:
        R = pool.map(job, [(s, str(p), S) for s in dev for p in sorted((Path(a.flights) / s).glob("loop*"))], chunksize=1)
    print("| Setting | Dev avail. | Natural HMI / MI | Injected: " + " / ".join(eg.INJECT) + " | Sum |\n|---|---|---|---|---|")
    av, hz = [], []
    for i, n in enumerate(names):
        cls, inj, hmi, mi = {}, Counter(), 0, 0
        for s, o in R:
            r, c = o[i]; q = cls.setdefault(lock[s]["terrain"], {}).setdefault(s, [0, 0])
            q[0] += r["available"]; q[1] += r["frames"]; inj += c; hmi += r["hmi"]; mi += r["mi"]
        hz.append(Counter({s: sum(sum(o[i][1].values()) for t, o in R if t == s) for s in dev}))
        av.append({s: x / y for v in cls.values() for s, (x, y) in v.items()})
        m = np.mean([np.mean([x / y for x, y in v.values()]) for v in cls.values()])
        print(f"| {n} | {100 * m:.2f}% | {hmi} / {mi} | {' / '.join(str(inj[k]) for k in eg.INJECT)} | {sum(inj.values())} |")
    print("injected by site: " + "; ".join(f"{s} " + "/".join(str(h[s]) for h in hz) for s in dev if max(h[s] for h in hz)))
    print("availability by site: " + "; ".join(f"{s} " + "/".join(f"{100 * v[s]:.0f}" for v in av) for s in dev if max(v[s] for v in av) > 0.004))


if __name__ == "__main__":
    main()
