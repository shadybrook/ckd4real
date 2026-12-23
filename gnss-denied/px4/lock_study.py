"""Offline check of ground_lock.py: 5 min hovers on the dev sites, positions from real closed-loop hovers, rendered images. Marks 1-3 of
results/ground_lock/PASS_MARKS.md. Usage: python lock_study.py [--step 4] [--sites a b] [--set '{"min_ncc": 0.7}']   (--step 4: every 4th frame, 2 s apart)"""
import argparse
import json
import math
import os
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import chain
import evaluate_gauntlet as eg
from frames import rot_x, rot_y, rot_z
from flight import PHASES
from ground_lock import GroundLock, LockConfig
from sites import GauntletSite

ROOT = Path(__file__).resolve().parents[1]
LOGS, VIO_BIAS, MODES = ROOT / "results" / "closed_loop" / "s1_moving", 0.2, ("true attitude", "attitude errors", "unrelated image")


def frames(k, name, step, cache):
    """One hover: images, poses and sensor readings; rendered once, then read from the cache."""
    path = Path(cache) / f"{name}_{step}.npz" if cache else None
    if path and path.exists():
        return dict(np.load(path))
    site, rng, logs = GauntletSite(name), np.random.default_rng([77, k]), sorted(LOGS.glob("*.npz"))
    z = np.load(logs[k % len(logs)]); h = z["phase"] == PHASES.index("hold")
    t = z["t"][h][::step]; xy = np.stack([z["true_x"][h], z["true_y"][h]], 1)[::step].astype(float); xy = xy - xy[0] + 500.0 + rng.uniform(-80, 80, 2)
    alt, cam, sens = float(site.world_dem.data.max()) + 100.0, chain.Camera(site, rng), chain.Sensors(rng, frames=len(t), dt=step * 0.5)
    yaw, lean = rng.uniform(-math.pi, math.pi), np.radians(rng.normal(0, 2, 2)); b = rng.uniform(0, 2 * math.pi); bias = VIO_BIAS * np.array([math.cos(b), math.sin(b)])
    o = {q: [] for q in ("img", "other", "r", "r_est", "height", "inc")}
    for i, p in enumerate(xy):
        c = np.array([p[0], p[1], alt]); r = rot_z(yaw) @ rot_x(lean[0] + np.radians(rng.normal(0, 0.5))) @ rot_y(lean[1] + np.radians(rng.normal(0, 0.5)))
        z_baro, r_est = sens.read(i, c, r)
        far = c + [*(rng.choice([-1, 1], 2) * rng.uniform(60, 150, 2)), 0]
        vals = (cam.shoot(c, r), cam.shoot(far, r) if i % 4 == 1 else np.zeros((1, 1), np.uint8), r, r_est, z_baro - float(site.map_dem.sample(p[:1], p[1:])[0]),
                np.zeros(2) if i == 0 else p - xy[i - 1] + bias * (t[i] - t[i - 1]) + rng.normal(0, 0.05, 2) * math.sqrt(step))
        for q, v in zip(o, vals):
            o[q].append(v)
    o = dict({q: np.array(v) for q, v in o.items() if q != "other"}, other=np.array([v for v in o["other"] if v.size > 1]), t=t, xy=xy)
    if path:
        path.parent.mkdir(parents=True, exist_ok=True); np.savez(path, **o)
    return o


def job(a):
    k, name, step, over, cache = a
    f = frames(k, name, step, cache); out = {}
    for m in MODES:
        lock, out[m], r = GroundLock(LockConfig(**over)), [], f["r" if m == "true attitude" else "r_est"]
        base = np.zeros(2)                                                      # after a restart the lock can only hold what it then had: errors count from there
        for i, t in enumerate(f["t"]):
            true = f["xy"][i] - f["xy"][0]; img = f["img"][i]
            if m == "unrelated image" and i:
                if i % 4 != 1:
                    continue
                img = f["other"][i // 4]; lock.d = true.copy(); lock.unlocked_s = 0.0
            n = lock.starts
            _, ok, why = lock.step(t, img, r[i], float(f["height"][i]), f["inc"][i] if m != "unrelated image" else np.zeros(2))
            if lock.starts > n:
                base = lock.d - true
            out[m].append((ok, float(np.hypot(*(lock.d - true - base))), lock.ncc, why, lock.ratio, lock.small, lock.starts))
    return name, out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--step", type=int, default=4); ap.add_argument("--sites", nargs="*"); ap.add_argument("--set", type=json.loads, default={}); ap.add_argument("--cache")
    a = ap.parse_args()
    dev = a.sites or [s for s, m in json.loads(eg.LOCK.read_text())["sites"].items() if m["split"] == "dev"]
    with Pool(int(os.environ.get("WORKERS", 3))) as pool:
        R = pool.map(job, [(k, s, a.step, a.set, a.cache) for k, s in enumerate(dev)], chunksize=1)
    print("| Site | " + " | ".join(f"{m}: locked %, error 50 / 95 / max m" for m in MODES) + " | ncc, ratio, small patches (median), starts | why not |\n|---|" + "---|" * (len(MODES) + 2))
    E = {m: [] for m in MODES}
    for name, out in R:
        row = []
        for m in MODES:
            e = np.array([x[1] for x in out[m][1:] if x[0]]); E[m] += e.tolist()
            row.append(f"{100 * len(e) / (len(out[m]) - 1):.0f}" + (f", {np.median(e):.2f} / {np.percentile(e, 95):.2f} / {e.max():.2f}" if len(e) else ""))
        why = [x[3] for x in out[MODES[1]][1:] if not x[0]]
        print(f"| {name} | " + " | ".join(row) + f" | {np.median([x[2] for x in out[MODES[1]][1:]]):.2f}, {np.median([x[4] for x in out[MODES[1]][1:]]):.1f}, {np.median([x[5] for x in out[MODES[1]][1:]]):.0f}, {out[MODES[1]][-1][6]} | {max(set(why), key=why.count) if why else ''} |")
    q = np.array([(x[4], x[2], x[1]) for _, out in R for m in MODES[:2] for x in out[m][1:] if x[4] > 0])
    U = np.array([(x[4], x[2]) for _, out in R for x in out[MODES[2]][1:]])
    print("unrelated images: highest ncc %.2f, highest ratio %.2f" % (U[:, 1].max(), U[:, 0].max()))
    for m in MODES:
        e = np.array(E[m]) if E[m] else np.zeros(1)
        print(f"{m}: {len(E[m])} accepted; under 1 m {100 * (e < 1).mean():.2f} %, under 2 m {100 * (e < 2).mean():.2f} %, over 5 m {(e > 5).sum()}, worst {e.max():.2f} m")


if __name__ == "__main__":
    main()
