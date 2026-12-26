"""Loop 1 of every development site flown again (gauntlet.py's own task) with photo AND heights read from the packed file by the unchanged navfix.py.
Compared with the stored flight of the same loop on today's map. Usage: python refly.py --flights DIR --patches DIR --work DIR --settings '{...}' --out F.json"""
import argparse
import json
import time
from multiprocessing import Pool
from pathlib import Path

import reader
import cv2

import gauntlet
import pack
from frontend import StableGround
from matcher_struct import edge_channels
from sites import GauntletSite
from study import compare, replay, total
from evaluate_v2 import load


def job(a):
    site, flights, patches, work, st = a
    s, t0 = GauntletSite(site), time.time()
    path = Path(work) / f"{site}.obmap"
    info = pack.pack_site(s, path, **st)
    m = reader.open_pack(path, info["id"])
    tex, feat, dem = s.map_tex.data, edge_channels(s.map_tex.data * reader.np.float32(255.0), s.res), s.map_dem
    p = GauntletSite(site)
    p.map_tex, p.map_dem = m.map_tex, m.map_dem
    p.summary = lambda: {}                                                       # it compares whole photos; not needed here
    gauntlet._cache.clear()
    gauntlet._cache[site] = p
    r = gauntlet.task((site, 1, work + "/flights", 1.0, [80.0, 70.0, 60.0], work + "/patches"))
    assert r[2] in ("ok", "skipped"), (Path(work) / "flights" / site / "loop001" / "error.txt").read_text()
    a, b = (Path(d) / site / "loop001" / "frames.csv" for d in (flights, work + "/flights"))
    full = replay(Path(patches) / site / "loop001.npz", a, tex, feat, StableGround(site), s.res)
    got = replay(Path(work) / "patches" / site / "loop001.npz", b, m.map_tex.data, m.feat, m.ground, s.res)
    assert [q["true_x"] for q in load(a)] == [q["true_x"] for q in load(b)]
    print(site, f"{time.time() - t0:.0f} s", flush=True)
    return dict(site=site, **compare(full, got), mb_per_km2=info["mb_per_km2"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for k in ("flights", "patches", "work", "out"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--settings", type=json.loads, default={})
    a = ap.parse_args()
    Path(a.work).mkdir(parents=True, exist_ok=True)
    with Pool(4, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
        R = pool.map(job, [(s, a.flights, a.patches, a.work, a.settings) for s in sorted(p.name for p in Path(a.patches).iterdir())], chunksize=1)
    T = total(R)
    Path(a.out).write_text(json.dumps(dict(setting=a.settings, total=T, sites=[{k: v for k, v in r.items() if k not in ("d", "err_full", "err_packed")} for r in R]), indent=1))
    print(json.dumps(T))
