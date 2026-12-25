"""Old stories age (results/stories/PASS_MARKS.md): round 17 against nav_system_age2 (first try: the same with nav_system_age1). Usage: python age_score.py same | dev | shapes | random | german [--workers 2]"""
import argparse
import json
import math
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
import nav_system_age2 as cand
import nav_system_memory1 as r17
import start_score as s
import stuck_shapes


def two(rows, init, info, sigma=eg.INIT_SIGMA_M):
    vis = eg.hide_truth(rows); T = np.array([[f["true_x"], f["true_y"]] for f in rows]); r = []
    for nav in (r17, cand):
        o = nav.navigate(vis, init, sigma, map_info=info); e = np.hypot(*(np.array([[q["est_x"], q["est_y"]] for q in o]) - T).T); pl = np.array([q["pl"] for q in o]); ok = pl < eg.ALERT_M
        r.append((int(ok.sum()), int((ok & (e > eg.ALERT_M)).sum()), int((e > pl).sum())))
    return r


def flight(rows, info, what, key):
    p = (rows[0]["prior_x"], rows[0]["prior_y"])
    if what == "same":
        for q in (rows, eg.mislead_strips(rows, eg.inject(rows, 120, np.random.default_rng(key)))):
            v = eg.hide_truth(q); assert cand.navigate(v, p, eg.INIT_SIGMA_M, info, ages=0) == r17.navigate(v, p, eg.INIT_SIGMA_M, info)
        return len(rows)
    if what == "shapes":
        B = [stuck_shapes.burst(rows, *k, np.random.default_rng([2025, j, *key[1:]])) for j, k in enumerate(stuck_shapes.KINDS)]
    else:
        rng = np.random.default_rng(key); B = [eg.inject(rows, k, rng) for k in eg.INJECT.values()]
    return len(rows), two(rows, p, info), [[q[1] for q in two(eg.mislead_strips(rows, b), p, info)] if b else [0, 0] for b in B]


def dev_job(a):
    site, loop, what = a; info = eg.map_info(site)
    return [flight(s.dev_rows(site, loop), info, what, [eg.INJ_SEED, int(loop[4:]), len(site)])] if info["status"] == "certified" else []


def random_job(a):
    from strip_eval import SWARM, npz_rows, to_channel
    site, bound, what = a; info = dict(status="certified", map_bias_bound_m=bound); z, w = (np.load(SWARM / d / f"{site}.npz") for d in ("wave2_strips", "wave1"))
    return [flight([dict(f, reason=f.get("reason") or "") for f in to_channel(npz_rows(w, k), npz_rows(z, k))], info, what, [eg.INJ_SEED, int(k)]) for k in sorted({q.split("/")[0] for q in z.files})]


