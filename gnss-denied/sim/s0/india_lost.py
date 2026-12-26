"""Losses over Indian ground (results/recovery/THIRD.md): the flights of india_real.py, but the filter starts 100 to 300 m off and says so (125 m, 1 sigma), as in recover_sim.py. With and without the way back (way_back.py).
Nothing of india_real.py is changed: the filter handed to it takes the last picture of the front end and searches with it before its own step. Development blocks only.
Usage: python india_lost.py fly found|none [--blocks VER-5 ...] [--workers 4] | score"""
import argparse
import json
import math
import shutil
import sys
import time
from dataclasses import replace
from multiprocessing import Pool
from types import SimpleNamespace

import numpy as np

import india
import india_real as R
import frontend
import sites
import way_back
from frontend import V2
from gates import stage1

online = sys.modules["online"]; OUT, FAR_M, SIGMA_M, HOW = R.OUT, (100.0, 300.0), 125.0, "found"; last, made = {}, {}
work = india.WORK.parent / "swarm_work_lost"; R.H.WORK = work; sites.SITES_DIR = frontend.SITES_DIR = work / "sites"     # its own folder: the other Indian runs clear theirs


class Front(R.chain.FrontEnd):
    def fix(self, img, c, r):
        last.update(front=self, img=img, c=np.asarray(c, float), r=r); return super().fix(img, c, r)


def search(front):
    """way_back.Recovery for the front end that flies (px4/chain.py)."""
    return way_back.Recovery(SimpleNamespace(k=1.0, cam=front.cam, sizes=R.chain.PATCH_SIZES, m=SimpleNamespace(map_tex=front.s.map_tex, map_dem=front.s.map_dem)))


class Lost(online.OnlineFilter):
    def __init__(self, xy, sigma, info):
        rng = np.random.default_rng([20261226, made["k"]]); far, a = rng.uniform(*FAR_M), rng.uniform(0, 2 * math.pi); keep = online.FILTER; online.FILTER = replace(keep, way_back=HOW == "found")
        try:
            super().__init__(np.asarray(xy) + far * np.array([math.cos(a), math.sin(a)]), SIGMA_M, info)
        finally:
            online.FILTER = keep
        made.update(far=far, flt=self, found=[], strips=[], ms=[]); self.help, self.i = None, 0

    def step(self, f):
        self.i += 1
        if HOW == "found":
            self.help = self.help or search(last["front"]); S = self.help.strip; odo = np.array([f["odo_x"], f["odo_y"]]); n = len(S.log)
            if f.get("odo_lost"):                                                # no odometry, no strip: everything noted so far hangs on it
                S.fly(odo, 0.0)
            elif f["v2_reason"] != "no_picture":
                t0 = time.perf_counter(); f = self.help(self.i, last["img"], last["c"], last["r"], odo, math.sqrt(float(np.linalg.eigvalsh(self.P[0:2, 0:2]).max())), f); made["ms"].append(1000 * (time.perf_counter() - t0))
            made["strips"] += [(self.i - 1, float(q[1]), float(q[2]), float(q[3])) for q in S.log[n:]]
        o = super().step(f)
        if o["reason"] == "found":
            made["found"].append((self.i - 1, o["est_x"], o["est_y"]))
        return o


def one(a):
    how, job = a; globals()["HOW"] = how; R.chain.FrontEnd, R.OnlineFilter = Front, Lost; made.clear(); made["k"] = job[1]; w, r, z = R.fly(job); p = r[:, 1:3]; d = lambda q: round(float(np.hypot(q[1] - p[q[0], 0], q[2] - p[q[0], 1])), 1)
    return dict(w, start_m=round(made["far"]), found=[(q[0], d(q)) for q in made["found"]], strips=[(q[0], d(q), round(q[3], 2)) for q in made["strips"]], ms=[round(float(x), 1) for x in np.percentile(made["ms"], [50, 95, 100])] if made["ms"] else None), r, z


def fly(how, blocks, workers):
    H = R.H; india.SITES.update(H.SETS["dev"]); shift = R.offsets(); t0 = time.time()
    for site, s in H.SETS["dev"].items():
        if site != "veraval":
            H.link(site)
        for b in s["blocks"]:
            d = OUT / f"day_lost_{how}"; p = d / f"{b}.npz"
            if p.exists() or (blocks and b not in blocks):
                continue
            jobs = [j for j in H.build(site, b, 100)[0] if shift.get((b, *j[0].split("_")[1:3]), 9.9) <= R.LIMIT_M]
            if not jobs:
                continue
            with Pool(workers) as pool:
                Q = pool.map(one, [(how, (n, k, "day", i, None)) for n, k, _, i in jobs], chunksize=1)
            d.mkdir(parents=True, exist_ok=True); np.savez_compressed(p, **{f"{w['name']}/{w['k']}/{x}": v for w, r, z in Q for x, v in (("rows", r), ("reason", z))}); p.with_suffix(".json").write_text(json.dumps([w for w, _, _ in Q], indent=0)); print(f"{how} {b}: {len(Q)} flights, {time.time() - t0:.0f} s", flush=True)
    shutil.rmtree(work, ignore_errors=True)


def score():
    print("| Way back | Block | Flights | Found the way back | at most (m off) | Strips decided / over the limit / of these over 10 m off | Trusted at some time | Trusted time | Hazardous / misleading | Error at the end, median |\n|" + "---|" * 10)
    for how in ("none", "found"):
        P = sorted((OUT / f"day_lost_{how}").glob("*.npz")); T = []
        for p in P:
            z = np.load(p); T.append((p.stem, [(w, z[f"{w['name']}/{w['k']}/rows"]) for w in json.loads(p.with_suffix(".json").read_text())]))
        for b, Q in [*T, ("all", sum((q for _, q in T), []))] if T else []:
            M = [R.measure(r) for _, r in Q]; S = lambda q: sum(m[q] for m in M); F = [w["found"] for w, _ in Q]; D = [s for w, _ in Q for s in w["strips"]]; W = [s for s in D if s[2] > 1.0]; end = [float(np.hypot(r[-1, 3] - r[-1, 1], r[-1, 4] - r[-1, 2])) for _, r in Q]
            print(f"| {how} | {b} | {len(Q)} | {sum(bool(f) for f in F)} | {max((f[1] for q in F for f in q), default=math.nan):.1f} | {len(D)} / {len(W)} / {sum(s[1] > 10 for s in W)} | {sum(m['trusted'] > 0 for m in M)} | {100 * S('trusted') / S('frames'):.1f} % | {S('hazardous')} / {S('misleading')} | {np.median(end):.1f} m |")
        ms = [w["ms"] for _, q in T for w, _ in q if w["ms"]]
        if ms:
            print(f"\nTime of one wide search here, one core: median {np.median([m[0] for m in ms]):.0f} ms, longest {max(m[2] for m in ms):.0f} ms\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("fly", "score")); ap.add_argument("how", nargs="?", choices=("found", "none"), default="found"); ap.add_argument("--blocks", nargs="+"); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    fly(a.how, a.blocks, a.workers) if a.what == "fly" else score()
