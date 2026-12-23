"""Tables for the flights of height_flights.py, scored with the exam's own functions and the filter nav_system_r12 (results/height/PASS_MARKS.md).

`fixed80` is not flown separately: today's rule uses 80 m whenever it fits, so without its smaller patches it IS the fixed 80 m patch.
Wrong place = match more than 10 m from where a perfect match would land. Perfect = median error of a perfect match with the same pose error
(linear, attitude.sensitivity), over the same frames.
Usage: python height_report.py --loops 0 --variants today plan low30 wide30 --out h1_loop0 [--set h1|h4_step|h4_drift]
"""

import argparse
import json
import math

import numpy as np

import attitude
import evaluate_gauntlet as eg
import frontend
import height_flights as hf
import nav_system_r12
from evaluate_v2 import load
from gates import stage1

LIMIT_M = lambda agl: 1.0 + 0.01 * agl
BARO_DEM_M = hf.run_s0.BARO_BIAS_M - 0.7                  # estimated minus true height above ground: baro bias less the onboard terrain's bias


def score(rows, name, k, attacks):
    nat = eg.score_loop(nav_system_r12, rows, name)
    out = nav_system_r12.navigate(eg.hide_truth(rows), (rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, map_info=eg.map_info(name))
    e, pl = np.array([math.hypot(o["est_x"] - r["true_x"], o["est_y"] - r["true_y"]) for r, o in zip(rows, out)]), np.array([o["pl"] for o in out])
    rng = np.random.default_rng([eg.INJ_SEED, k, len(name)])
    inj = {q: eg.score_loop(nav_system_r12, eg.inject(rows, span, rng), name)["hmi"] for q, span in eg.INJECT.items()} if attacks else {}
    return dict(nat, claimed_mi=int(((e > pl) & (pl < eg.ALERT_M)).sum()), used=sum(o["used"] for o in out), pl=pl.tolist(), injected=inj)


def one(cols, name, k, fault, fixed80, attacks):
    rows = hf.rows_of(cols)
    if fixed80:
        rows = [dict(r, v2_reason="patch_outside_image") if r["patch_m"] is not None and r["patch_m"] < 79 else r for r in rows]
    ok = np.array([stage1(r, frontend.V2)[0] for r in rows])
    loop, times = hf.flight(name, k, 100)[0::3]
    err = attitude.persistent_errors(times, np.random.default_rng([2718, k, hf.SITES.index(name), 0]))
    s = np.array([[r[q] for q in attitude.FIELDS] for r in rows]).reshape(-1, 2, 4)
    dz = np.array([BARO_DEM_M + hf.FAULTS[fault](t, loop.period_s) for t in times])
    perfect = np.hypot(*(s @ np.column_stack([err, dz])[:, :, None])[:, :, 0].T)
    lost = lambda why: int(sum(r["v2_reason"] == why for r in rows))
    return dict(site=name, loop=k, frames=len(rows), fixes=int(ok.sum()), no_fit=lost("patch_outside_image"), off_map=lost("search_window_off_map"),
                cut=int(np.nansum(cols["cut"])), patch=cols["patch_m"][ok].tolist(), err=[math.hypot(r["v2_est_x"] - r["true_x"], r["v2_est_y"] - r["true_y"]) for r, o in zip(rows, ok) if o],
                wrong=int((cols["match_err_m"][ok] > 10).sum()), match_err=cols["match_err_m"][ok].tolist(), perfect=perfect[ok].tolist(),
                agl=[float(cols["agl_m"].min()), float(cols["agl_m"].max())], filter=score(rows, name, k, attacks))


def pool(p):
    """Flights of one height and variant together."""
    cat = lambda q: np.array([x for f in p for x in f[q]])
    e, n = cat("err"), sum(f["frames"] for f in p)
    q = lambda a, w: float(np.percentile(a, w)) if len(a) else None
    s = lambda key: sum(f[key] for f in p)
    g = lambda key: sum(f["filter"][key] for f in p)
    return dict(flights=len(p), frames=n, fix_share=s("fixes") / n, no_fit=s("no_fit") / n, off_map=s("off_map") / n, cut=s("cut") / n, patch_m=q(cat("patch"), 50),
                err=[q(e, 50), q(e, 95), q(e, 100)], perfect_p50=q(cat("perfect"), 50), match_p50=q(cat("match_err"), 50), over10=int((e > 10).sum()), wrong=s("wrong"),
                availability=g("available") / n, hmi=g("hmi"), mi=g("mi"), claimed_mi=g("claimed_mi"), used=g("used") / n, pl_p50=q([x for f in p for x in f["filter"]["pl"]], 50),
                injected={k: sum(f["filter"]["injected"][k] for f in p) for k in p[0]["filter"]["injected"]})


def choose(path):
    """The rule of the pass marks: fewest hazardous plus misleading, then fewest wrong places, then most frames with a fix (mean over sites and heights)."""
    by = {}
    for key, r in json.loads(path.read_text())["results"].items():
        by.setdefault(key.split("/")[0], []).append(r)
    rank = {v: (sum(r["hmi"] + r["mi"] for r in x), sum(r["wrong"] for r in x), -float(np.mean([s["fix_share"] for r in x for s in r["sites"].values()])))
            for v, x in by.items() if v not in ("today", "fixed80")}
    return min(rank, key=rank.get), rank


def baseline():
    """nav_system_r12 on the exam's flights (constant altitude) at the same sites."""
    p = [eg.score_loop(nav_system_r12, load(d / "frames.csv"), s) for s in hf.SITES for d in sorted((eg.GAUNTLET / s).glob("loop*"))]
    return {q: sum(x[q] for x in p) for q in ("frames", "hmi", "mi", "available")} | dict(loops=len(p))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loops", type=int, nargs="+", default=[0]); ap.add_argument("--variants", nargs="+")
    ap.add_argument("--set", default="h1"); ap.add_argument("--heights", type=int, nargs="+", default=hf.HEIGHTS)
    ap.add_argument("--choose", action="store_true", help="print the variant the rule picks from the table --out"); ap.add_argument("--out", required=True); ap.add_argument("--no-attacks", action="store_true")
    a = ap.parse_args()
    if a.choose:
        print(choose(hf.OUT / f"{a.out}.json")[0])
        return
    base, res = baseline(), {}
    fault = a.set.split("_")[1] if "_" in a.set else "none"
    for v in a.variants:
        src = "today" if v == "fixed80" else v
        for h in a.heights:
            p = []
            for k in a.loops:
                for name in hf.SITES:
                    z = np.load(hf.OUT / a.set / src / f"{name}_loop{k:03d}.npz")
                    p.append(one({q.split("/")[1]: z[q] for q in z.files if q.startswith(f"{h}/")}, name, k, fault, v == "fixed80", not a.no_attacks))
            res[f"{v}/{h}"] = dict(pool(p), sites={s: pool([f for f in p if f["site"] == s]) for s in hf.SITES}, agl=[min(f["agl"][0] for f in p), max(f["agl"][1] for f in p)])
            print(v, h, "done", flush=True)
    rate = base["mi"] / base["frames"]
    f1 = lambda x: "-" if x is None else f"{x:.1f}"
    L = [f"Set `{a.set}`, loops {a.loops}, filter `{nav_system_r12.NAME}`. Exam flights at the same sites: {base['mi']} misleading and {base['hmi']} hazardous in {base['frames']} outputs, "
         f"available {100 * base['available'] / base['frames']:.0f}%.", "",
         "| Patch rule | Height | Patch, median | Frames with a fix | Patch does not fit | Window off / cut at map edge | Fix error median / 95% / worst (m) | Limit | Perfect match | Over 10 m | Wrong place | "
         "Available | PL median | Misleading (PL < 15) | Hazardous | Hazardous, injected: single / stuck 10 / 30 / 60 s / creeps | H1a b c d |", "|" + "---|" * 17]
    for key, r in res.items():
        v, h = key.split("/"); h = int(h)
        marks = [r["hmi"] == 0, r["mi"] / r["frames"] <= rate, r["err"][0] is not None and r["err"][0] < LIMIT_M(h), r["no_fit"] < 0.05]
        r["marks"] = marks
        i = list(r["injected"].values())
        L.append(f"| `{v}` | {h} m | {f1(r['patch_m'])} | {100 * r['fix_share']:.0f}% | {100 * r['no_fit']:.1f}% | {100 * r['off_map']:.0f} / {100 * r['cut']:.0f}% | {' / '.join(f1(x) for x in r['err'])} | {LIMIT_M(h):.2f} | "
                 f"{f1(r['perfect_p50'])} | {r['over10']} | {r['wrong']} | {100 * r['availability']:.0f}% | {f1(r['pl_p50'])} | {r['mi']} ({r['claimed_mi']}) | {r['hmi']} | "
                 f"{' / '.join(map(str, i[:4] + [sum(i[4:])])) if i else '-'} | {' '.join('yes' if m else 'NO' for m in marks)} |")
    L += ["", "Per site: frames with a fix, median fix error, wrong places, available, misleading, hazardous", "", "| Patch rule | Height | " + " | ".join(hf.SITES) + " |", "|---|---|" + "---|" * len(hf.SITES)]
    for key, r in res.items():
        v, h = key.split("/")
        L.append(f"| `{v}` | {h} m | " + " | ".join(f"{100 * s['fix_share']:.0f}%, {f1(s['err'][0])} m, {s['wrong']}, {100 * s['availability']:.0f}%, {s['mi']}, {s['hmi']}" for s in r["sites"].values()) + " |")
    md = "\n".join(L) + "\n"
    print(md)
    (hf.OUT / f"{a.out}.md").write_text(md)
    (hf.OUT / f"{a.out}.json").write_text(json.dumps(dict(loops=a.loops, set=a.set, baseline=base, results=res), indent=1))


if __name__ == "__main__":
    main()
