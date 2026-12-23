"""Checks for height.py and height_flights.py. Run: python test_height.py [--frames 24]

The first check is the pass mark H1e: with the options off, the runner gives the exam flights' logged matcher outputs bit for bit.
"""
import argparse
import csv
import math
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np

import evaluate_gauntlet as eg
import height
import height_flights as hf
import navfix
from evaluate_v2 import load
from frames import Camera, rot_x, rot_y, rot_z
from trajectory import Loop, LoopParams
from world import Layer, downsample

BASE = "31aef73"          # the commit this branch started from
FLIGHTS = eg.ROOT / "results" / "gauntlet_flights" / "f3_fused"
COLS = ["t", "true_x", "true_y", "prior_x", "prior_y", "odo_x", "odo_y", "agl_m", "v2_est_x", "v2_est_y", "v2_raw_std", "v2_ncc_best", "v2_ncc_second",
        "v2_ncc_margin", "v2_agree_m", "v2_phase_response", "v2_patch_m"]


def check(c, msg):
    assert c, msg
    print("  ok:", msg, flush=True)


def options_off(frames):
    opts, n = dict(today=height.TODAY), 0
    for name in hf.SITES:
        for k in (0, 1):
            s = hf.site(name)
            with tempfile.TemporaryDirectory() as tmp:
                while not hf.render_part(name, k, 0, Path(tmp), frames):
                    pass
                parts = [np.load(p) for p in sorted(Path(tmp).rglob("part*.npz"))]
            z = {q: np.concatenate([p[q] for p in parts]) for q in parts[0].files}
            loop, _, seed, times = hf.flight(name, k, 0)
            odo = hf.odometry(loop, times[:frames], seed)
            path = FLIGHTS / name / f"loop{k:03d}" / "frames.csv"
            want, source = load(path), [r["fix_source"] for r in csv.DictReader(open(path))]
            assert len(want) == len(times)
            for i in range(frames):
                c, w = z["c"][i], want[i]
                f = hf.match_frame(s, z["img"][i], c, z["r"][i], z["c_est"][i], z["r_white"][i], opts, relevelled=False)["today"]
                f.update(t=float(times[i]), true_x=c[0], true_y=c[1], prior_x=z["c_est"][i][0], prior_y=z["c_est"][i][1], odo_x=odo[i][0], odo_y=odo[i][1],
                         agl_m=c[2] - float(s.world_dem.sample(c[:1], c[1:2])[0]), v2_patch_m=f["patch_m"])
                if f["patch_m"] is not None:                                  # logged as the nominal size, 80 m is 79.2 m of whole pixels
                    f["v2_patch_m"] = next(q for q in height.TODAY.sizes_m if 2 * round(q / s.res / 2) * s.res == f["patch_m"])
                bad = [q for q in COLS if (None if f[q] is None else float(f[q])) != (None if w[q] is None else float(w[q]))]
                assert not bad and f["v2_reason"] == w["v2_reason"] and f["fix_source"] == source[i], (name, k, i, bad)
                n += 1
    check(True, f"options off: {n} frames of 6 exam flights identical to the log in all {len(COLS)} numbers, reason and source of the fix")
    out = subprocess.run(["git", "diff", "--name-status", BASE, "--", "."], cwd=eg.ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    changed = [x for x in out if x and not x.startswith("A")]
    check(not changed, f"no file that existed at {BASE} is changed ({sum(x.startswith('A') for x in out)} files added)")


def geometry():
    y, x = np.mgrid[0:1001, 0:1001].astype(np.float32)
    dem = Layer(100 + 15 * np.sin(x / 120) * np.cos(y / 90), 1.0)
    p = height.follow_terrain(height.shrink(LoopParams(), 0.7), dem, 60.0)
    loop = Loop(p)
    agl = [c[2] - float(dem.sample(c[:1], c[1:2])[0]) for c in (loop.state(t)[0] for t in np.arange(0, loop.period_s, 0.5))]
    check(max(abs(a - 60) for a in agl) < 0.5, f"follows smooth terrain: {min(agl):.2f} to {max(agl):.2f} m above ground, 60 wanted")
    a, b = loop.state(20.0)[0], loop.state(20.001)[0]
    check(np.allclose((b - a) / 0.001, loop.state(20.0005)[1], atol=1e-4), "velocity is the derivative of the position, climb included")

    cam, flat = Camera(), Layer(np.zeros((1001, 1001), np.float32), 1.0)
    c = np.array([500.0, 500.0, 100.0])
    short = 100 * (cam.height - 1) / cam.fx
    for deg in (0, 30, 45, 90, 200):
        fit = height.largest_patch_m(cam, c, rot_z(math.radians(deg)), np.array([500.0, 500.0, 0.0]))
        q = short / (abs(math.cos(math.radians(deg))) + abs(math.sin(math.radians(deg))))
        assert abs(fit - q) < 1e-6, (deg, fit, q)
    check(True, f"level camera at 100 m: {short:.1f} m fit at 0 deg, {short / math.sqrt(2):.1f} m at 45 deg")
    rng, img = np.random.default_rng(0), np.zeros((cam.height, cam.width), np.uint8)
    for _ in range(200):
        r = rot_z(rng.uniform(0, 6.3)) @ rot_x(rng.uniform(-0.4, 0.4)) @ rot_y(rng.uniform(-0.4, 0.4))
        g = navfix.center_ground_point(cam, c, r, flat)
        fit = height.largest_patch_m(cam, c, r, g)
        inside = lambda m: navfix.ortho_patch(img, cam, c, r, flat, int(round(g[1] * 4)), int(round(g[0] * 4)), 2 * int(m * 2), 0.25)[1].mean()
        assert inside(0.97 * fit) == 1.0 and inside(1.05 * fit) < 1.0, (fit, inside(0.97 * fit), inside(1.05 * fit))
    check(True, "tilted camera, 200 poses: 97 % of the largest patch lies in the picture, 105 % does not")
    check([height.level_for(h / cam.fx) for h in (50, 270, 280, 540, 560, 2000)] == [0.6, 0.6, 1.2, 1.2, 2.4, 2.4], "map level changes at 274 m and 549 m")


def matching():
    """A flat, textured world seen from 100 to 700 m with a prior 25 m off: the fix must come back at every map level, also at the map's edge."""
    rng = np.random.default_rng(3)
    a = sum(cv2.resize(rng.normal(0, 1, (m, m)).astype(np.float32), (1666, 1666), interpolation=cv2.INTER_CUBIC) for m in (50, 120, 300, 800))
    tex = Layer(0.5 + 0.12 * a / a.std(), 0.6)
    dem, cam = Layer(np.zeros((1666, 1666), np.float32), 0.6), Camera()
    levels, seen = height.map_levels(tex), set()
    for h, x, tilt in ((100, 500, 0.3), (300, 500, 0.3), (400, 850, 0.0), (700, 500, 0.1)):
        c, r = np.array([x, 480.0, h]), rot_z(0.6) @ rot_y(tilt)
        img = hf.render_frame(height.Mirror(tex.data, 0.6), dem, cam, c, r, rng=rng)[0]
        c_est = c + (20.0, -15.0, 0.0)
        prep = height.prepare(img, cam, c_est, r, levels, dem, height.Patch())
        e = navfix._v2(prep, c_est)["est_xy"]
        assert math.hypot(e[0] - x, e[1] - 480) < 0.5 * prep["res"], (h, prep["res"], e)
        seen.add((prep["res"], prep["cut"]))
    check({q for q, _ in seen} == set(height.LEVELS_M) and (1.2, True) in seen, "fix within half a map pixel at all three levels and with a cut search window")
    img = hf.render_frame(tex, dem, cam, c := np.array([500.0, 500.0, 100.0]), np.eye(3), effects=False)[0]
    check(np.array_equal(img, hf.render_frame(height.Mirror(tex.data, 0.6), dem, cam, c, np.eye(3), effects=False)[0]), "mirrored ground changes nothing inside the window")
    p, q = height.prepare(img, cam, c, np.eye(3), levels, dem, height.TODAY), navfix._prepare(img, cam, c, np.eye(3), tex, dem, 80.0, 60.0, (80.0, 70.0, 60.0, 50.0))
    check(p.keys() == q.keys() and all(np.array_equal(p[x], q[x]) for x in p), "options off: patch and search window are navfix._prepare's")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=24)
    a = ap.parse_args()
    geometry()
    matching()
    options_off(a.frames)
    print("HEIGHT CHECKS PASSED")


if __name__ == "__main__":
    main()
