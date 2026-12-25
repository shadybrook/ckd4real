"""A second opinion lets weak right matches through (results/second_opinion/PASS_MARKS.md): round 17 against nav_system_second1. Usage: python second_score.py same | dev | shapes | random | german | wrong | wrongdev --patches DIR [--workers 2]"""
import argparse
import json
import math
import pickle
import sys
import zlib
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import age_score as base
import evaluate_gauntlet as eg
import nav_system_second1 as cand
from gates import stage1

base.cand, OLD, NEW = cand, cand.champion.GATES, cand.GATES
EXT = Path(__file__).resolve().parent / "ext"


def added(rows):
    """(matches only the new gates accept, of them more than 10 m off, accepted by the old gates, of them more than 10 m off)"""
    n = [0, 0, 0, 0]
    for f in rows:
        o, w = stage1(f, OLD)[0], stage1(f, NEW)[0]
        if w:
            bad = math.hypot(f["v2_est_x"] - f["true_x"], f["v2_est_y"] - f["true_y"]) > 10; n[2 * o] += 1; n[2 * o + 1] += bad
    return n


def dev_job(a):
    site, loop, what = a; info = eg.map_info(site)
    if info["status"] != "certified":
        return []
    rows = base.s.dev_rows(site, loop); p = (rows[0]["prior_x"], rows[0]["prior_y"])
    if what == "same":
        v = eg.hide_truth(rows); assert cand.navigate(v, p, eg.INIT_SIGMA_M, info, gates=OLD) == base.r17.navigate(v, p, eg.INIT_SIGMA_M, info); return [len(rows)]
    return [(*base.flight(rows, info, what, [eg.INJ_SEED, int(loop[4:]), len(site)]), added(rows))]


def random_job(a):
    from strip_eval import SWARM, npz_rows, to_channel
    site, bound = a; info = dict(status="certified", map_bias_bound_m=bound); z, w = (np.load(SWARM / d / f"{site}.npz") for d in ("wave2_strips", "wave1")); R = []
    for k in sorted({q.split("/")[0] for q in z.files}):
        rows = [dict(f, reason=f.get("reason") or "") for f in to_channel(npz_rows(w, k), npz_rows(z, k))]; R.append((*base.flight(rows, info, "random", [eg.INJ_SEED, int(k)]), added(rows)))
    return R


def german():
    sys.path.insert(0, str(EXT)); import ltc_run as L; import why_lost as W
    d = pickle.load(open(W.OUT, "rb")); R, k = d["rows"], d["k"]; T = np.array([(r["true_x"], r["true_y"]) for r in R]); B = dict(L.matcher_metres(k), **L.INS); keep = L.rf.online.GATES
    print(f"{len(R)} real pictures; matches only the new gates accept, more than 34 m off:", *[f"{sum(q)}, {sum(e > 10 * k for e, x in zip(np.hypot(*(np.array([(r['v2_est_x'], r['v2_est_y']) for r in R], float) - T).T), q) if x)}" for q in [[stage1(r, NEW)[0] and not stage1(r, OLD)[0] for r in R]]])
    print("\n| Gates | Accepted | Trusted | Hazardous / misleading |\n|---|---|---|---|")
    for n, g in (("today", OLD), ("with the second opinion", NEW)):
        L.rf.online.GATES = g; f, o = L.rf.make_filter(d["init"], d["sigma"], d["info"], k, **B), []
        for r in R:
            q = f.step({a: b for a, b in r.items() if a not in ("true_x", "true_y", "est_x", "est_y", "pl", "used", "why", "prior_x", "prior_y")}); o.append((q["est_x"], q["est_y"], q["pl"]))
        o = np.array(o); e = np.hypot(*(o[:, :2] - T).T); ok = o[:, 2] < 15; print(f"| {n} | {sum(stage1(r, g)[0] for r in R)} | {100 * ok.mean():.1f} % | {int((ok & (e > 15)).sum())} / {int((e > o[:, 2]).sum())} |")
    L.rf.online.GATES = keep


def wrong_job(shift):
    """Every picture searched where the flight was `shift` frames later (wrapping round), with the height above ground it was taken at."""
    sys.path.insert(0, str(EXT)); import ltc_run as L
    rf = L.rf; fl, m = rf.Flight.load(L.WORK / "flight"), rf.ReplayMap.load(L.WORK / "map"); k = m.info["scale_k"]; m.map_tex.res = rf.MAP_RES_M * k; a, front, R = fl.a, rf.FrontEnd(fl.cam(0), m, k), []; low = 0
    ground = lambda p: float(np.ravel(m.map_dem.sample(np.array([p[0]]), np.array([p[1]])))[0])
    for i in range(len(fl)):
        j = (i + shift) % len(fl); t, u = a["true_xyz"][i], a["true_xyz"][j]; far = math.hypot(t[0] - u[0], t[1] - u[1]); front.cam = fl.cam(i)
        if far < 1000:
            continue
        try:
            f = front.fix(fl.image(i), np.array([u[0], u[1], t[2] - ground(t) + ground(u)]), rf.body_from_camera(a["true_r_wc"][i]))
        except ValueError as x:                                                  # the projection wants the camera above the highest hill of the whole map
            assert "below the highest terrain" in str(x); low += 1; continue
        R.append((f.get("v2_reason") or "", stage1(f, OLD)[0], stage1(f, NEW)[0], f.get("v2_ncc_best"), f.get("v2_ncc_margin"), f.get("v2_agree_m")))
    return shift, R, low


