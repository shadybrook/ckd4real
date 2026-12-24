"""Attacks that reach the strips too (results/strips/PASS_MARKS.md, "A gap in the attack test"). Dev sites only. The exam and its scorer stay as they are: only what the strips say under attack changes.
Usage: python strip_attack.py [--strips S1] [--workers N]        python strip_attack.py random [--workers N]     the 652 flights over random sites, S3 + witnesses"""
import argparse
import json
from dataclasses import replace
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
import nav_system as nav
import nav_system_s1strips as s1
import nav_system_s1witness as s14
from estimator import FIX_FIELDS, run_filter
from evaluate_v2 import load
from frontend import V2
from gates import stage1
from seq_fuse import EVERY_M, SEQ
from seq_surfaces import dev_sites
from witness import watch

ORIG, NOW = s1.with_strips, dict(form="exam", hit=None)
FORMS = ["exam", "dropped", "fooled"]


def reach(out, frames, hit, form):
    """out: the frames with strips, changed where their 400 m hold attacked pictures (every second frame is one of a strip's pictures). frames: the attacked frames, hit: which are attacked."""
    if form == "exam" or hit is None or not hit.any():
        return out
    odo = np.array([[f["odo_x"], f["odo_y"]] for f in frames]); path = np.r_[0, np.cumsum(np.hypot(*np.diff(odo, axis=0).T))]; last, issued = None, -np.inf
    for i, f in enumerate(out):
        if hit[i]:
            last = np.array([frames[i]["v2_est_x"], frames[i]["v2_est_y"]]) - odo[i]
        looks = np.arange(0, i + 1, 2); looks = looks[path[i] - path[looks] < SEQ.length_m]; share = hit[looks].mean()
        if share > 0 and str(f.get("reason", "")).startswith("strip:"):
            f["reason"] = ""
        if form == "fooled" and share >= 0.5 and not hit[i] and path[i] - issued >= EVERY_M and not stage1(f, V2)[0]:
            f["reason"] = "strip:" + " ".join(repr(float(q)) for q in [*(odo[i] + last), *[f[c] for c in FIX_FIELDS]]); issued = path[i]
    return out


def with_strips(frames):
    return reach(ORIG(frames), frames, NOW["hit"], NOW["form"])


def attacked(rows, bad):
    return np.array([(x["v2_est_x"], x["v2_est_y"], x["v2_reason"]) != (y["v2_est_x"], y["v2_est_y"], y["v2_reason"]) for x, y in zip(rows, bad)])


s1.with_strips = with_strips


def job(a):
    site, loop, kind = a; s1.FILTER = replace(s1.FILTER, strips=kind); rows, out = load(eg.GAUNTLET / site / loop / "frames.csv"), {}
    NOW.update(form="exam", hit=None); n = eg.score_loop(s14, rows, site); out["natural"] = (n["available"], n["frames"], n["hmi"], n["mi"])
    for name, system in (("strips", s1), ("strips + witnesses", s14)):
        for form in FORMS:
            rng, R = np.random.default_rng([eg.INJ_SEED, int(loop[4:]), len(site)]), []
            for span in eg.INJECT.values():
                bad = eg.inject(rows, span, rng); NOW.update(form=form, hit=attacked(rows, bad))
                R.append(eg.score_loop(system, bad, site)["hmi"])
            out[name, form] = R
    return site, out


