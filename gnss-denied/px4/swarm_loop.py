"""One shard of closed-loop flights over the random development sites: PX4 steered by our navigation where it has never flown.

Per site: fetch the imagery, certify the map, then S1's flight (250 m approach, GNSS off, confirming loop if needed, 5 min hover, 300 m survey), once per value of
--errors, with the same wind, noise and start. Default: a VIO velocity error of 0.05 m/s, S1's spec, one flight per site, because sites are the independent samples, not outputs. The logs hold
the truth and all filter inputs, so other filters and other VIO errors can be tried on them later (replay.py). Imagery is deleted afterwards.
Sites: those of set "wave" whose map was certified in wave 1, in one random order, so any finished part is a fair sample. Sealed sites are refused.
Usage: python swarm_loop.py --shard 0 --of 4 [--limit 20] [--workers 4] [--minutes 100] [--lock] [--only NAMES.txt]      (finished flights are skipped; run again to go on)
"""
import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "sim" / "s0"), str(ROOT / "data")]
os.environ["OPENCV_FOR_THREADS_NUM"] = "1"                                      # see sim/s0/swarm.py: a forked OpenCV pool can hang
import cv2                                                                      # noqa: E402

cv2.setNumThreads(1)
import multiprocessing as mp                                                    # noqa: E402

import numpy as np                                                              # noqa: E402

import certify_maps                                                             # noqa: E402
import fetch_sites as fs                                                        # noqa: E402
import sites                                                                    # noqa: E402

WORK = ROOT / "data" / "swarm_work" / "loop_sites"
sites.SITES_DIR = fs.OUT = WORK                                                 # before the modules that copy the path
import geo                                                                      # noqa: E402
import evaluate_gauntlet as eg                                                  # noqa: E402

geo.SITES = eg.SITES = WORK
import flight                                                                   # noqa: E402

OUT = ROOT / "results" / "closed_loop" / "random_sites"


def order():
    """Sites in flying order. Drawn once, seed fixed; only sites whose map wave 1 certified (an uncertified map means no fixes at all, by design)."""
    S = sorted((s for s in json.loads((ROOT / "data" / "random_sites.json").read_text())["sites"] if s["set"] == "wave"), key=lambda s: s["name"])
    ok = [s for s in S if json.loads((ROOT / "results" / "swarm" / "wave1" / f"{s['name']}.json").read_text()).get("map_status") == "certified"
          and json.loads((ROOT / "results" / "swarm" / "wave1" / f"{s['name']}.json").read_text()).get("flights")]
    return [ok[i] for i in np.random.default_rng(20261223).permutation(len(ok))]


def one(name, seed, v, kw, slot, slots):
    try:
        cv2.setNumThreads(1)
        r = flight.Flight(site=name, seed=seed, vio_bias=v, confirm=True, instance=slot, **kw).fly()
        flight.summarise(*r); flight.save(OUT / f"{name}_vio{round(100 * v):02d}", *r)
    finally:
        slots.put(slot)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, required=True); ap.add_argument("--of", type=int, required=True); ap.add_argument("--limit", type=int, default=1000)
    ap.add_argument("--errors", type=float, nargs="+", default=[0.05]); ap.add_argument("--short", action="store_true", help="smoke test: 20 s hover, no survey, not kept with the results")
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--minutes", type=float, default=1e9); ap.add_argument("--first-slot", type=int, default=0)
    ap.add_argument("--lock", action="store_true", help="with the ground lock, kept in random_sites_lock; random_sites was flown without")
    ap.add_argument("--only", help="file with site names")
    a = ap.parse_args(); kw = dict(lock=a.lock)
    global OUT
    if a.lock:
        OUT = OUT.with_name("random_sites_lock")
    only = Path(a.only).read_text().split() if a.only else None
    if a.short:
        OUT, kw = WORK.parent / "smoke", dict(kw, hold_s=20.0, survey=False)
    OUT.mkdir(parents=True, exist_ok=True)
    slots, t0, live = mp.Queue(), time.time(), {}
    for i in range(a.workers):
        slots.put(a.first_slot + i)

    def tidy():
        for n, ps in list(live.items()):
            if not any(p.is_alive() for p in ps):
                shutil.rmtree(WORK / n, ignore_errors=True); del live[n]
                print(f"{n} done, {(time.time() - t0) / 60:.0f} min", flush=True)
    for s in [s for s in order() if only is None or s["name"] in only][a.shard::a.of][:a.limit]:
        name = s["name"]; todo = [v for v in a.errors if not (OUT / f"{name}_vio{round(100 * v):02d}.json").exists()]
        if not todo:
            continue
        assert s["set"] == "wave", "sealed sites are not to be fetched or flown"
        slot = slots.get()                                                      # a worker is free: fetch the next site
        tidy()
        if time.time() - t0 > 60 * a.minutes:
            break
        try:
            fs.SITES[name] = (s["lon"], s["lat"], "random", "wave", "")
            fs.fetch_site(name, s["lon"], s["lat"], "random", "wave", ""); certify_maps.certify(name)
        except Exception as exc:
            print(f"{name} NOT FLOWN: {type(exc).__name__}: {exc}", flush=True); slots.put(slot); continue
        live[name] = []
        for i, v in enumerate(todo):
            slot = slot if i == 0 else slots.get()
            time.sleep(1.0)
            p = mp.Process(target=one, args=(name, 1000 + int(name[1:]), v, kw, slot, slots)); p.start(); live[name].append(p)
    for ps in live.values():
        for p in ps:
            p.join()
    tidy()
    print(f"SHARD FINISHED: {len(list(OUT.glob('*.json')))} flights in {OUT.name}, {(time.time() - t0) / 60:.0f} min", flush=True)


if __name__ == "__main__":
    main()