def wrongdev_job(a):
    """Every 6th stored picture of a dev site searched at a random place of the same map, at least 250 m from its own (run_struct.py reads them the same way)."""
    from matcher_v2 import match_v2
    from sites import GauntletSite
    site, folder = a; m = GauntletSite(site).map_tex; grey, res, N = m.data * np.float32(255.0), m.res, m.data.shape; g = np.random.default_rng(zlib.crc32(site.encode())); R = []
    for p in sorted((Path(folder) / site).glob("loop*.npz")):
        z = np.load(p); data = z["data"]
        for i in range(0, len(z["n"]), 6):
            n, rc, cc = int(z["n"][i]), int(z["rc"][i]), int(z["cc"][i])
            if n == 0:
                continue
            s = n + 2 * math.ceil(60.0 / res)
            while True:
                r, c = int(g.integers(s // 2, N[0] - s // 2 - 1)), int(g.integers(s // 2, N[1] - s // 2 - 1))
                if math.hypot(r - rc, c - cc) * res >= 250:
                    break
            q = data[z["off"][i]:z["off"][i + 1]].reshape(n, n); f = match_v2(q, grey[r - s // 2:r - s // 2 + s, c - s // 2:c - s // 2 + s], res); f = dict({f"v2_{k}": v for k, v in f.items()}, v2_reason="")
            R.append((stage1(f, OLD)[0], stage1(f, NEW)[0], f["v2_agree_m"] <= 2 and f["v2_raw_std"] >= OLD.noise_floor_dn))
    return site, np.array(R, int).reshape(-1, 3)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["same", "dev", "shapes", "random", "german", "wrong", "wrongdev"]); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--patches", help="folder of the stored exam pictures, for wrongdev"); a = ap.parse_args()
    if a.what == "german":
        return german()
    with Pool(a.workers) as p:
        if a.what == "wrong":
            print("| Searched | Pictures | Left out: camera below the highest hill of the map | Never compared | Accepted by the gates in use | Added by the second opinion | Both methods within 2 m |\n|---|---|---|---|---|---|---|")
            for s, R, low in p.imap(wrong_job, (120, 240)):
                print(f"| {s / 2:.0f} s of flight away | {len(R)} | {low} | {sum(bool(r[0]) for r in R)} | {sum(r[1] for r in R)} | {sum(r[2] and not r[1] for r in R)} | {sum(r[5] is not None and r[5] <= 2 for r in R)} |", flush=True)
            return
        if a.what == "wrongdev":
            print("| Site | Pictures | Accepted by the gates in use | Added by the second opinion | Both methods within 2 m |\n|---|---|---|---|---|"); T = np.zeros(4, int)
            for site, R in p.imap(wrongdev_job, [(q, a.patches) for q in base.s.dev_sites()]):
                v = np.array([len(R), R[:, 0].sum(), (R[:, 1] & (1 - R[:, 0])).sum(), R[:, 2].sum()]); T += v; print(f"| {site} | {' | '.join(map(str, v))} |", flush=True)
            print(f"| all | {' | '.join(map(str, T))} |"); return
        if a.what == "random":
            from strip_eval import SWARM
            D = [json.loads(q.read_text()) for q in sorted((SWARM / "wave2_strips").glob("r*.json"))]; F = [f for r in p.imap(random_job, [(d["site"], d["map_bound_m"]) for d in D if d.get("map_status") == "certified" and "error" not in d]) for f in r]
        else:
            F = [f for r in p.imap(dev_job, [(q, l.name, a.what) for q in base.s.dev_sites() for l in sorted((eg.GAUNTLET / q).glob("loop*"))]) for f in r]
    if a.what == "same":
        print(f"with the old gates = round 17 in every number: {len(F)} dev flights, {sum(F)} frames"); return
    K = [f"{q} s, {lo}-{hi} m" for q, lo, hi in base.stuck_shapes.KINDS] if a.what == "shapes" else list(eg.INJECT)
    print(f"{a.what}: {len(F)} flights, {sum(f[0] for f in F)} frames, start known to {eg.INIT_SIGMA_M:g} m\n\n| | Available | Hazardous / misleading | {' | '.join(K)} | Sum |\n|{'---|' * (len(K) + 4)}")
    for v, n in enumerate(("round 17", "+ second opinion")):
        I = np.sum([[k[v] for k in f[2]] for f in F], 0); print(f"| {n} | {100 * sum(f[1][v][0] for f in F) / sum(f[0] for f in F):.2f} % | {sum(f[1][v][1] for f in F)} / {sum(f[1][v][2] for f in F)} | {' | '.join(map(str, I))} | {I.sum()} |")
    A = np.sum([f[3] for f in F], 0); print(f"\nMatches added: {A[0]}, more than 10 m off: {A[1]} ({100 * A[1] / max(A[0], 1):.2f} %); accepted before: {A[2]}, more than 10 m off: {A[3]} ({100 * A[3] / A[2]:.2f} %)")
    print(f"Flights with more trusted time: {sum(f[1][1][0] > f[1][0][0] for f in F)}, with less: {sum(f[1][1][0] < f[1][0][0] for f in F)}; more hazardous under attack: {sum(sum(k[1] for k in f[2]) > sum(k[0] for k in f[2]) for f in F)}, less: {sum(sum(k[1] for k in f[2]) < sum(k[0] for k in f[2]) for f in F)}")


if __name__ == "__main__":
    main()
