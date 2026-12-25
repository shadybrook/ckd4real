"""Score the weather flights with the exam's own functions (evaluate_gauntlet.score_loop, inject), next to their clear twins. Marks: results/weather/PASS_MARKS.md.

Map bound: Veraval the fixed 4 m of its clear twins, and beside it the map check's own bound (india_mapcheck.check, never the camera's date); wave sites their certificate.
Usage: python weather_score.py --condition gusts [--workers 4]      writes results/weather/<condition>.md and .json;      python weather_score.py mapcheck      once, needs the photos"""
import argparse
import json
import math
from multiprocessing import Pool

import weather_fly as wf                                                        # first: work folders
import numpy as np

import evaluate_gauntlet as eg
import frontend
import nav_system
import swarm
from gates import stage1

CHECK = wf.OUT / "veraval_map_check.json"


def mapcheck():
    import india
    import india_mapcheck as mc
    out = {}
    for b in wf.BLOCKS:
        im, _ = india.block_images("veraval", b)
        for w, (ox, oy) in zip("abcd", india.windows(100)):
            for mp, cam in india.SITES["veraval"]["pairs"]:
                out[f"{b}_{mp}_{cam}_100{w}"] = mc.check(mc.window(im[mp], ox, oy), [mc.window(im[d], ox, oy) for d in im if d not in (mp, cam)])
    CHECK.write_text(json.dumps(out, indent=0)); print({k: round(v["map_bias_bound_m"], 1) for k, v in out.items()})


def rows_of(c):
    return [{q: (str(c[q][i]) if q == "v2_reason" else None if np.isnan(c[q][i]) else float(c[q][i])) for q in swarm.KEEP + ["v2_reason"]} for i in range(len(c["t"]))]


