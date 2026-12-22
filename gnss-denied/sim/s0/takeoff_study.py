"""What is a known takeoff position worth? DEV sites, a study: the locked exam and the champion are unchanged.

The exam starts every flight at the drifting prior, told to be good to 25 m. Here the start is the true position
plus noise of a stated real size, and the filter is told a stated size. Scored with the locked scorer's own
functions. Optional: how well the filter is told VIO scale and heading are known ("scale", "heading"; champion: 3 %, 2 deg), and
real VIO errors of a stated 1-sigma size ("vio_heading" deg, "vio_scale"; the simulator has 0 deg and exactly 1 %).
Usage: python takeoff_study.py 'name: {"told": 3, "real": 3, "scale": 0.03, "heading": 2}' ...   ("exam": {} = the exam's start)
"""
import argparse
import json
from collections import Counter
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import evaluate_gauntlet as eg
import nav_system as champ
from estimator import run_filter
from evaluate_v2 import load


def system(over):
    def navigate(frames, init, sig, map_info=None):
        if map_info["status"] != "certified":
            frames = [dict(f, v2_reason="map_uncertified") for f in frames]
        cfg = replace(champ.FILTER, map_bias_bound_m=float(map_info["map_bias_bound_m"]),
                      scale0_sigma=over.get("scale", champ.FILTER.scale0_sigma),
                      theta0_sigma_deg=over.get("heading", champ.FILTER.theta0_sigma_deg))
        return run_filter(frames, init, over.get("told", eg.INIT_SIGMA_M), cfg, champ.GATES)
    return SimpleNamespace(navigate=navigate)


def worse_vio(rows, heading_deg, scale):
    """Turn and stretch the logged odometry: VIO's start heading is off, and its scale error is `scale` in all."""
    c, s, g = np.cos(np.radians(heading_deg)), np.sin(np.radians(heading_deg)), (1 + scale) / 1.01      # 1 % is in the log
    x, y, out = rows[0]["odo_x"], rows[0]["odo_y"], [dict(rows[0])]
    for a, b in zip(rows[:-1], rows[1:]):
        dx, dy = b["odo_x"] - a["odo_x"], b["odo_y"] - a["odo_y"]
        x, y = x + g * (c * dx - s * dy), y + g * (s * dx + c * dy)
        out.append(dict(b, odo_x=float(x), odo_y=float(y)))
    return out


def job(a):
    site, path, settings, seeds = a
    rows, k, out = load(Path(path) / "frames.csv"), int(path[-3:]), []
    for over in settings:
        for seed in seeds:
            fl = [dict(r) for r in rows]
            if "real" in over:
                e = np.random.default_rng([4242, k, len(site), seed]).normal(0, 1, 2) * over["real"]
                fl[0].update(prior_x=fl[0]["true_x"] + e[0], prior_y=fl[0]["true_y"] + e[1])
            if "vio_heading" in over:
                e = np.random.default_rng([5151, k, len(site), seed]).normal(0, 1, 2)
                fl = worse_vio(fl, e[0] * over["vio_heading"], e[1] * over["vio_scale"])
            sysm, rng = system(over), np.random.default_rng([eg.INJ_SEED, k, len(site)])
            r = eg.score_loop(sysm, fl, site)
            out.append((r, Counter({q: eg.score_loop(sysm, eg.inject(fl, n, rng), site)["hmi"] for q, n in eg.INJECT.items()})))
    return site, out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("settings", nargs="+"); ap.add_argument("--seeds", type=int, nargs="+", default=[0])
    a = ap.parse_args()
    names, S = zip(*[(x.split(":", 1)[0], json.loads(x.split(":", 1)[1])) for x in a.settings])
    lock = json.loads(eg.LOCK.read_text())["sites"]
    dev, n = [s for s, m in lock.items() if m["split"] == "dev"], len(a.seeds)
    with Pool(4) as pool:
        R = pool.map(job, [(s, str(p), S, a.seeds) for s in dev for p in sorted((eg.GAUNTLET / s).glob("loop*"))], chunksize=1)
    print(f"dev, seeds {a.seeds}; injected counts per seed\n| Start | Avail. | Natural HMI / MI | Error med / p95 / max (m) | Injected: " + " / ".join(eg.INJECT) + " | Sum |\n|---|---|---|---|---|---|")
    av, hz = [], []
    for i, name in enumerate(names):
        cls, inj, hmi, mi, errs, h = {}, Counter(), 0, 0, [], Counter()
        for s, o in R:
            q = cls.setdefault(lock[s]["terrain"], {}).setdefault(s, [0, 0])
            for r, c in o[i * n:(i + 1) * n]:
                q[0] += r["available"]; q[1] += r["frames"]; inj += c; hmi += r["hmi"]; mi += r["mi"]; errs += r["errs_available"]
                h[s] += sum(c.values())
        av.append({s: x / y for v in cls.values() for s, (x, y) in v.items()}); hz.append(h)
        m, e = np.mean([np.mean([x / y for x, y in v.values()]) for v in cls.values()]), np.percentile(errs, [50, 95, 100])
        print(f"| {name} | {100 * m:.1f}% | {hmi} / {mi} | {e[0]:.2f} / {e[1]:.2f} / {e[2]:.1f} | "
              f"{' / '.join(f'{inj[k] / n:.0f}' for k in eg.INJECT)} | {sum(inj.values()) / n:.0f} |")
    print("availability by site: " + "; ".join(f"{s} " + "/".join(f"{100 * v[s]:.0f}" for v in av) for s in dev if max(v[s] for v in av) > 0.004))
    print("injected by site: " + "; ".join(f"{s} " + "/".join(f"{h[s] / n:.0f}" for h in hz) for s in dev if max(h[s] for h in hz)))


if __name__ == "__main__":
    main()
