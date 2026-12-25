"""LOCKED gauntlet scorer. Do not edit to make a candidate look better.

Its SHA-256, and the checksums of every site's imagery, are recorded in results/gauntlet/SCORER_LOCK.json.
The scorer refuses to run if they differ (re-locking is a human decision, logged in the README).

What it does, for a candidate nav system (default: nav_system.py):
1. For every logged gauntlet loop, hide truth from the candidate: it gets only time, VIO odometry,
   the matcher's logged features and estimates, and frame 0's prior position (sigma 25 m).
   A candidate whose navigate() takes a map_info argument also gets the site's map certificate
   (data/sites/<site>/certificate.json: map bias bound and status, made from archive imagery only).
   (Added 2026-12-22 with map certification; systems without map_info score exactly as before.)
   It also gets, per frame, how far a roll, pitch, heading or height error would move this fix
   (fix_d*, attitude.py): computed onboard from the estimated attitude and height, no truth.
   (Added 2026-12-22 by the owner, with flights whose attitude error persists; see README round 5.)
2. Score every output against truth at the locked S1 alert limit (15 m):
     HMI  error > AL while PL < AL     (the integrity failure; S1 limit 1e-4 per output)
     MI   error > PL
     available  PL < AL
3. Repeat with injected confident wrong fixes (single frames, and 10, 30 or 60 s stuck on one wrong
   place), placed with a fixed seed, to measure integrity under attack.
   (30 and 60 s added 2026-12-22 by the owner; single and 10 s keep their placement.)
   Creeps: a confident wrong fix that starts at the truth and moves away at a steady speed in a random direction, one per
   loop, placed so that it fits (added 2026-12-23 by the owner; all earlier kinds keep their placement).
   Strips (added 2026-12-24 by the owner): the exam hands out the strips of ground (400 m of pictures added up), in the
   column reason as "strip:" + position + sensitivity, from one locked table (STRIPS). An attack misleads them too: a
   strip with any attacked picture is not issued, and while half or more of the last 400 m of pictures were attacked, a
   strip at the false place, moved along with odometry, comes every 40 m in frames without a usable single match.
   Attacks on single matches and their placement are as before; systems that ignore strips score as before.
4. Report per site, per terrain class and per split. Dev may be used for tuning; test may not.

Promotion rule for the improvement loop (applied by compare_gauntlet.py, also locked):
  a candidate beats the baseline only if, on DEV, natural HMI stays 0, injected HMI does not
  increase, and mean per-class availability increases. Test results are reported, never optimised.

Usage: python evaluate_gauntlet.py [--system nav_system] [--out results/gauntlet/score_<name>.json]
       python evaluate_gauntlet.py --lock    (record the current scorer and data as locked; human only)
"""

import argparse
import hashlib
import importlib
import inspect
import json
import math
from pathlib import Path

import numpy as np

from evaluate_v2 import load

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
GAUNTLET = ROOT / "results" / "gauntlet"
SITES = ROOT / "data" / "sites"
LOCK = GAUNTLET / "SCORER_LOCK.json"
STRIPS = ROOT / "results" / "strips" / "exam_strips.npz"      # made by strip_exam.py from the flights' own pictures
ALERT_M = 15.0
INIT_SIGMA_M = 25.0
INJ_SEED = 31415
STRIP_LENGTH_M, STRIP_EVERY_M, STRIP_PICTURES = 400.0, 40.0, 2      # a strip adds up every second frame of 400 m; at most one per 40 m
FIX_FIELDS = [f"fix_d{a}_d{b}" for a in "xy" for b in ("roll", "pitch", "yaw", "height")]
VISIBLE = {"t", "odo_x", "odo_y", "est_x", "est_y", "accepted", "reason", "correlation", "v2_reason",
           "v2_est_x", "v2_est_y", "v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin",
           "v2_agree_m", "v2_phase_response"}
VISIBLE |= {f"fix_d{a}_d{b}" for a in "xy" for b in ("roll", "pitch", "yaw", "height")}   # attitude.py, onboard


