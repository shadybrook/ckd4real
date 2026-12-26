"""Mark (e) and the sizing table: read time and memory of one search window, one core, by tile size; flight plans of several sizes.
Usage: python size_time.py --settings '{...}'"""
import argparse
import json
import os
import tempfile
import time
import tracemalloc

import reader
import cv2
import numpy as np

import pack
from sites import GauntletSite

SITES = ("amboy", "garden_city", "ozarks")
WIN = 334                                                                        # 80 m patch + 2 x 60 m, 0.6 m pixels


def cold(path):
    """Forget the file in the system's cache, so that it is read from the disk."""
    fd = os.open(path, os.O_RDONLY)
    os.fsync(fd)
    os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
    os.close(fd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--settings", type=json.loads, default={})
    a = ap.parse_args()
    cv2.setNumThreads(1)
    sites = [GauntletSite(n) for n in SITES]
    print("| Tile, pixels | MB per km2 | Window with border, cold: median / 95 % / largest, ms | Edge channels, ms | Decoded tiles held, kB | Peak of the read, kB |\n|---|---|---|---|---|---|")
    with tempfile.TemporaryDirectory(dir=os.path.expanduser("~")) as d:
        for T in (64, 128, 256, 512):
            t, e, mb, held, peak = [], [], [], 0, 0
            for s in sites:
                r = pack.pack_site(s, d + "/m", **dict(a.settings, tile_px=T))
                m, rng, H = reader.open_pack(d + "/m"), np.random.default_rng(3), s.map_tex.data.shape[0]
                mb.append(r["mb_per_km2"])
                for k in range(150):
                    r0, c0 = rng.integers(52, H - WIN - 52, 2)
                    m.cache.clear()
                    m.used = 0
                    cold(d + "/m")
                    t0 = time.perf_counter()
                    m.map_tex.data[r0:r0 + WIN, c0:c0 + WIN]
                    t.append(1e3 * (time.perf_counter() - t0))
                    held = max(held, m.used)
                    if k < 10:
                        t0 = time.perf_counter()
                        m.feat[r0:r0 + WIN, c0:c0 + WIN]
                        e.append(1e3 * (time.perf_counter() - t0))
                        m.cache.clear()
                        m.used = 0
                        tracemalloc.start()
                        m.map_tex.data[r0:r0 + WIN, c0:c0 + WIN]
                        peak = max(peak, tracemalloc.get_traced_memory()[1])
                        tracemalloc.stop()
            print(f"| {T} | {np.mean(mb):.3f} | {np.median(t):.1f} / {np.percentile(t, 95):.1f} / {max(t):.1f} | {np.median(e):.0f} | {held / 1e3:.0f} | {peak / 1e3:.0f} |", flush=True)
    print("\n| Flight plan at 100 m, bank 30 deg | Drift allowed, m | km2 |\n|---|---|---|")
    for name, w in (("1 km out", [[0, 0], [1000, 0]]), ("5 km out", [[0, 0], [5000, 0]]), ("21 km corridor", [[0, 0], [21000, 0]]), ("3 x 3 km, lines 300 m apart", [[x * (1 if i % 2 == 0 else -1) + (0 if i % 2 == 0 else 3000), 300 * i] for i in range(11) for x in (0, 3000)])):
        for drift in (60, 200):
            res, T, off = 0.6, 256, 2000.0
            shape = (int((max(p[1] for p in w) + 2 * off) / res), int((max(p[0] for p in w) + 2 * off) / res))
            k = pack.needed_tiles(dict(waypoints_m=[[x + off, y + off] for x, y in w], height_m=100, drift_m=drift), shape, res, T)
            print(f"| {name} | {drift} | {k.sum() * (T * res) ** 2 / 1e6:.1f} |")


if __name__ == "__main__":
    main()
