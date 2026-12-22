"""Stress test for filter settings, DEV sites only, on conditions the locked scorer does not contain.

  - confident wrong matches stuck for 10-60 s (the scorer has 10 s only)
  - VIO heading drift 2x and 4x the simulated 0.5 deg/min
Hazardous = error > 15 m while PL < 15 m. Diagnostic; plays no part in promotion.
Usage: python stress_stuck.py [--workers 4] [--flights DIR]
"""
import argparse
import json
import math
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import evaluate_gauntlet as eg
import nav_system_v3adaptR as base
from estimator import run_filter
from evaluate_v2 import load

SPANS = {"10 s": 20, "20 s": 40, "30 s": 60, "60 s": 120}
# (certificate use, theta random walk deg/sqrt(s), confirm step m, confirm steps)
SETTINGS = [("widen", th, 80.0 * (n > 0), n) for th in (0.2, 0.11) for n in (0, 1, 2)]


def worse_vio(rows, factor):
    """Rotate each odometry increment by the extra heading drift (0.5 deg/min is already in the log)."""
    out, x, y = [dict(rows[0])], rows[0]["odo_x"], rows[0]["odo_y"]
    for a, b in zip(rows[:-1], rows[1:]):
        ang = math.radians(0.5) / 60.0 * b["t"] * (factor - 1)
        dx, dy = b["odo_x"] - a["odo_x"], b["odo_y"] - a["odo_y"]
        x += math.cos(ang) * dx - math.sin(ang) * dy
        y += math.sin(ang) * dx + math.cos(ang) * dy
        out.append(dict(b, odo_x=x, odo_y=y))
    return out


FLIGHTS = eg.GAUNTLET


def dev_data():
    lock = json.loads(eg.LOCK.read_text())["sites"]
    return [(s, m["terrain"], int(d.name[4:]), load(d / "frames.csv")) for s, m in lock.items() if m["split"] == "dev"
            for d in sorted((FLIGHTS / s).glob("loop*"))]


def run_setting(setting):
    cert, th, step, steps = setting

    def navigate(frames, init, sig, map_info=None):
        b = map_info["map_bias_bound_m"]
        if map_info["status"] != "certified":                     # champion since round 3
            frames = [dict(f, v2_reason="map_uncertified") for f in frames]
        cfg = replace(base.FILTER, theta_rw_deg_per_sqrt_s=th, confirm_step_m=step, confirm_steps=steps or 2,
                      map_bias_bound_m=b if cert == "full" else max(6.0, b))
        return run_filter(frames, init, sig, cfg, base.GATES)

    sysm = SimpleNamespace(navigate=navigate)
    cls, inj, vio = {}, {k: 0 for k in SPANS}, {1: [0, 0], 2: [0, 0], 4: [0, 0]}
    for site, terrain, k, rows in dev_data():
        for fac in vio:
            r = eg.score_loop(sysm, rows if fac == 1 else worse_vio(rows, fac), site)
            vio[fac][0] += r["hmi"]; vio[fac][1] += r["mi"]
            if fac == 1:
                c = cls.setdefault(terrain, {}).setdefault(site, [0, 0])
                c[0] += r["available"]; c[1] += r["frames"]
        for name, span in SPANS.items():
            rng = np.random.default_rng([777, k, len(site), span])
            inj[name] += eg.score_loop(sysm, eg.inject(rows, span, rng), site)["hmi"]
    av = float(np.mean([np.mean([a / n for a, n in v.values()]) for v in cls.values()]))
    return setting, av, inj, vio


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--flights", default=str(eg.GAUNTLET))
    args = ap.parse_args()
    global FLIGHTS
    FLIGHTS = Path(args.flights)
    print("| Certificate | theta RW | Confirm | Dev avail. | HMI/MI, VIO as logged | VIO 2x | VIO 4x | HMI stuck "
          + " / ".join(SPANS) + " |\n|---|---|---|---|---|---|---|---|")
    with Pool(args.workers) as pool:
        for (cert, th, step, n), av, inj, vio in pool.imap(run_setting, SETTINGS):
            v = " | ".join(f"{h} / {m}" for h, m in vio.values())
            print(f"| {cert} | {th} | {step * n:.0f} m | {100 * av:.1f}% | {v} | "
                  + " / ".join(map(str, inj.values())) + " |", flush=True)


if __name__ == "__main__":
    main()
