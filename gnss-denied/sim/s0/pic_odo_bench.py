"""Pictures of some practice flights kept once, so that a change of pic_odo.py is judged in seconds. Practice blocks and draws only: VER-1 to VER-4.
Usage: python pic_odo_bench.py render LEVEL OUT.npz [--block VER-2] [--which 0] [--first 200] | try FILE.npz ..."""
import argparse
import json
import math
from pathlib import Path

import numpy as np


def render(level, out, block, which, first):
    import cv2, frontend, india, india_live as L, sites  # noqa: E401
    H, R = L.H, L.R; H.WORK = H.WORK.parent / f"swarm_work_bench_{Path(out).stem}"; sites.SITES_DIR = frontend.SITES_DIR = H.WORK / "sites"; cv2.setNumThreads(1); india.SITES.update(H.SETS["dev"]); site = next(s for s, q in H.SETS["dev"].items() if block in q["blocks"])
    if site != "veraval":
        H.link(site)
    name, k, _, _ = H.build(site, block, 100)[0][which]; q = L.draw(level, k); s = R.GauntletSite(name); rng = np.random.default_rng([R.SEED, 7, k]); re = R.realism; p = H.height.follow_terrain(india.run_random(np.random.default_rng([R.gauntlet.BASE_SEED, k]), 0.0), s.world_dem, 100.0)
    spec = dict(re.SPEC, **{x: v for x, v in q.items() if x in R.PICTURE}); clear = spec["visibility_km"]; loop = re.WeatherLoop(p, spec, k); T = min(loop.period_s, R.LONGEST_S); t = np.arange(0.0, T, 1 / R.RATE)[:first]; re._now.clear(); re._now.update(spec=spec, k=k, log=[], loop=loop); err = R.attitude.persistent_errors(t, rng); I, A, h, P, V = [], [], [], [], []
    for i, x in enumerate(t):
        pos, _, r = loop._state(x); delay = q.get("delay_ms", 0.0) / 1000; shot = max(0.0, x - delay + (rng.normal(0, 0.002) if delay else 0.0)); c0, _, r0 = loop.state(shot); spec["visibility_km"] = L.sight(q, x, T, clear); img, _ = re.render_frame(s.world_tex, s.world_dem, L.R.Camera(), c0, r0, rng=rng, step_m=R.REAL_RAY_STEP_M)
        dz = R.BARO_BIAS_M + rng.normal(0, R.BARO_SIGMA_M) + q.get("baro_drift_m", 0.0) * math.sin(2 * math.pi * x / 300 + q["phase"]); I.append(img if img.dtype == np.uint8 else (np.clip(img, 0, 1) * 255).astype(np.uint8)); A.append(R.rot_z(math.radians(q["turn_deg_min"]) / 60 * x) @ r @ R.rot_x(err[i, 0]) @ R.rot_y(err[i, 1]))
        h.append(pos[2] + dz - float(s.map_dem.sample(np.array([pos[0]], np.float32), np.array([pos[1]], np.float32))[0])); P.append(pos); V.append(spec["visibility_km"])
    np.savez(out, img=np.array(I), r=np.array(A), h=np.array(h), p=np.array(P), sight=np.array(V), blocked=np.array(re._now["log"])[:, 4], draws=json.dumps({x: v for x, v in q.items() if isinstance(v, float)})); print(level, name, k, len(t), "drops cover %.0f %%" % (100 * np.mean(np.array(re._now["log"])[:, 4])))


def once(path):
    from frames import Camera; from pic_odo import PictureOdometry  # noqa: E702
    z = np.load(path); eye = PictureOdometry(Camera()); I, r, h, P = z["img"], z["r"], z["h"], z["p"]; D = []
    for i in range(len(I)):
        d = eye.step(I[i], r[i], h[i]); D.append([np.nan, np.nan] if d is None else d)
    D, true = np.array(D)[1:], np.diff(P[:, :2], axis=0); lost = np.isnan(D[:, 0]); e = np.where(lost[:, None], 0, np.nan_to_num(D) - true); w = 40; run = np.array([np.hypot(*e[j:j + w].sum(0)) / max(np.hypot(*true[j:j + w].T).sum(), 1) for j in range(0, max(len(e) - w, 1), 5) if not lost[j:j + w].any()])
    print(f"{Path(path).stem:<16} lost {100 * lost.mean():5.1f} %  step error {np.sqrt((e[~lost] ** 2).mean()) if (~lost).any() else np.nan:.2f} m  over 20 s: median {100 * np.median(run) if len(run) else np.nan:.1f} %, worst {100 * run.max() if len(run) else np.nan:.1f} % of the way  points {np.median([q[0] for q in eye.log[:-1]]):.0f}, share {np.median([q[1] for q in eye.log[:-1]]):.2f}, drops cover {100 * z['blocked'].mean():.0f} %")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("render", "try")); ap.add_argument("args", nargs="+"); ap.add_argument("--block", default="VER-2"); ap.add_argument("--which", type=int, default=0); ap.add_argument("--first", type=int, default=200); a = ap.parse_args()
    render(*a.args, a.block, a.which, a.first) if a.what == "render" else [once(p) for p in a.args]
