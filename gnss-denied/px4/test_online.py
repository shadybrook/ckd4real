"""The online filter must equal run_filter EXACTLY (==, not close) on logged dev flights. Run: python test_online.py [--all] [--nav nav_system_r13]

Default: 5 sites x 6 loops, natural and with 30 s stuck wrong matches. --all: every dev site and every kind of injection."""
import argparse
import json
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim" / "s0"))
import evaluate_gauntlet as eg                                                   # noqa: E402  (read only: injection and map_info)
from estimator import run_filter                                                 # noqa: E402
from evaluate_v2 import load                                                     # noqa: E402
import importlib                                                                 # noqa: E402
import online                                                                    # noqa: E402
from online import OnlineFilter                                                  # noqa: E402

NAV = next((b for a, b in zip(sys.argv, sys.argv[1:]) if a == "--nav"), "nav_system")
nav_system = importlib.import_module(NAV)                                         # the champion, or a candidate by name
FILTER, GATES, navigate = nav_system.FILTER, nav_system.GATES, nav_system.navigate
online.FILTER, online.GATES = FILTER, GATES

DEV = ["kelso_mixed", "amboy", "west_texas", "garden_city", "central_valley"]


def job(a):
    site, loop, kind = a
    rows, info, n = load(eg.GAUNTLET / site / loop / "frames.csv"), eg.map_info(site), 0
    if kind != "natural":
        rows = eg.inject(rows, eg.INJECT[kind], np.random.default_rng([1, int(loop[4:]), len(site)]))
    rows, init = eg.hide_truth(rows), (rows[0]["prior_x"], rows[0]["prior_y"])
    frames = rows if info["status"] == "certified" else [dict(f, v2_reason="map_uncertified") for f in rows]
    ref = run_filter(frames, init, 25.0, replace(FILTER, map_bias_bound_m=nav_system.map_bound(info)), GATES)
    sub = navigate(rows, init, 25.0, map_info=info)
    f = OnlineFilter(init, 25.0, info)
    for r, want, nav in zip(rows, ref, sub):
        f.predict_xy(r["odo_x"], r["odo_y"])                    # must have no side effect
        got = f.step(r)
        assert got == want, (site, loop, kind, r["t"], got, want)
        assert all(got[k] == nav[k] for k in nav)
        n += 1
    return n, sum(o["used"] for o in ref), sum(o["pl"] < 15 for o in ref), sum(o["reason"] == "suspect" for o in ref)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--all", action="store_true"); ap.add_argument("--nav"); a = ap.parse_args()
    lock = json.loads(eg.LOCK.read_text())["sites"]
    sites = [s for s, m in lock.items() if m["split"] == "dev"] if a.all else DEV
    kinds = ["natural", *eg.INJECT] if a.all else ["natural", "stuck_30s"]
    jobs = [(s, p.name, k) for s in sites for p in sorted((eg.GAUNTLET / s).glob("loop*")) for k in kinds]
    with Pool(4) as pool:
        r = np.array(pool.map(job, jobs)).sum(0)
    print(f"  ok: {len(jobs)} flights over {len(sites)} dev sites, {r[0]} frames, all outputs bit-identical "
          f"({r[1]} fixes used, {r[2]} healthy frames, {r[3]} suspects rejected)")
    print("ONLINE FILTER CHECKS PASSED")


if __name__ == "__main__":
    main()