def random_job(a):
    """strip_eval.random_job's flights, attacks and strips; S3 with witnesses, attacks as in the exam and with fooled strips."""
    from strip_eval import SWARM, npz_rows, to_channel
    site, bound = a; info = dict(status="certified", map_bias_bound_m=bound); z, w = (np.load(SWARM / d / f"{site}.npz") for d in ("wave2_strips", "wave1")); cfg = replace(nav.FILTER, map_bias_bound_m=nav.map_bound(info), strips="S3"); R = []

    def run(truth, vis):
        o = watch(vis, run_filter(vis, (truth[0]["prior_x"], truth[0]["prior_y"]), eg.INIT_SIGMA_M, cfg, nav.GATES), nav.GATES); e = np.array([np.hypot(x["est_x"] - f["true_x"], x["est_y"] - f["true_y"]) for x, f in zip(o, truth)]); pl = np.array([x["pl"] for x in o])
        return int((pl < eg.ALERT_M).sum()), int(((pl < eg.ALERT_M) & (e > eg.ALERT_M)).sum()), int((e > pl).sum())
    for k in sorted({q.split("/")[0] for q in z.files}):
        b = npz_rows(w, k); rows = to_channel(b, npz_rows(z, k)); rng = np.random.default_rng([eg.INJ_SEED, int(k)]); I = {"exam": [], "fooled": []}
        for span in eg.INJECT.values():
            bad = eg.inject(rows, span, rng); hit = attacked(rows, bad)
            for form in I:
                I[form].append(run(rows, reach([dict(f) for f in eg.hide_truth(bad)], bad, hit, form))[1])
        R.append((len(rows), run(rows, eg.hide_truth(rows)), I))
    return site, R


def random_main(workers):
    from strip_eval import SWARM
    S = [json.loads(p.read_text()) for p in sorted((SWARM / "wave2_strips").glob("r*.json"))]; S = [d for d in S if d.get("map_status") == "certified" and "error" not in d]
    with Pool(workers) as p:
        R = p.map(random_job, [(d["site"], d["map_bound_m"]) for d in S], chunksize=1)
    F = [f for _, r in R for f in r]; print(f"{len(R)} random sites, {len(F)} flights, S3 + witnesses (round 12 and S1 on the same flights and attacks: random_s1_s2.md)\n\nAvailable {100 * sum(f[1][0] for f in F) / sum(f[0] for f in F):.1f} %, hazardous {sum(f[1][1] for f in F)}, misleading {sum(f[1][2] for f in F)} without attack.\n\n| Strips under attack | {' | '.join(eg.INJECT)} | Sum |\n|{'---|' * (len(eg.INJECT) + 2)}")
    for form in ("exam", "fooled"):
        v = np.sum([f[2][form] for f in F], 0); print(f"| {form} | {' | '.join(map(str, v))} | {v.sum()} |")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", nargs="?", default="dev", choices=["dev", "random"]); ap.add_argument("--strips", default="S1"); ap.add_argument("--workers", type=int, default=1); a = ap.parse_args()
    if a.what == "random":
        return random_main(a.workers)
    J = [(s, p.name, a.strips) for s in dev_sites() for p in sorted((eg.GAUNTLET / s).glob("loop*"))]
    with Pool(a.workers) as p:
        R = p.map(job, J, chunksize=1)
    base = [0, 0, 150, 795, 395, 1656, 0]; print(f"Hazardous outputs under attack, {len(J)} dev flights, the exam's own attacks ({' / '.join(eg.INJECT)}).\n\n| System | What the strips say | Hazardous | Sum | Kinds above round 12 |\n|---|---|---|---|---|\n| Round 12 | no strips | {' / '.join(map(str, base))} | {sum(base)} | |")
    for name in ("strips", "strips + witnesses"):
        for form in FORMS:
            v = np.sum([r[1][name, form] for r in R], 0); print(f"| {name} | {form} | {' / '.join(map(str, v))} | {v.sum()} | {', '.join(k for k, x, b in zip(eg.INJECT, v, base) if x > b) or 'none'} |")
    T, C = json.loads(eg.LOCK.read_text())["sites"], {}
    for s in dev_sites():
        r = [q[1]["natural"] for q in R if q[0] == s]; C.setdefault(T[s]["terrain"], []).append(sum(q[0] for q in r) / sum(q[1] for q in r))
    print(f"\nForm {a.strips} + witnesses without attack: available {100 * np.mean([np.mean(v) for v in C.values()]):.2f} %, hazardous {sum(r[1]['natural'][2] for r in R)}, misleading {sum(r[1]['natural'][3] for r in R)}.")
    print("\nBy site (sum of all kinds), strips + witnesses, exam / dropped / fooled: " + "; ".join(f"{s} " + " / ".join(str(int(np.sum([r[1]['strips + witnesses', f] for r in R if r[0] == s]))) for f in FORMS) for s in dev_sites()))


if __name__ == "__main__":
    main()