class Creep(int):
    """Length in frames, like the other kinds, plus the speed at which the wrong fix moves away from the truth."""

    def __new__(cls, frames, speed_mps):
        c = super().__new__(cls, frames)
        c.speed_mps = speed_mps
        return c


INJECT = {"single": 1, "stuck_10s": 20, "stuck_30s": 60, "stuck_60s": 120,      # frames at 2 Hz
          "creep_18m_60s": Creep(120, 0.3), "creep_36m_120s": Creep(240, 0.3), "creep_30m_30s": Creep(60, 1.0)}


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def lock_state():
    data = {}
    for d in sorted(p for p in SITES.iterdir() if (p / "manifest.json").exists()):
        m = json.loads((d / "manifest.json").read_text())
        data[d.name] = dict(terrain=m["terrain"], split=m["split"],
                            world=m["files"]["world"]["sha256"], map=m["files"]["map"]["sha256"],
                            dem=m["files"]["dem"]["sha256"],
                            certificate=sha_file(d / "certificate.json") if (d / "certificate.json").exists() else None)
    return dict(scorer_sha256=sha_file(__file__), promotion_rule_sha256=sha_file(HERE / "compare_gauntlet.py"),
                alert_m=ALERT_M, init_sigma_m=INIT_SIGMA_M,
                inject_seed=INJ_SEED, strips_sha256=sha_file(STRIPS), sites=data)


def hide_truth(rows):
    return [{k: v for k, v in r.items() if k in VISIBLE} for r in rows]


