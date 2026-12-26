"""Round 17 live with the odometry lost: every output must equal nav_system_lost17.navigate exactly, on dev flights with losses as in test_online.py (frozen or carried on, some reported 1 s late, some with a wrong match at the same time), and the
strips of the exam's table. No output without odometry may be trusted. Run: python test_round17_lost.py [--workers 2] [--loops 6]"""
import argparse
from multiprocessing import Pool

import numpy as np

import round17                                                                   # noqa: E402  first: sets the paths
import evaluate_gauntlet as eg                                                   # noqa: E402
import lost_score                                                                # noqa: E402
import nav_system_lost17 as batch                                                # noqa: E402
from evaluate_v2 import load                                                     # noqa: E402
from seq_surfaces import dev_sites                                               # noqa: E402


def job(a):
    site, k, m, sec = a; info = eg.map_info(site)
    with np.load(eg.STRIPS) as z:
        rows = eg.with_strips(load(eg.GAUNTLET / site / f"loop{k:03d}" / "frames.csv"), z)
    hz, rng = 1 / (rows[1]["t"] - rows[0]["t"]), np.random.default_rng([2, k, sec, len(site)]); rows = lost_score.fault(rows, int(rng.integers(20 * hz, len(rows) - 75 * hz)), int(round(sec * hz)), lost_score.HOW[k % 2], m, int(hz) if k % 3 == 2 else 0, rng)
    init = (rows[0]["prior_x"], rows[0]["prior_y"]); rows = [dict(v, **({"odo_lost": True} if r.get("odo_lost") else {})) for v, r in zip(eg.hide_truth(rows), rows)]; want = batch.navigate(rows, init, eg.INIT_SIGMA_M, map_info=info); f = round17.Filter17(init, eg.INIT_SIGMA_M, info); n = [0] * 5
    for r, w in zip(rows, want):
        f.predict_xy(r["odo_x"], r["odo_y"], r["t"], bool(r.get("odo_lost"))); g = f.step(r); assert all(g[q] == w[q] for q in ("est_x", "est_y", "pl", "used")), (a, r["t"], {q: (g[q], w[q]) for q in ("est_x", "est_y", "pl", "used")}); gone = bool(r.get("odo_lost"))
        n[0] += 1; n[1] += gone; n[2] += gone and g["pl"] < 15; n[3] += g["pl"] < 15; n[4] += 0 < max(g.get("witness", 0.0), g.get("creep", 0.0), g.get("memory", 0.0)) >= g["pl"]
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--loops", type=int, default=6); a = ap.parse_args(); J = [(s, k, m, sec) for s in dev_sites() for k in range(a.loops) for m in lost_score.MATCHES for sec in (5, 30)]
    with Pool(a.workers) as p:
        n = np.array(p.map(job, J, chunksize=2)).sum(0)
    assert n[2] == 0; print(f"ok: {len(J)} flights with a loss, {n[0]} frames, {n[1]} without odometry, 0 of them trusted, {n[3]} trusted, the tests set the level in {n[4]}: live and stored form identical")
