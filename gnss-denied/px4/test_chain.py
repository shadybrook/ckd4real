"""The one-frame front end must equal the exam's file-based chain, and the VIO model must have the stated errors. Run: python test_chain.py"""
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

import chain
import geo
import attitude
import frontend
import run_s0
import run_struct
import navfix
from evaluate_v2 import load
from frames import Camera
from trajectory import Loop, LoopParams


def front_end(site="garden_city", seconds=9.0):
    """Fly the first seconds of an exam loop with run_s0.run, push it through the exam's scripts, compare every field exactly."""
    s = chain.GauntletSite(site)
    loop = Loop(LoopParams(altitude_m=float(s.world_dem.data.max()) + 100.0))
    loop.period_s = seconds                                                     # just the first frames of the same loop
    tmp = Path(tempfile.mkdtemp())
    raw, st, fu, pat = (tmp / k for k in ("raw", "struct", "fused", "patches"))
    d = raw / site / "loop000"; d.mkdir(parents=True); (pat / site).mkdir(parents=True)
    imgs, cap = [], dict(off=[0], data=[], n=[], rc=[], cc=[], c_est=[], r_est=[])

    def capture(prep, c, r):                                                    # as gauntlet.task
        ok = not isinstance(prep, str)
        p = np.clip(np.round(prep["patch"]), 0, 255).astype(np.uint8).ravel() if ok else np.zeros(0, np.uint8)
        cap["data"].append(p); cap["off"].append(cap["off"][-1] + p.size)
        for k in ("n", "rc", "cc"):
            cap[k].append(prep[k] if ok else 0)
        cap["c_est"].append(np.array(c, float)); cap["r_est"].append(np.array(r, float))

    orig = navfix.map_fix_both
    run_s0.map_fix_both = lambda img, *a, **k: (imgs.append(img.copy()), orig(img, *a, **k))[1]
    run_s0.SCENARIOS["t"] = dict(desert="", prior="drift")
    run_s0.run("t", s, loop, Camera(), 2.0, d, step_m=1.0, fix_kwargs=dict(patch_sizes_m=chain.PATCH_SIZES, capture=capture))
    run_s0.map_fix_both = orig
    np.savez(pat / site / "loop000.npz", data=np.concatenate(cap["data"]), **{k: np.array(cap[k]) for k in ("off", "n", "rc", "cc", "c_est", "r_est")})
    (d / "metrics.json").write_text('{"loop": {"params": {}}}')
    run_struct.PATCHES = pat
    run_struct.job((site, str(pat / site / "loop000.npz"), str(st), 1))
    frontend.job((str(raw), str(st), str(fu), site, "loop000"))
    rows = load(fu / site / "loop000" / "frames.csv")
    z = {k: np.array(cap[k]) for k in ("n", "c_est", "r_est")}
    want = attitude.rederive(site, fu / site / "loop000", rows, z, False, relevel_fixes=True)
    fe, fixes = chain.FrontEnd(s), 0
    for w, img, c, r in zip(want, imgs, cap["c_est"], cap["r_est"]):
        g = fe.fix(img, c, r)
        for k in ["v2_reason", "fix_source", "v2_est_x", "v2_est_y", "v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin", "v2_agree_m", *attitude.FIELDS]:
            assert g[k] == w[k], (w["t"], k, g[k], w[k])
        fixes += g["fix_source"] != ""
    print(f"  ok: {site}: {len(want)} exam frames, {fixes} fixes, every field identical to the exam's chain")


def vio():
    f, k, th, drift = geo.SiteFrame("central_valley"), [], [], []
    for seed in range(300):
        v = chain.Vio(f, np.random.default_rng(seed))
        p, vel = np.array([100.0, 100, 200]), [5.0, 0, 0]
        for _ in range(250):                                                    # 10 s, 50 m to true north
            out = v.step(0.04, p, vel); p = p + f.vec_from_ned(vel) * 0.04
        d = f.vec_to_ned([*v.odo, 0])
        L = 5.0 * 0.04 * 249
        k.append(math.hypot(d[0], d[1]) / L - 1); th.append(math.degrees(math.atan2(d[1], d[0])))
    assert 0.013 < np.std(k) < 0.017 and 1.3 < np.std(th) < 1.7, (np.std(k), np.std(th))
    v = chain.Vio(f, np.random.default_rng(1), noise_mps=0.0)
    p, vel, s = np.array([0.0, 0, 0]), [3.0, 4.0, 0], np.zeros(3)
    for i in range(501):
        out = v.step(0.04, p, vel); p = p + f.vec_from_ned(vel) * 0.04
        s += out * 0.04 * (0 < i < 500)                                         # 500 position increments lie between 501 samples
    gap = np.hypot(*(f.vec_from_ned(s)[:2] - v.odo))
    assert gap < 0.3, gap                                                                          # velocity to PX4 and odometry carry the same error
    print(f"  ok: VIO scale error {100 * np.std(k):.2f} %, heading {np.std(th):.2f} deg (1 sigma); velocity and odometry agree")


if __name__ == "__main__":
    {"front": front_end, "vio": vio}[sys.argv[1]]() if len(sys.argv) > 1 else (vio(), front_end())
    print("CHAIN CHECKS PASSED")