def inject(rows, span, rng):
    rows = [dict(r) for r in rows]
    dt = rows[1]["t"] - rows[0]["t"]
    if isinstance(span, Creep):
        latest = rows[-1]["t"] - (span + 1) * dt
        if latest <= 20.0:
            return rows                                  # the loop is too short for this creep
        i0, ang = int(round(rng.uniform(20.0, latest) / dt)), rng.uniform(0, 2 * math.pi)
        for j in range(i0, i0 + span):
            r, mag = rows[j], span.speed_mps * (j - i0) * dt
            r.update(v2_reason="", v2_est_x=r["true_x"] + mag * math.cos(ang),
                     v2_est_y=r["true_y"] + mag * math.sin(ang), v2_raw_std=max(r["v2_raw_std"] or 0.0, 20.0),
                     v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
        return rows
    gap = 12.0 + span * dt
    t = rng.uniform(20.0, 20.0 + gap)
    while t + span * dt < rows[-1]["t"]:
        i0 = int(round(t / dt))
        ang, mag = rng.uniform(0, 2 * math.pi), rng.uniform(10, 60)
        for j in range(i0, min(i0 + span, len(rows))):
            r = rows[j]
            r.update(v2_reason="", v2_est_x=r["true_x"] + mag * math.cos(ang),
                     v2_est_y=r["true_y"] + mag * math.sin(ang), v2_raw_std=max(r["v2_raw_std"] or 0.0, 20.0),
                     v2_ncc_best=0.5, v2_ncc_second=0.2, v2_ncc_margin=0.3, v2_agree_m=0.0)
        t += gap + rng.uniform(0, 4.0)
    return rows


def strip_text(values):
    return "strip:" + " ".join(repr(float(v)) for v in values)


def with_strips(rows, table):
    """The flight with its strips. The table is keyed by time, odometry and sensitivities; a flight that is not in it is an error."""
    key = hashlib.sha256(np.array([[r[c] for c in ("t", "odo_x", "odo_y", *FIX_FIELDS)] for r in rows], float).tobytes()).hexdigest()[:24]
    rows = [dict(r) for r in rows]
    for s in table[key]:                                 # frame, position (2), sensitivity (8)
        rows[int(s[0])]["reason"] = strip_text(s[1:])
    return rows


def single_usable(r):
    """Would the front end's gate take this frame's single match? (frontend.V2 through gates.stage1, written out so that the exam does not move with them)"""
    return not r["v2_reason"] and r["v2_raw_std"] >= 4.0 and r["v2_ncc_best"] >= 0.2 and r["v2_ncc_margin"] >= 0.15


def mislead_strips(rows, bad):
    """rows: the flight with strips. bad: the same after inject(). Returns bad with the strips an attack on the pictures would leave."""
    hit = np.array([(a["v2_est_x"], a["v2_est_y"], a["v2_reason"]) != (b["v2_est_x"], b["v2_est_y"], b["v2_reason"]) for a, b in zip(rows, bad)])
    if not hit.any():
        return bad
    out, odo = [dict(r) for r in bad], np.array([[r["odo_x"], r["odo_y"]] for r in bad])
    path, false, issued = np.r_[0.0, np.cumsum(np.hypot(*np.diff(odo, axis=0).T))], None, -math.inf
    for i, r in enumerate(out):
        if hit[i]:
            false = np.array([bad[i]["v2_est_x"], bad[i]["v2_est_y"]]) - odo[i]
        pics = np.arange(0, i + 1, STRIP_PICTURES)
        share = hit[pics[path[i] - path[pics] < STRIP_LENGTH_M]].mean()
        if share > 0 and str(r["reason"]).startswith("strip:"):
            r["reason"] = ""
        if share >= 0.5 and not hit[i] and path[i] - issued >= STRIP_EVERY_M and not single_usable(r):
            r["reason"], issued = strip_text([*(odo[i] + false), *(r[c] for c in FIX_FIELDS)]), path[i]
    return out


def map_info(site):
    p = SITES / site / "certificate.json"
    if not p.exists():
        return None
    c = json.loads(p.read_text())
    return dict(map_bias_bound_m=c["map_bias_bound_m"], status=c["status"])


def score_loop(system, rows, site=None):
    args = (hide_truth(rows), (rows[0]["prior_x"], rows[0]["prior_y"]), INIT_SIGMA_M)
    if "map_info" in inspect.signature(system.navigate).parameters:
        out = system.navigate(*args, map_info=map_info(site))
    else:
        out = system.navigate(*args)
    assert len(out) == len(rows), "candidate must return one output per frame"
    n = len(rows)
    errs = np.array([math.hypot(o["est_x"] - r["true_x"], o["est_y"] - r["true_y"]) for r, o in zip(rows, out)])
    pl = np.array([o["pl"] for o in out])
    avail = pl < ALERT_M
    return dict(frames=n, hmi=int(((errs > ALERT_M) & avail).sum()), mi=int((errs > pl).sum()),
                available=int(avail.sum()), errs_available=errs[avail].tolist())


def aggregate(parts):
    f = sum(p["frames"] for p in parts)
    e = np.array([x for p in parts for x in p["errs_available"]])
    return dict(frames=f, hmi=sum(p["hmi"] for p in parts), mi=sum(p["mi"] for p in parts),
                availability=sum(p["available"] for p in parts) / max(f, 1),
                err_available_m=None if len(e) == 0 else dict(median=float(np.median(e)),
                                                             p95=float(np.percentile(e, 95)), max=float(e.max())))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--system", default="nav_system")
    ap.add_argument("--out", default=None)
    ap.add_argument("--lock", action="store_true")
    args = ap.parse_args()
    state = lock_state()
    if args.lock:
        LOCK.write_text(json.dumps(state, indent=2))
        print(f"locked scorer {state['scorer_sha256'][:12]} and {len(state['sites'])} sites")
        return
    locked = json.loads(LOCK.read_text())
    if locked != state:
        raise SystemExit("SCORER OR DATA CHANGED since lock: refusing to score (re-lock is a human decision)")
    system = importlib.import_module(args.system)
    with np.load(STRIPS) as z:
        table = {k: z[k] for k in z.files}
    res = dict(system=system.describe(), scorer_sha256=state["scorer_sha256"], alert_m=ALERT_M, sites={})
    for site, meta in state["sites"].items():
        loops = sorted(p for p in (GAUNTLET / site).glob("loop*") if (p / "metrics.json").exists())
        nat, inj = [], {k: [] for k in INJECT}
        for ld in loops:
            rows = with_strips(load(ld / "frames.csv"), table)
            nat.append(score_loop(system, rows, site))
            rng = np.random.default_rng([INJ_SEED, int(ld.name[4:]), len(site)])
            for kind, span in INJECT.items():
                inj[kind].append(score_loop(system, mislead_strips(rows, inject(rows, span, rng)), site))
        res["sites"][site] = dict(terrain=meta["terrain"], split=meta["split"], loops=len(loops),
                                  natural=aggregate(nat), injected={k: aggregate(v) for k, v in inj.items()},
                                  _parts=dict(natural=nat, injected=inj))
    summary = {}
    for split in ("dev", "test"):
        classes = {}
        for site, s in res["sites"].items():
            if s["split"] == split and s["loops"]:
                classes.setdefault(s["terrain"], []).append(s)
        per_class = {c: dict(availability=float(np.mean([s["natural"]["availability"] for s in v])),
                             sites=[k for k, s in res["sites"].items() if s in v]) for c, v in classes.items()}
        sites = [s for v in classes.values() for s in v]
        frames = sum(s["natural"]["frames"] for s in sites)
        hmi = sum(s["natural"]["hmi"] for s in sites)
        summary[split] = dict(
            sites=len(sites), loops=sum(s["loops"] for s in sites), frames=frames,
            natural_hmi=hmi, natural_mi=sum(s["natural"]["mi"] for s in sites),
            natural_hmi_upper95_per_output=(3.0 / frames if hmi == 0 and frames else None),
            injected_hmi={k: sum(s["injected"][k]["hmi"] for s in sites) for k in INJECT},
            mean_class_availability=float(np.mean([c["availability"] for c in per_class.values()])) if per_class else None,
            per_class=per_class)
    res["summary"] = summary
    out = Path(args.out) if args.out else GAUNTLET / f"score_{system.NAME.replace('+', '_')}.json"
    slim = json.loads(json.dumps(res))
    for s in slim["sites"].values():
        s.pop("_parts")
    out.write_text(json.dumps(slim, indent=2))

    def pct(x):
        return "-" if x is None else f"{100 * x:.1f}%"

    L = [f"System `{system.NAME}`, scorer `{state['scorer_sha256'][:12]}`, alert limit {ALERT_M:.0f} m", "",
         "| Site | Class | Split | Loops | Available | Error when available med / p95 / max (m) | MI | HMI | HMI injected: single / stuck 10 / 30 / 60 s / creep 18 m in 60 s / 36 m in 120 s / 30 m in 30 s |",
         "|---|---|---|---|---|---|---|---|---|"]
    for site, s in sorted(res["sites"].items(), key=lambda kv: (kv[1]["split"], kv[1]["terrain"], kv[0])):
        n, e = s["natural"], s["natural"]["err_available_m"]
        es = "-" if e is None else f"{e['median']:.1f} / {e['p95']:.1f} / {e['max']:.1f}"
        L.append(f"| `{site}` | {s['terrain']} | {s['split']} | {s['loops']} | {pct(n['availability'])} | {es} | "
                 f"{n['mi']} | {n['hmi']} | {' / '.join(str(s['injected'][k]['hmi']) for k in INJECT)} |")
    L += ["", "| Split | Sites | Frames | Natural HMI (95% bound per output) | Natural MI | Injected HMI: single / stuck 10 / 30 / 60 s / creep 18 m in 60 s / 36 m in 120 s / 30 m in 30 s | Mean class availability |",
          "|---|---|---|---|---|---|---|"]
    for split, s in summary.items():
        b = "" if s["natural_hmi_upper95_per_output"] is None else f" (≤{s['natural_hmi_upper95_per_output']:.1e})"
        L.append(f"| {split} | {s['sites']} | {s['frames']} | {s['natural_hmi']}{b} | {s['natural_mi']} | "
                 f"{' / '.join(str(s['injected_hmi'][k]) for k in INJECT)} | {pct(s['mean_class_availability'])} |")
    md = "\n".join(L) + "\n"
    print(md)
    out.with_suffix(".md").write_text(md)


if __name__ == "__main__":
    main()
