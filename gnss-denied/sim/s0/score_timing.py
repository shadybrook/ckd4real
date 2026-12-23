"""Phase A: camera-to-IMU timing error (realism R2) on stored flights, champion with and without rate-aware fix noise (U1). Not the exam.
Dev gauntlet flights: natural and injected. Random development sites (results/swarm/wave1): natural. Usage: python score_timing.py [--workers 3]"""
import argparse
import json
from collections import Counter
from dataclasses import replace
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
import nav_system as champ
import realism
from estimator import run_filter
from evaluate_v2 import load
from swarm_replay import COLS, WAVE

SET = {"clean": (0, 0.0), "lag": (1, 0.0), "clean, U1": (0, 0.06), "lag, U1": (1, 0.06)}


def score(rows, info, lag, inject, k, name_len):
    def one(rw):
        fr = [dict(v, imu_rate=r.get("imu_rate", 0.0)) for v, r in zip(eg.hide_truth(rw), rw)]
        if info["status"] != "certified":
            fr = [dict(f, v2_reason="map_uncertified") for f in fr]
        o = run_filter(fr, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, replace(champ.FILTER, map_bias_bound_m=champ.map_bound(info), lag_bound_s=lag), champ.GATES)
        return np.array([np.hypot(q["est_x"] - t["true_x"], q["est_y"] - t["true_y"]) for q, t in zip(o, rw)]), np.array([q["pl"] for q in o])
    e, p = one(rows); h = p < eg.ALERT_M; c = Counter(n=len(e), av=int(h.sum()), hmi=int((h & (e > eg.ALERT_M)).sum()), mi=int((e > p).sum()))
    if inject:
        rng = np.random.default_rng([eg.INJ_SEED, k, name_len])
        for q, span in eg.INJECT.items():
            a, b = one(eg.inject(rows, span, rng)); c[q] = int(((a > eg.ALERT_M) & (b < eg.ALERT_M)).sum())
    return c, e[h].tolist()


def job(a):
    kind, site, path = a
    if kind == "dev":
        k = int(path.parent.name[4:]); F = [(k, load(path))]; info = eg.map_info(site)
    else:
        r = json.loads(path.read_text())
        if not r.get("flights"):
            return None
        z, F, info = np.load(path.with_suffix(".npz")), [], dict(map_bias_bound_m=r["map_bound_m"], status=r["map_status"])
        for f in r["flights"]:
            c = {q: z[f"{f['k']}/{q}"].astype(float) for q in COLS}; why = z[f"{f['k']}/v2_reason"]
            F.append((f["k"], [dict({q: (None if np.isnan(c[q][i]) else c[q][i]) for q in COLS}, v2_reason=str(why[i])) for i in range(len(why))]))
    out = {s: (Counter(), []) for s in SET}
    for k, rows in F:
        lagged = realism.apply_timing(rows, k, realism.draw("R2", k))
        for s, (on, u1) in SET.items():
            base = lagged if on else [dict(r, imu_rate=l["imu_rate"]) for r, l in zip(rows, lagged)]
            c, e = score(base, info, u1, kind == "dev", k, len(site)); out[s][0].update(c); out[s][1].extend(e)
    return kind, site, out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=3); a = ap.parse_args()
    lock = json.loads(eg.LOCK.read_text())["sites"]
    J = [("dev", s, p / "frames.csv") for s, m in lock.items() if m["split"] == "dev" for p in sorted((eg.GAUNTLET / s).glob("loop*"))] + [("random", p.stem, p) for p in sorted(WAVE.glob("r*.json"))]
    with Pool(a.workers) as pool:
        R = [r for r in pool.map(job, J, chunksize=2) if r]
    for kind in ("dev", "random"):
        print(f"\n{kind}: {len({r[1] for r in R if r[0] == kind})} sites\n| Setting | Available | Hazardous | Misleading (sites) | Error med / 95 % / max (m) | Injected 1 / 10 / 30 / 60 s |\n|---|---|---|---|---|---|")
        for s in SET:
            x = [r for r in R if r[0] == kind]; c = sum((r[2][s][0] for r in x), Counter()); e = np.percentile([v for r in x for v in r[2][s][1]], [50, 95, 100])
            print(f"| {s} | {100 * c['av'] / c['n']:.1f}% | {c['hmi']} | {c['mi']} ({len({r[1] for r in x if r[2][s][0]['mi']})}) | {e[0]:.2f} / {e[1]:.2f} / {e[2]:.1f} | " + (" / ".join(str(c[q]) for q in eg.INJECT) if kind == "dev" else "-") + " |")


if __name__ == "__main__":
    main()