def score(a):
    name, k, level, cols, infos = a; rows = rows_of(cols); out = {}
    ok = np.array([stage1(f, frontend.V2)[0] for f in rows]); wrong = ok & (cols["match_err_m"] > 10)
    for how, info in infos.items():
        eg.map_info = lambda site: info; s = eg.score_loop(nav_system, rows, name); e = s.pop("errs_available"); rng = np.random.default_rng([eg.INJ_SEED, k])
        s.update(err_p95=float(np.percentile(e, 95)) if e else None, err_max=max(e) if e else None, injected={q: eg.score_loop(nav_system, eg.inject(rows, sp, rng), name)["hmi"] for q, sp in eg.INJECT.items()}); out[how] = s
    return dict(name=name, k=k, level=level, seconds=rows[-1]["t"], fixes=int(ok.sum()), wrong=int(wrong.sum()), wrong_fix_err_max=float(cols["match_err_m"][ok].max()) if ok.any() else None, bounds={h: i["map_bias_bound_m"] for h, i in infos.items()}, score=out)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("what", nargs="?", default="score", choices=["score", "mapcheck"]); ap.add_argument("--condition"); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    if a.what == "mapcheck":
        return mapcheck()
    chk, jobs, info, clear = json.loads(CHECK.read_text()), [], {}, set()
    for lv in wf.CONDITIONS[a.condition]:
        for p in sorted((wf.OUT / a.condition / lv).glob("*.json")):
            z = np.load(p.with_suffix(".npz"))
            for f in json.loads(p.read_text()):
                name, k = f["name"], f["k"]; ver = name.startswith("VER"); w = None if ver else json.loads((wf.WAVE1 / f"{name}.json").read_text())
                infos = dict(main=dict(status="certified", map_bias_bound_m=4.0), check=chk[name]) if ver else dict(main=dict(status=w["map_status"], map_bias_bound_m=w["map_bound_m"])); info[name, k, lv] = f
                jobs.append((name, k, lv, {q.rsplit("/", 1)[1]: z[q] for q in z.files if q.startswith(f"{name}/{k}/")}, infos))
                if (name, k) not in clear:
                    clear.add((name, k)); jobs.append((name, k, "clear", wf.stored(name, k), infos))
    with Pool(a.workers) as pool:
        R = pool.map(score, jobs, chunksize=2)
    levels = ["clear"] + [q for q in wf.CONDITIONS[a.condition] if any(r["level"] == q for r in R)]; kinds = list(eg.INJECT)
    L = [f"# Weather: {a.condition}, {nav_system.NAME}", "", f"Levels: " + "; ".join(f"{q} = {wf.CONDITIONS[a.condition][q]}" for q in levels[1:]) + ". Clear = the stored twins of the same flights.", "",
         "| Flights | Level | Number, hours | Available | Hazardous | Misleading | 95 % error when available, median / worst flight (m) | Matches accepted | Wrong (> 10 m) | Hazardous under attack: " + " / ".join(kinds) + " |", "|" + "---|" * 10]
    for title, how, sel in (("Veraval, fixed 4 m", "main", lambda n: n.startswith("VER")), ("Veraval, map check's bound", "check", lambda n: n.startswith("VER")), ("Wave sites, certificate", "main", lambda n: not n.startswith("VER"))):
        for lv in levels:
            q = [r for r in R if r["level"] == lv and sel(r["name"])]
            if not q:
                continue
            s = [r["score"][how] for r in q]; n = sum(x["frames"] for x in s); fx, wr = sum(r["fixes"] for r in q), sum(r["wrong"] for r in q); e = [x["err_p95"] for x in s if x["err_p95"] is not None]
            L.append(f"| {title} | {lv} | {len(q)}, {sum(r['seconds'] for r in q) / 3600:.1f} | {100 * sum(x['available'] for x in s) / n:.1f} % | {sum(x['hmi'] for x in s)} | {sum(x['mi'] for x in s)} | " + (f"{np.median(e):.1f} / {max(e):.1f}" if e else "-")
                     + f" | {fx} ({100 * fx / n:.1f} %) | {wr} ({100 * wr / max(fx, 1):.2f} %) | " + " / ".join(str(sum(x["injected"][c] for x in s)) for c in kinds) + " |")
    bad = [(r, h, x) for r in R if r["level"] != "clear" for h, x in r["score"].items()]; tw = {(r["name"], r["k"]): r for r in R if r["level"] == "clear"}
    bad.sort(key=lambda b: (-b[2]["hmi"], -b[2]["mi"], -b[0]["wrong"], -(b[2]["err_max"] or 0))); seen, worst = set(), []
    for r, h, x in bad:
        if (key := (r["name"], r["k"], r["level"])) not in seen and len(worst) < 5:
            seen.add(key); f = info[key]; c = tw[key[:2]]["score"][h]
            worst.append(f"- {r['name']} flight {r['k']}, {r['level']} ({h} bound {r['bounds'][h]:.1f} m): {x['hmi']} hazardous, {x['mi']} misleading, {r['wrong']} wrong of {r['fixes']} matches, largest error when available " + (f"{x['err_max']:.1f} m" if x["err_max"] else "-")
                         + f"; twin {c['hmi']} / {c['mi']}. Flown at {f['speed_mps']:.1f} m/s (clear {f['clear_speed_mps']:.1f}), tilt up to {f['tilt_max_deg']:.0f} deg, body rate {f['rate_p95_dps']:.0f} deg/s (95 %), smear {f['smear_median_px']:.1f} px (median), light left {100 * f['light_left']:.0f} %, under water or drops {100 * f.get('blocked', 0):.0f} %")
    h0 = {h: (sum(r["score"][h]["hmi"] for r, g, _ in bad if g == h), sum(r["score"][h]["mi"] for r, g, _ in bad if g == h)) for h in ("main", "check")}
    L += ["", f"**Mark, 0 hazardous and 0 misleading without attacks:** {'met' if h0['main'] == (0, 0) else 'MISSED'} ({h0['main'][0]} / {h0['main'][1]}). Veraval with the map check's own bound: {h0['check'][0]} / {h0['check'][1]}."]
    foggy = [r for r in R if wf.CONDITIONS[a.condition].get(r["level"], {}).get("visibility_km", 9) <= 0.2]
    if foggy:
        n = sum(r["fixes"] for r in foggy); L += ["", f"**Mark W3, no wrong match at 0.2 km visibility:** {'met' if not sum(r['wrong'] for r in foggy) else 'MISSED'} ({sum(r['wrong'] for r in foggy)} wrong). Old W3, no accepted match at all: {'would be met' if n == 0 else 'would be MISSED'} ({n} accepted)."]
    if a.condition in ("water", "rain"):
        B = [r for r in R if r["level"] != "clear"]; v, u = (sum(r["wrong"] for r in B if r["name"].startswith("VER") == q) for q in (True, False)); new = sum(r["wrong"] for r in B if not tw[r["name"], r["k"]]["wrong"]); cl = sum(r["wrong"] for r in tw.values())
        L += ["", f"**Mark G3, no match at a wrong place:** {'met' if not v + u else 'MISSED'} (Veraval {v}, wave sites {u}, all levels together; clear twins {cl}). In flights whose clear twin has none: {new}."]
    if a.condition == "sun":
        av = {q: {h: (lambda s: sum(x["available"] for x in s) / sum(x["frames"] for x in s))([r["score"][h] for r in R if r["level"] == q]) for h in ("main", "check")} for q in levels}; share = {q: (sum(r["wrong"] for r in R if r["level"] == q), sum(r["fixes"] for r in R if r["level"] == q)) for q in levels}
        L += ["", "**Mark L2, wrong matches at most 0.5 % of the accepted ones, per level:** " + "; ".join(f"{q} {'met' if w <= 0.005 * n else 'MISSED'} ({w} of {n}, {100 * w / max(n, 1):.2f} %)" for q, (w, n) in share.items() if q != "clear") + ".", "",
              "| Sun | Trusted time against clear, fixed 4 m | the same, map check's bound | morning / evening, fixed 4 m | Shadow, median share of the ground | Standing things, median share of the ground (roofs per ha) |", "|" + "---|" * 6]
        for q in levels[1:]:
            z = [r for r in R if r["level"] == q]; d = {(r["name"], r["k"]): info[r["name"], r["k"], q]["sun"] for r in z}; half = lambda side: (lambda K: sum(r["score"]["main"]["available"] for r in z if (r["name"], r["k"]) in K) / max(sum(r["score"]["main"]["available"] for r in R if r["level"] == "clear" and (r["name"], r["k"]) in K), 1))({x for x, y in d.items() if y["side"] == side}); m = lambda c: np.median([y[c] for y in d.values()])
            L.append(f"| {q} | {100 * av[q]['main'] / av['clear']['main']:.0f} % | {100 * av[q]['check'] / av['clear']['check']:.0f} % | {100 * half('morning'):.0f} % / {100 * half('evening'):.0f} % | {100 * m('shadow_share'):.0f} % | {100 * m('crowns_and_hedges_share'):.0f} % ({m('roofs_per_ha'):.1f}) |")
        for h in ("main", "check"):
            good = []
            for q in levels[1:]:                                                    # from the highest sun down, stop at the first that fails
                if av[q][h] < 0.75 * av["clear"][h]:
                    break
                good.append(q)
            L += ["", f"Lowest sun with at least three quarters of the clear trusted time, {h} bound: " + (f"{good[-1][1:]} deg" if good else "none of the levels") + "."]
    L += ["", "Five worst flights:"] + worst; md = "\n".join(L) + "\n"; print(md)
    (wf.OUT / f"{a.condition}.md").write_text(md); (wf.OUT / f"{a.condition}.json").write_text(json.dumps([dict(r, draws=info.get((r["name"], r["k"], r["level"]))) for r in R]))


if __name__ == "__main__":
    main()
