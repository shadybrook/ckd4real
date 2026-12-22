"""Compare filter settings on DEV flights with white and with persistent attitude error (rederive_flights.py).

Diagnostic, not the locked exam: same scoring functions, but the filter also sees the onboard
sensitivity fields. Usage: python stress_attitude.py WHITE_DIR PERSISTENT_DIR [more dirs ...]
"""
import json
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import evaluate_gauntlet as eg
import nav_system_v7fused as base
from estimator import FIX_FIELDS, run_filter
from evaluate_v2 import load

eg.VISIBLE = eg.VISIBLE | set(FIX_FIELDS)
A = dict(attitude=True, sigma_fix_m=1.0)
A = dict(attitude=True, sigma_fix_m=1.0, attitude_tau_s=180.0)
SETTINGS = {
    "champion": {},
    "att, map 6 m+": dict(A),
    "att, map 6 m+, no confirm": dict(A, confirm_step_m=0.0),
    "att, map measured": dict(A, cert="full"),
    "att, map measured, no confirm": dict(A, cert="full", confirm_step_m=0.0),
}


def make(over):
    def navigate(frames, init, sig, map_info=None):
        o = dict(over)
        floor = 0.0 if o.pop("cert", "widen") == "full" else 6.0
        cfg = replace(base.FILTER, map_bias_bound_m=max(floor, map_info["map_bias_bound_m"]), **o)
        if map_info["status"] != "certified":
            frames = [dict(f, v2_reason="map_uncertified") for f in frames]
        return run_filter(frames, init, sig, cfg, base.GATES)
    return SimpleNamespace(navigate=navigate)


def job(a):
    name, d = a
    lock, sysm = json.loads(eg.LOCK.read_text())["sites"], make(SETTINGS[name])
    cls, tot, errs, ida = {}, dict(hmi=0, mi=0, single=0, stuck_10s=0), [], None
    for site in sorted(p.name for p in Path(d).iterdir() if p.is_dir()):
        parts = []
        for ld in sorted((Path(d) / site).glob("loop*")):
            rows = load(ld / "frames.csv")
            for r in rows:
                for c in FIX_FIELDS:
                    r[c] = float(r[c])
            parts.append(eg.score_loop(sysm, rows, site))
            rng = np.random.default_rng([eg.INJ_SEED, int(ld.name[4:]), len(site)])
            for kind, span in eg.INJECT.items():
                tot[kind] += eg.score_loop(sysm, eg.inject(rows, span, rng), site)["hmi"]
        g = eg.aggregate(parts); tot["hmi"] += g["hmi"]; tot["mi"] += g["mi"]
        errs += [x for p in parts for x in p["errs_available"]]
        cls.setdefault(lock[site]["terrain"], []).append(g["availability"])
        if site == "idaho_conifer":
            ida = g["availability"], g["hmi"]
    av = np.mean([np.mean(v) for v in cls.values()])
    return name, Path(d).name, av, tot, np.percentile(errs, [50, 95, 100]), ida


def main():
    dirs = [a for a in sys.argv[1:] if not a.startswith("--only=")]
    only = [a[7:] for a in sys.argv[1:] if a.startswith("--only=")]
    print("| Setting | Attitude error | Dev avail. | Natural HMI / MI | Error med / p95 / max (m) | Injected single / stuck | Idaho avail. / HMI |\n|---|---|---|---|---|---|---|")
    with Pool(4) as pool:
        for n, d, av, t, e, i in pool.imap(job, [(n, d) for n in (only or SETTINGS) for d in dirs]):
            print(f"| {n} | {d} | {100 * av:.1f}% | {t['hmi']} / {t['mi']} | {e[0]:.2f} / {e[1]:.2f} / {e[2]:.1f} | "
                  f"{t['single']} / {t['stuck_10s']} | {100 * i[0]:.1f}% / {i[1]} |", flush=True)


if __name__ == "__main__":
    main()
