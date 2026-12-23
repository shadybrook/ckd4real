"""One logged simulator flight, rendered again and written in the replay format. Dev sites only.

The loop below is run_s0.run without the matching: same functions, same order of random draws. roundtrip.py checks the result against the flight's log.
Usage: python export_sim.py --site amboy --loop 0 --out DIR [--from 0 --to 120]     (the random stream is wound forward, so a flight can be made in parts)
"""
import argparse
import json
from pathlib import Path

import numpy as np

import replay_flight as rf                                                       # first: sets the paths
import run_s0
from batch_s0 import BASE_SEED, make_prior
from frames import Camera, perturb_attitude
from render import render_frame
from sites import GauntletSite
from trajectory import Loop, LoopParams

ROOT = rf.HERE.parents[2]
LOGS = ROOT / "results" / "gauntlet_flights" / "f3_fused"


def export_map(s, folder):
    c = json.loads((ROOT / "data" / "sites" / s.name / "certificate.json").read_text())
    rf.ReplayMap(s.map_tex, s.map_dem, dict(name=s.name, source=f"NAIP {s.params['map']}, 3DEP degraded as sites.py", licence="US public domain", origin="site grid",
                                            map_info=dict(map_bias_bound_m=c["map_bias_bound_m"], status=c["status"]), stable=rf.StableGround(s.name).__dict__)).save(folder)


def logged_loop(site, k):
    m = json.loads((LOGS / site / f"loop{k:03d}" / "metrics.json").read_text())
    if m["split"] != "dev":
        raise SystemExit(f"{site} is not a dev site")
    return m, Loop(LoopParams(**m["loop"]["params"]))


def export(site, k, out, i0=0, i1=None):
    m, loop = logged_loop(site, k)
    out, cam, s = Path(out), Camera(), GauntletSite(site)
    drift = m["prior_drift"]
    prior_offset = run_s0.prior_offset if drift == "original" else make_prior(drift["phases"])
    seed = BASE_SEED + 7919 * k
    assert m["seed"] == seed
    rng, odo_rng = np.random.default_rng(seed), np.random.default_rng(seed + 1000)
    times = np.arange(0.0, loop.period_s, 0.5)
    n = len(times); i1 = min(i1 or n, n)
    a = {q: np.full((n, *shape), np.nan) for q, shape in rf.ARRAYS.items()}
    pictures = {}
    for i, t in enumerate(times):
        p, _v, r = loop.state(float(t))
        if i0 <= i < i1:
            pictures[i], info = render_frame(s.world_tex, s.world_dem, cam, p, r, rng=rng, step_m=run_s0.REAL_RAY_STEP_M)
            if info["max_abs_residual_m"] > 0.01:
                raise RuntimeError("render residual over 1 cm")
        else:
            rng.standard_normal((cam.height, cam.width))                         # the picture's noise, drawn and thrown away
        off = prior_offset("drift", float(t), rng)
        z = p[2] + run_s0.BARO_BIAS_M + rng.normal(0, run_s0.BARO_SIGMA_M)
        r_est = perturb_attitude(r, run_s0.ROLL_PITCH_SIGMA_DEG, run_s0.YAW_SIGMA_DEG, rng)
        for q, v in dict(t=t, true_xyz=p, true_r_wc=rf.camera_from_body(r), k=(cam.fx, cam.fy, cam.cx, cam.cy), z_meas=z, r_wc_meas=rf.camera_from_body(r_est),
                         prior_xy=(p[0] + off[0], p[1] + off[1])).items():
            a[q][i] = v
    a["odo_xy"] = rf.exam_odometry(times, a["true_xyz"][:, :2], odo_rng)
    meta = dict(name=f"{site}_loop{k:03d}", dataset="simulator, exam flight", images="simulated", label=rf.SIM, size=[cam.width, cam.height], frames=n,
                truth=dict(accuracy_m=0.0, source="simulator"), licence="US public domain (NAIP, 3DEP)", init_xy=a["prior_xy"][0].tolist(), init_sigma_m=25.0,
                odometry=dict(model="exam", scale=run_s0.ODO_SCALE_ERR), attitude_error="white, 0.5 / 2 deg (run_s0.py)", height="truth + 1.5 m + 0.3 m white",
                site=site, loop=k)
    rf.Flight(meta, a, img=pictures).save(out / "flight")
    if i0 == 0:
        export_map(s, out / "map")
    print(f"{site} loop {k}: frames {i0} to {i1} of {n} written to {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="amboy"); ap.add_argument("--loop", type=int, default=0); ap.add_argument("--out", required=True)
    ap.add_argument("--from", dest="i0", type=int, default=0); ap.add_argument("--to", dest="i1", type=int)
    q = ap.parse_args()
    export(q.site, q.loop, q.out, q.i0, q.i1)