def german():
    import pickle
    import sys; sys.path.insert(0, str(eg.HERE / "ext") if hasattr(eg, "HERE") else "ext")
    import ltc_run as L
    import why_lost as W
    from gates import stage1
    d = pickle.load(open(W.OUT, "rb")); R, k = d["rows"], d["k"]; T = np.array([(r["true_x"], r["true_y"]) for r in R]); km = np.r_[0, np.cumsum(np.hypot(*np.diff(T, axis=0).T))] / 1000; B = dict(L.matcher_metres(k), **L.INS)

    def fly(rows, ages):
        f, o = L.rf.make_filter(d["init"], d["sigma"], d["info"], k, **B, story_ages=ages), []
        for r in rows:
            q = f.step({a: b for a, b in r.items() if a not in ("true_x", "true_y", "est_x", "est_y", "pl", "used", "why", "prior_x", "prior_y")}); o.append((q["est_x"], q["est_y"], q["pl"], q["reason"] == "suspect"))
        o = np.array(o, float); e = np.hypot(*(o[:, :2] - T).T); ok = o[:, 2] < 15
        return 100 * ok.mean(), int((ok & (e > 15)).sum()), int((e > o[:, 2]).sum()), int(o[:, 3].sum()), e[km > 7.5].max()
    print(f"{len(R)} real pictures\n\n| Filter | Trusted | Hazardous / misleading | Right matches refused as suspects | Farthest off after km 7.5 |\n|---|---|---|---|---|")
    for n, a in (("today", 0), ("first try", 1), ("second try", 2)):
        t, h, m, w, far = fly(R, a); print(f"| {n} | {t:.1f} % | {h} / {m} | {w} | {far:.0f} m |")
    print("\n| One wrong match held for | Replays | Hazardous: today -> second try | Misleading | Trusted |\n|---|---|---|---|---|")
    for sec in (60, 120):
        S = []
        for j in range(20):
            g = np.random.default_rng([2026, sec, j]); n = int(sec / (R[1]["t"] - R[0]["t"])); i0, ang, mag = int(g.integers(40, len(R) - n)), g.uniform(0, 2 * math.pi), k * g.uniform(10, 60); bad = [dict(r) for r in R]
            for r in bad[i0:i0 + n]:
                r.update(v2_reason="", v2_est_x=r["true_x"] + mag * math.cos(ang), v2_est_y=r["true_y"] + mag * math.sin(ang), v2_raw_std=max(r["v2_raw_std"] or 0.0, 20.0), v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
            S.append([fly(bad, a)[:3] for a in (0, 2)])
        S = np.array(S); print(f"| {sec} s | {len(S)} | {S[:, 0, 1].sum():.0f} -> {S[:, 1, 1].sum():.0f} | {S[:, 0, 2].sum():.0f} -> {S[:, 1, 2].sum():.0f} | {S[:, 0, 0].mean():.1f} -> {S[:, 1, 0].mean():.1f} % |")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["same", "dev", "shapes", "random", "german"]); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    if a.what == "german":
        return german()
    with Pool(a.workers) as p:
        if a.what == "random":
            from strip_eval import SWARM
            D = [json.loads(q.read_text()) for q in sorted((SWARM / "wave2_strips").glob("r*.json"))]; F = [f for r in p.imap(random_job, [(d["site"], d["map_bound_m"], a.what) for d in D if d.get("map_status") == "certified" and "error" not in d]) for f in r]
        else:
            F = [f for r in p.imap(dev_job, [(q, l.name, a.what) for q in s.dev_sites() for l in sorted((eg.GAUNTLET / q).glob("loop*"))]) for f in r]
    if a.what == "same":
        print(f"option off = round 17 in every number: {len(F)} dev flights, without attack and with stuck_60s, {2 * sum(F)} frames"); return
    K = [f"{q} s, {lo}-{hi} m" for q, lo, hi in stuck_shapes.KINDS] if a.what == "shapes" else list(eg.INJECT)
    print(f"{a.what}: {len(F)} flights, {sum(f[0] for f in F)} frames, start known to {eg.INIT_SIGMA_M:g} m\n\n| | Available | Hazardous / misleading | {' | '.join(K)} | Sum |\n|{'---|' * (len(K) + 4)}")
    for v, n in enumerate(("round 17", "+ old stories age, second try")):
        I = np.sum([[k[v] for k in f[2]] for f in F], 0); print(f"| {n} | {100 * sum(f[1][v][0] for f in F) / sum(f[0] for f in F):.2f} % | {sum(f[1][v][1] for f in F)} / {sum(f[1][v][2] for f in F)} | {' | '.join(map(str, I))} | {I.sum()} |")
    print(f"\nFlights with more trusted time: {sum(f[1][1][0] > f[1][0][0] for f in F)}, with less: {sum(f[1][1][0] < f[1][0][0] for f in F)}; more hazardous under attack: {sum(sum(k[1] for k in f[2]) > sum(k[0] for k in f[2]) for f in F)}, less: {sum(sum(k[1] for k in f[2]) < sum(k[0] for k in f[2]) for f in F)}")


if __name__ == "__main__":
    main()
