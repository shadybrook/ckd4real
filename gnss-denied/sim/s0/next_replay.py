"""near_replay.py for whole systems side by side: in use (round 12), round 17 + lost, round 12 + near, round 17 + lost + near. Marks: results/near/ROUND18_MARKS.md. Usage: python next_replay.py early|india|wide|us [--attack N] [--pull] [--every N] [--workers 2]"""
import argparse
import importlib
from collections import defaultdict
from multiprocessing import Pool
from types import SimpleNamespace

import numpy as np

import loop
import near_replay as N

SYSTEMS = {"round 12 (in use)": "nav_system", "round 17 + lost": "nav_system_lost17", "round 12 + near": "nav_system_near1", "round 17 + lost + near": "nav_system_next1"}
N.near = SimpleNamespace(navigate=lambda q, start, sigma, info, system: importlib.import_module(system).navigate(q, start, sigma, info))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("sets", nargs="+"); ap.add_argument("--attack", type=int, default=0); ap.add_argument("--pull", action="store_true"); ap.add_argument("--every", type=int, default=1); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args(); early = ("VER-1", "VER-2", "VER-3", "VER-4"); forms = [dict(system=m) for m in SYSTEMS.values()]; J = []
    for w in a.sets:
        J += [(s, p, k, forms, a.attack) for s in ("day", "hard") for p, k, _, _ in loop.flights(f"results/india_real/{s}") if (p.split("/")[-1][:-4] in early) == (w == "early")] if w in ("early", "india") else [("13 areas", p, k, forms, a.attack) for p, k, _, _ in loop.flights("results/india_wide/flights")] if w == "wide" else [("us", str(p), forms, a.attack) for p in sorted(__import__("swarm_replay").WAVE.glob("r*.json"))]
    J = J[::a.every]; S = defaultdict(lambda: np.zeros((len(forms), len(N.PULLS), 5) if a.pull else (len(forms), 7)))
    with Pool(a.workers) as pool:
        for s, T in pool.imap_unordered(N.pulled if a.pull else N.one, J, chunksize=2):
            top = np.maximum(S[s][..., -1], T[..., -1]); S[s] += T
            if not a.pull:
                S[s][..., -1] = top
    for s, T in S.items():
        if a.pull:
            print(f"\n{s}: a false speed of the odometry nobody reports\n| System | Runs | with a hazardous output | Hazardous / misleading outputs | Trusted outputs |\n|---|---|---|---|---|"); [print(f"| {n} | {r[0]:.0f} | {r[1]:.0f} | {r[2]:.0f} / {r[3]:.0f} | {r[4]:.0f} |") for n, r in zip(SYSTEMS, T.sum(1))]
        else:
            print(f"\n{s}: {T[0, 0]:.0f} outputs\n| System | Trusted | Hazardous / misleading | Largest error while trusted | Seven attacks: hazardous | per 1,000 trusted |\n|---|---|---|---|---|---|"); [print(f"| {n} | {100 * r[1] / r[0]:.1f} % | {r[2]:.0f} / {r[3]:.0f} | {r[6]:.1f} m | {r[5]:.0f} | {1000 * r[5] / max(r[4], 1):.1f} |") for n, r in zip(SYSTEMS, T)]
