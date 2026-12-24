"""Attacks that reach the strips too (results/strips/PASS_MARKS.md, "A gap in the attack test"). Dev sites only. The exam and its scorer stay as they are: only what the strips say under attack changes.
Usage: python strip_attack.py [--strips S1] [--workers N]"""
import argparse
import json
from dataclasses import replace
from multiprocessing import Pool

import numpy as np

import evaluate_gauntlet as eg
import nav_system_s1strips as s1
import nav_system_s1witness as s14
from estimator import FIX_FIELDS
from evaluate_v2 import load
from frontend import V2
from gates import stage1
from seq_fuse import EVERY_M, SEQ
from seq_surfaces import dev_sites

ORIG, NOW = s1.with_strips, dict(form="exam", hit=None)
FORMS = ["exam", "dropped", "fooled"]


def with_strips(frames):
    """The strips of the exam's table, changed where their 400 m hold attacked pictures (every second frame is one of a strip's pictures)."""
    out, hit = ORIG(frames), NOW["hit"]
    if NOW["form"] == "exam" or hit is None or not hit.any():
        return out
    odo = np.array([[f["odo_x"], f["odo_y"]] for f in frames]); path = np.r_[0, np.cumsum(np.hypot(*np.diff(odo, axis=0).T))]; last, issued = None, -np.inf
    for i, f in enumerate(out):
        if hit[i]:
            last = np.array([frames[i]["v2_est_x"], frames[i]["v2_est_y"]]) - odo[i]
        looks = np.arange(0, i + 1, 2); looks = looks[path[i] - path[looks] < SEQ.length_m]; share = hit[looks].mean()
        if share > 0 and str(f.get("reason", "")).startswith("strip:"):
            f["reason"] = ""
        if NOW["form"] == "fooled" and share >= 0.5 and not hit[i] and path[i] - issued >= EVERY_M and not stage1(f, V2)[0]:
            f["reason"] = "strip:" + " ".join(repr(float(q)) for q in [*(odo[i] + last), *[f[c] for c in FIX_FIELDS]]); issued = path[i]
    return out


s1.with_strips = with_strips


def job(a):
    site, loop, kind = a; s1.FILTER = replace(s1.FILTER, strips=kind); rows, out = load(eg.GAUNTLET / site / loop / "frames.csv"), {}
    NOW.update(form="exam", hit=None); n = eg.score_loop(s14, rows, site); out["natural"] = (n["available"], n["frames"], n["hmi"], n["mi"])
    for name, system in (("strips", s1), ("strips + witnesses", s14)):
        for form in FORMS:
            rng, R = np.random.default_rng([eg.INJ_SEED, int(loop[4:]), len(site)]), []
            for span in eg.INJECT.values():
                bad = eg.inject(rows, span, rng); NOW.update(form=form, hit=np.array([(x["v2_est_x"], x["v2_est_y"], x["v2_reason"]) != (y["v2_est_x"], y["v2_est_y"], y["v2_reason"]) for x, y in zip(rows, bad)]))
                R.append(eg.score_loop(system, bad, site)["hmi"])
            out[name, form] = R
    return site, out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--strips", default="S1"); ap.add_argument("--workers", type=int, default=1); a = ap.parse_args(); J = [(s, p.name, a.strips) for s in dev_sites() for p in sorted((eg.GAUNTLET / s).glob("loop*"))]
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
