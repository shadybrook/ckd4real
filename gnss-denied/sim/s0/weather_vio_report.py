"""Tables of the odometry replay (weather_vio.py). Marks O1 to O3: results/weather/PASS_MARKS.md. Usage: python weather_vio_report.py veraval | wave      writes results/weather/odometry_<which>.md"""
import json
import sys

import numpy as np

from weather_vio import DRIFT, DROP, LEVELS, OUT, VIO

which = sys.argv[1]; ver = which == "veraval"
R = {s: [r for p in sorted(VIO.glob(f"{s}_*.json")) if p.stem.split("_")[1].startswith("VER") == ver for r in json.loads(p.read_text())] for s in ("round12", "round17")}
tot = lambda q, k: sum(r[k] for r in q); pc = lambda a, b: f"{100 * a / max(b, 1):.1f} %"
n = {lv: len({(r["name"], r["k"]) for r in R["round12"] if r["level"] == lv}) for lv in LEVELS}
L = [f"# Bad odometry, {'Veraval' if ver else 'wave sites'}", "", "Stored gust flights replayed: " + ", ".join(f"{lv} {n[lv]}" for lv in LEVELS) + ". Round 12 is in use; round 17 without strips. Bound: " + ("fixed 4 m; the map check's own bound where named." if ver else "the site's certificate."), "",
     "## Heading drift and scale error", "", "Kept = all stored matches; near = without those at frames where the filter's own prediction is over 60 m off.", "",
     "| Case | Flights | Available, round 12 kept / near | Hazardous 12: kept / near | Misleading 12: kept / near | Prediction off, median / worst 95 % / max (m) | Frames over 60 m | Flights with one | Hazardous under attack, 12 | Round 17: available, hazardous, misleading, under attack (kept) |", "|" + "---|" * 10]
sel = lambda s, bound="main", **k: [r for r in R[s] if r["bound"] == bound and all(r[a] == b for a, b in k.items())]
for d in DRIFT:
    for lv in LEVELS:
        a, b, c = sel("round12", case=d, level=lv, matches="kept"), sel("round12", case=d, level=lv, matches="near"), sel("round17", case=d, level=lv, matches="kept"); f = tot(a, "frames")
        if a:
            L.append(f"| {d}, {lv} | {len(a)} | {pc(tot(a, 'available'), f)} / {pc(tot(b, 'available'), f)} | {tot(a, 'hmi')} / {tot(b, 'hmi')} | {tot(a, 'mi')} / {tot(b, 'mi')} | {np.median([r['pred_p50'] for r in a]):.1f} / {max(r['pred_p95'] for r in a):.0f} / {max(r['pred_max'] for r in a):.0f} | {pc(tot(a, 'far'), f)} | {sum(r['far'] > 0 for r in a)} | "
                     + f"{sum(sum(r['attack'].values()) for r in a)} | " + (f"{pc(tot(c, 'available'), f)}, {tot(c, 'hmi')}, {tot(c, 'mi')}, {sum(sum(r['attack'].values()) for r in c)} |" if c else "- |"))
L += ["", "## Dropouts", "", "Three starts per flight, one dropout per run, all levels together. Safe = the level was under 15 m just before. O3 = dropouts whose level one second in is NOT above the level before.", "",
      "| Dropout | Matches while it lasts | Runs (safe before) | Hazardous 12 / 17 | of these during it | Misleading 12 / 17 | O3 missed 12 / 17 | Safe before: level before -> after 1 s -> at the end, median (m), 12 | Error added in it, median / max (m) |", "|" + "---|" * 9]
for sec, how in DROP:
    for m in ("kept", "blind"):
        c = f"dropout {sec} s, {how}"; a, b = (sel(s, case=c, matches=m) for s in ("round12", "round17"))
        if a:
            q = [r for r in a if r["pl_before"] < 15]; o3 = lambda z: sum(r["pl_1s"] <= r["pl_before"] for r in z); med = lambda k: np.median([r[k] for r in q]); g = [r["err_end"] - r["err_before"] for r in a]
            L.append(f"| {c} | {m} | {len(a)} ({len(q)}) | {tot(a, 'hmi')} / {tot(b, 'hmi')} | {tot(a, 'hmi_during')} / {tot(b, 'hmi_during')} | {tot(a, 'mi')} / {tot(b, 'mi')} | {o3(a)} / {o3(b)} | {med('pl_before'):.1f} -> {med('pl_1s'):.1f} -> {med('pl_end'):.1f} | {np.median(g):.0f} / {max(g):.0f} |")
L += ["", "## Marks", ""]
for s in R:
    for bound in ("main", "check"):
        a = [r for r in R[s] if r["bound"] == bound]
        if a and not (bound == "check" and not ver):
            dr = [r for r in a if r["case"].startswith("dropout")]; rest = [r for r in a if not r["case"].startswith("dropout")]; x = sum(r["pl_1s"] <= r["pl_before"] for r in dr)
            L.append(f"- {s}, {'main bound' if bound == 'main' else 'map check bound'}: O1 {'met' if not tot(a, 'hmi') else 'MISSED'} (drift and scale {tot(rest, 'hmi')}, dropouts {tot(dr, 'hmi')}), O2 {'met' if not tot(a, 'mi') else 'MISSED'} ({tot(rest, 'mi')}, {tot(dr, 'mi')}), O3 {'met' if not x else 'MISSED'} ({x} of {len(dr)} dropouts, {sum(r['pl_1s'] <= r['pl_before'] for r in dr if r['matches'] == 'blind')} of them without matches)")
L += ["", "Every 'near' run settled: " + str(all(r["settled"] for s in R for r in R[s] if "settled" in r)) + ".", "", "Five worst runs, round 12:"]
for r in sorted((r for r in R["round12"] if r["bound"] == "main"), key=lambda r: (-r["hmi"], -r["mi"]))[:5]:
    L.append(f"- {r['name']} flight {r['k']}, {r['level']}, {r['case']}, matches {r['matches']}: {r['hmi']} hazardous, {r['mi']} misleading of {r['frames']} frames, largest error while called safe " + (f"{r['err_max']:.0f} m" if r["err_max"] is not None else "-"))
md = "\n".join(L) + "\n"; print(md); (OUT / f"odometry_{which}.md").write_text(md)
