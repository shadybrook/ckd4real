"""The random US flights (results/swarm/wave1, 780 stored flights) once more with the map moved to where its dates agree (map_agree.py) and the bound of map_agree.bound. Moving a map moves every match by the same vector, so nothing has to be matched again.
Marks: results/mapcheck/AGREE_MARKS.md. Certificates (offset of every archive year against the map): CERTS. Usage: python map_agree_replay.py CERTS [--sign] [--every N] [--plant METRES] [--workers 2]"""
import argparse
import json
import math
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import evaluate_gauntlet as eg
import map_agree as M
import nav_system as champ
import swarm_replay as S
from estimator import run_filter


def dates(c):
    """Where the map (first) and the archive years say a thing is, metres, the map at 0."""
    return np.array([[0.0, 0.0]] + [[p["offset_east_m"], p["offset_north_m"]] for p in c["pairs"] if p.get("counted")])


def job(a):
    path, cert, plant = a; r = json.loads(Path(path).read_text())
    if not r.get("flights"):
        return None
    z = np.load(path.replace(".json", ".npz")); ok = r["map_status"] == "certified" and cert.exists(); x = dates(json.loads(cert.read_text())) if ok else np.zeros((1, 2)); ok = ok and len(x) > 1; away = np.zeros(2)
    if plant:                                                                    # the map lies wrong by this much more, in a direction of its own: its matches too, and the archive years lie the other way
        w = np.random.default_rng([20261226, int(r["site"][1:])]).uniform(0, 2 * math.pi); away = plant * np.array([math.cos(w), math.sin(w)]); x[1:] -= away
    old = M.frozen(x, 0) if ok else 0.0; c, new = (x.mean(0), M.bound(x, "spread")) if ok else (np.zeros(2), 0.0); out = dict(site=r["site"], ok=ok, n=len(x), old=old, new=new, moved=M.norm(c), rows={})
    for word, b, by in (("now", old, away), ("moved", new, away + c)):
        q = dict(n=0, av=0, hmi=0, mi=0, worst=0.0, inj=dict.fromkeys(eg.INJECT, 0), injav=0)
        for f in r["flights"]:
            v = {k: z[f"{f['k']}/{k}"].astype(float) for k in S.COLS}; v["v2_est_x"], v["v2_est_y"] = v["v2_est_x"] + by[0], v["v2_est_y"] + by[1]; why = z[f"{f['k']}/v2_reason"]
            rows = [dict({k: (None if np.isnan(v[k][i]) else v[k][i]) for k in S.COLS}, v2_reason=str(why[i])) for i in range(len(why))]; cfg = replace(champ.FILTER, map_bias_bound_m=b); q["n"] += len(rows)
            if not ok:
                continue
            def score(rw):
                o = run_filter(rw, (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, cfg, champ.GATES); e = np.array([math.hypot(p["est_x"] - t["true_x"], p["est_y"] - t["true_y"]) for p, t in zip(o, rows)]); return e, np.array([p["pl"] for p in o])
            e, p = score(rows); t = p < eg.ALERT_M; q["av"] += int(t.sum()); q["hmi"] += int((t & (e > eg.ALERT_M)).sum()); q["mi"] += int((e > p).sum()); q["worst"] = max(q["worst"], float(e[t].max()) if t.any() else 0.0)
            rng = np.random.default_rng([eg.INJ_SEED, f["k"]])
            for k, span in eg.INJECT.items() if not plant else ():
                e, p = score(eg.inject(rows, span, rng)); t = p < eg.ALERT_M; q["inj"][k] += int((t & (e > eg.ALERT_M)).sum()); q["injav"] += int(t.sum())
        out["rows"][word] = q
    return out


def sign(certs):
    """Offset of an archive year against the map, in the certificates and as the difference of the two lidar readings."""
    L = json.loads((M.ROOT / "results/swarm/lidar_wave1.json").read_text()); A, B = [], []
    for s, d in L.items():
        p = certs / s / "certificate.json"
        if isinstance(d, dict) and p.exists() and "intensity/map" in d and d["intensity/map"][2] >= 10:
            for q in json.loads(p.read_text())["pairs"]:
                k = next((k for k in d if k.startswith("intensity/") and k.split("/")[1] in (q["date"], q["date"][:4], q["file"])), None)
                if k and q.get("counted") and d[k][2] >= 10:
                    A.append([q["offset_east_m"], q["offset_north_m"]]); B.append(np.array(d[k][:2]) - np.array(d["intensity/map"][:2]))
    A, B = np.array(A), np.array(B); print(len(A), "pairs; median distance of the two, same sign", np.round(np.median(np.hypot(*(A - B).T)), 2), "other sign", np.round(np.median(np.hypot(*(A + B).T)), 2), "size", np.round(np.median(np.hypot(*A.T)), 2)) if len(A) else print("no pairs", list(next(d for d in L.values() if d)))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("certs", type=Path); ap.add_argument("--sign", action="store_true"); ap.add_argument("--every", type=int, default=1); ap.add_argument("--plant", type=float, default=0.0); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    if a.sign:
        return sign(a.certs)
    with Pool(a.workers) as pool:
        R = [x for x in pool.imap_unordered(job, [(str(p), a.certs / p.stem / "certificate.json", a.plant) for p in sorted(S.WAVE.glob("r*.json"))[::a.every]], chunksize=2) if x]
    G = {"all": R, "bound of 6 m or more now": [r for r in R if r["ok"] and r["old"] >= 6]}; print(f"{len(R)} sites, {sum(r['ok'] for r in R)} with a map check that counts" + (f", every map {a.plant:g} m off on top" if a.plant else ""))
    print("| Sites | Map | Trusted | Hazardous / misleading | Largest error while trusted | Attacks, hazardous: " + " / ".join(eg.INJECT) + " | Hazardous per 1,000 trusted, attacks |\n|" + "---|" * 7)
    for g, Q in G.items():
        for w in ("now", "moved"):
            q = [r["rows"][w] for r in Q]; T = lambda k: sum(x[k] for x in q); h = {k: sum(x["inj"][k] for x in q) for k in eg.INJECT}
            print(f"| {g}: {len(Q)} | {w} | {100 * T('av') / max(T('n'), 1):.1f} % | {T('hmi')} / {T('mi')} | {max((x['worst'] for x in q), default=0):.1f} m | {' / '.join(map(str, h.values()))} | {1000 * sum(h.values()) / max(T('injav'), 1):.1f} |")


if __name__ == "__main__":
    main()
