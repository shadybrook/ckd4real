"""Strips in their own channel (FilterConfig.strips) against no strips. Marks: results/strips/PASS_MARKS.md. Same functions as the locked scorer.
Usage: python strip_eval.py dev --base DIR --strips DIR [--forms S1 S2] [--seeds 6]        python strip_eval.py random [--forms S1]"""
import argparse
import math
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import evaluate_gauntlet as eg
import nav_system as nav
from estimator import run_filter
from evaluate_v2 import load
from seq_fuse import to_channel
from seq_surfaces import dev_sites

SWARM = eg.ROOT / "results" / "swarm"


def system(form):
    def navigate(frames, init, sig, map_info=None):
        if map_info["status"] != "certified":
            frames = [dict(f, v2_reason="map_uncertified") for f in frames]
        return run_filter(frames, init, sig, replace(nav.FILTER, map_bias_bound_m=nav.map_bound(map_info), strips=form), nav.GATES)
    return SimpleNamespace(navigate=navigate)


def score(rows, site, rngs, form):
    n = eg.score_loop(system(form), rows, site)
    return n["available"], n["frames"], n["hmi"], n["mi"], np.array([[eg.score_loop(system(form), eg.inject(rows, k, rng), site)["hmi"] for k in eg.INJECT.values()] for rng in rngs])


def dev_job(a):
    site, loop, base, strips, forms, seeds = a; k = int(loop[-3:]); b, q = (load(Path(d) / site / loop / "frames.csv") for d in (base, strips))
    return site, {f: score(to_channel(b, q) if f else b, site, [np.random.default_rng([eg.INJ_SEED + 1000 * i, k, len(site)]) for i in range(seeds)], f) for f in forms}


def npz_rows(z, k):
    c = {q.split("/")[1]: z[q] for q in z.files if q.startswith(f"{k}/")}
    return [{q: (str(v[i]) if q == "v2_reason" else None if np.isnan(v[i]) else float(v[i])) for q, v in c.items()} for i in range(len(c["t"]))]


def random_job(a):
    site, bound, forms = a; eg.map_info = lambda s: dict(status="certified", map_bias_bound_m=bound); z, w = (np.load(SWARM / d / f"{site}.npz") for d in ("wave2_strips", "wave1")); R = []
    for k in sorted({q.split("/")[0] for q in z.files}):
        q, b = npz_rows(z, k), npz_rows(w, k); assert len(q) == len(b) and all((x["strip"] == 1) == (x["v2_est_x"] != y["v2_est_x"] or x["v2_reason"] != y["v2_reason"]) for x, y in zip(q, b)), (site, k)
        R.append({f: score(to_channel(b, q) if f else b, site, [np.random.default_rng([eg.INJ_SEED, int(k)])], f) for f in forms})
    return site, R


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["dev", "random"]); ap.add_argument("--base"); ap.add_argument("--strips"); ap.add_argument("--forms", nargs="+", default=["S1"]); ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--workers", type=int, default=4); ap.add_argument("--only", action="store_true", help="dev: leave out the row without strips"); a = ap.parse_args(); forms = ([] if a.only else [""]) + a.forms; kinds = list(eg.INJECT)
    with Pool(a.workers) as pool:
        if a.what == "dev":
            import json
            R = pool.map(dev_job, [(s, p.name, a.base, a.strips, forms, a.seeds) for s in dev_sites() for p in sorted((Path(a.base) / s).glob("loop*"))], chunksize=1); terrain = json.loads(eg.LOCK.read_text())["sites"]
            print("| Dev flights | Available (mean of ground classes) | Hazardous / misleading | Attacks, exam's placement: " + " / ".join(kinds) + f" | Sum | Mean of {a.seeds} placements, by kind | Sum |\n|---|---|---|---|---|---|---|")
            for f in forms:
                cls = {}
                for s in dev_sites():
                    r = [x[1][f] for x in R if x[0] == s]; cls.setdefault(terrain[s]["terrain"], []).append(sum(x[0] for x in r) / sum(x[1] for x in r))
                I = sum(x[1][f][4] for x in R)
                print(f"| {f or 'none'} | {100 * np.mean([np.mean(v) for v in cls.values()]):.2f} % | {sum(x[1][f][2] for x in R)} / {sum(x[1][f][3] for x in R)} | {' / '.join(map(str, I[0]))} | {I[0].sum()} | {' / '.join(f'{v:.0f}' for v in I.mean(0))} | {I.sum(1).mean():.0f} |")
            return
        import json
        S = [json.loads(p.read_text()) for p in sorted((SWARM / "wave2_strips").glob("r*.json"))]; S = [d for d in S if d.get("map_status") == "certified" and "error" not in d]
        R = pool.map(random_job, [(d["site"], d["map_bound_m"], forms) for d in S], chunksize=1)
    print(f"{len(R)} random sites, {sum(len(r) for _, r in R)} flights\n\n| | Available | Hazardous / misleading | " + " | ".join(kinds) + " | Sum |\n|" + "---|" * (len(kinds) + 4))
    T = {f: (100 * np.array([sum(x[f][0] for x in r) / sum(x[f][1] for x in r) for _, r in R]), np.array([sum(x[f][4][0] for x in r) for _, r in R])) for f in forms}
    for f in forms:
        q = [x[f] for _, r in R for x in r]; print(f"| {f or 'none'} | {100 * sum(x[0] for x in q) / sum(x[1] for x in q):.1f} % | {sum(x[2] for x in q)} / {sum(x[3] for x in q)} | " + " | ".join(map(str, T[f][1].sum(0))) + f" | {T[f][1].sum()} |")
    for f in forms[1:]:
        d = T[f][0] - T[""][0]; e = T[f][1] - T[""][1]; se = lambda v: v.std(ddof=1) / math.sqrt(len(v))
        print(f"\n{f} minus none, per site: available {d.mean():+.1f} points (+- {se(d):.1f}), sites worse {int((d < -0.05).sum())}; hazardous under attack " + ", ".join(f"{k} {e[:, i].mean():+.2f} (+- {se(e[:, i]):.2f})" for i, k in enumerate(kinds)) + f", all {e.sum(1).mean():+.2f} (+- {se(e.sum(1)):.2f})")


if __name__ == "__main__":
    main()
