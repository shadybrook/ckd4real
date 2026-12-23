"""Replay filter settings on the random-site flights (results/swarm/<wave>/*.npz), no imagery needed. Development only.

Variants change the map term of the protection level: bound = max(floor, factor x certified bound).
Usage: python swarm_replay.py floor/factor[/overrides] ...     e.g. 0/1 4/1 '0/1/{"remember": true}'     (4/1 = the champion since 2026-12-23)
"""
import json
import sys
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import evaluate_gauntlet as eg
import nav_system as champ
from estimator import FIX_FIELDS, run_filter

WAVE = Path(__file__).resolve().parents[2] / "results" / "swarm" / "wave1"
COLS = ["t", "true_x", "true_y", "odo_x", "odo_y", "prior_x", "prior_y", "v2_est_x", "v2_est_y", "v2_raw_std", "v2_ncc_best", "v2_ncc_second",
        "v2_ncc_margin", "v2_agree_m"] + FIX_FIELDS


def job(a):
    path, variants = a
    r, z, out = json.loads(Path(path).read_text()), None, []
    if not r.get("flights"):
        return None
    z = np.load(path.replace(".json", ".npz"))
    for floor, factor, over in variants:
        av = n = hmi = mi = 0; inj = dict.fromkeys(eg.INJECT, 0)
        for f in r["flights"]:
            c = {q: z[f"{f['k']}/{q}"].astype(float) for q in COLS}; why = z[f"{f['k']}/v2_reason"]
            rows = [dict({q: (None if np.isnan(c[q][i]) else c[q][i]) for q in COLS}, v2_reason=str(why[i])) for i in range(len(why))]
            cfg = replace(champ.FILTER, map_bias_bound_m=max(floor, factor * r["map_bound_m"]), **over)

            def score(rw):
                fr = rw if r["map_status"] == "certified" else [dict(q, v2_reason="map_uncertified") for q in rw]
                o = run_filter(fr, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, cfg, champ.GATES)
                e = np.array([np.hypot(q["est_x"] - t["true_x"], q["est_y"] - t["true_y"]) for q, t in zip(o, rows)]); p = np.array([q["pl"] for q in o])
                return e, p
            e, p = score(rows); av += int((p < eg.ALERT_M).sum()); n += len(e); hmi += int(((e > eg.ALERT_M) & (p < eg.ALERT_M)).sum()); mi += int((e > p).sum())
            rng = np.random.default_rng([eg.INJ_SEED, f["k"]])
            for k, span in eg.INJECT.items():
                e, p = score(eg.inject(rows, span, rng)); inj[k] += int(((e > eg.ALERT_M) & (p < eg.ALERT_M)).sum())
        out.append((av / n, hmi, mi, inj))
    return r["site"], out


def main():
    V = [(float(q[0]), float(q[1]), json.loads(q[2]) if len(q) > 2 else {}) for q in (a.split("/", 2) for a in sys.argv[1:])]
    with Pool(4) as pool:
        R = [x for x in pool.map(job, [(str(p), V) for p in sorted(WAVE.glob("r*.json"))], chunksize=4) if x]
    print(f"{len(R)} random sites\n| Map bound | Availability | Hazardous | Misleading (sites) | Injected single / 10 / 30 / 60 s |\n|---|---|---|---|---|")
    for i, (fl, fa, ov) in enumerate(V):
        o = [x[1][i] for x in R]
        print(f"| max({fl:g} m, {fa:g} x certified){' ' + json.dumps(ov) if ov else ''} | {100 * np.mean([q[0] for q in o]):.1f}% | {sum(q[1] for q in o)} | {sum(q[2] for q in o)} ({sum(q[2] > 0 for q in o)}) | "
              + " / ".join(str(sum(q[3][k] for q in o)) for k in eg.INJECT) + " |")


if __name__ == "__main__":
    main()
