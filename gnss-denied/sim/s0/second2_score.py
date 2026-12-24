"""Second try of the second opinion, with the start as evidence (results/second_opinion/PASS_MARKS.md, marks S1 to S4): nav_system_start1 against nav_system_second2. Usage: python second2_score.py dev | random | veraval [--workers 2]"""
import argparse
import json
import zlib
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
import nav_system_second2 as cand
import nav_system_start1 as old
import second_score as one

base, REAL_M, TOLD_M, SEED = one.base, 2.0, 3.0, 81
base.r17, base.cand = old, cand


def flight(rows, info, key, *start):
    T = np.array([rows[0]["true_x"], rows[0]["true_y"]]); init = tuple(T + np.random.default_rng([SEED, *start]).normal(0, REAL_M, 2)); rng = np.random.default_rng(key)
    B = [eg.inject(rows, k, rng) for k in eg.INJECT.values()]; return len(rows), base.two(rows, init, info, TOLD_M), [[q[1] for q in base.two(eg.mislead_strips(rows, b), init, info, TOLD_M)] for b in B], one.added(rows)


def job(a):
    what, *q = a
    if what == "dev":
        site, loop = q; info = eg.map_info(site); n = int(loop[4:]); return [flight(base.s.dev_rows(site, loop), info, [eg.INJ_SEED, n, len(site)], zlib.crc32(site.encode()), n)] if info["status"] == "certified" else []
    if what == "random":
        from strip_eval import SWARM, npz_rows, to_channel
        site, bound = q; info = dict(status="certified", map_bias_bound_m=bound); z, w = (np.load(SWARM / d / f"{site}.npz") for d in ("wave2_strips", "wave1"))
        return [flight([dict(f, reason=f.get("reason") or "") for f in to_channel(npz_rows(w, k), npz_rows(z, k))], info, [eg.INJ_SEED, int(k)], int(k)) for k in sorted({x.split("/")[0] for x in z.files})]
    name, k, rows, info = q; return [flight([dict(f, reason="") for f in rows], info, [eg.INJ_SEED, k], k)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["dev", "random", "veraval"]); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    if a.what == "dev":
        J = [("dev", q, l.name) for q in base.s.dev_sites() for l in sorted((eg.GAUNTLET / q).glob("loop*"))]
    elif a.what == "random":
        from strip_eval import SWARM
        D = [json.loads(q.read_text()) for q in sorted((SWARM / "wave2_strips").glob("r*.json"))]; J = [("random", d["site"], d["map_bound_m"]) for d in D if d.get("map_status") == "certified" and "error" not in d]
    else:
        import india
        import india_mapcheck as mc
        C = {}
        for b in india.SITES["veraval"]["blocks"]:
            im, _ = india.block_images("veraval", b)
            for w, (ox, oy) in zip("abcd", india.windows(100)):
                for mp, cam in india.SITES["veraval"]["pairs"]:
                    C[b, mp, cam, w] = mc.check(mc.window(im[mp], ox, oy), [mc.window(im[d], ox, oy) for d in im if d not in (mp, cam)])
        J = [("veraval", n, k, r, C[(*n.split("_")[:3], n[-1])]) for n, k, r in india.flights("veraval", 100)]; assert all(j[4]["status"] == "certified" for j in J)
    with Pool(a.workers) as p:
        F = [f for r in p.imap(job, J) for f in r]
    K = list(eg.INJECT); print(f"{a.what}: {len(F)} flights, {sum(f[0] for f in F)} frames, start {REAL_M:g} m wrong per axis, told {TOLD_M:g} m\n\n| | Available | Hazardous / misleading | {' | '.join(K)} | Sum |\n|{'---|' * (len(K) + 4)}")
    for v, n in enumerate(("round 17 + start", "+ second opinion")):
        I = np.sum([[k[v] for k in f[2]] for f in F], 0); print(f"| {n} | {100 * sum(f[1][v][0] for f in F) / sum(f[0] for f in F):.2f} % | {sum(f[1][v][1] for f in F)} / {sum(f[1][v][2] for f in F)} | {' | '.join(map(str, I))} | {I.sum()} |")
    A = np.sum([f[3] for f in F], 0); print(f"\nMatches added: {A[0]}, more than 10 m off: {A[1]} ({100 * A[1] / max(A[0], 1):.2f} %); accepted before: {A[2]}, more than 10 m off: {A[3]} ({100 * A[3] / A[2]:.2f} %)")
    print(f"Flights with more trusted time: {sum(f[1][1][0] > f[1][0][0] for f in F)}, with less: {sum(f[1][1][0] < f[1][0][0] for f in F)}; more hazardous under attack: {sum(sum(k[1] for k in f[2]) > sum(k[0] for k in f[2]) for f in F)}, less: {sum(sum(k[1] for k in f[2]) < sum(k[0] for k in f[2]) for f in F)}")


if __name__ == "__main__":
    main()
