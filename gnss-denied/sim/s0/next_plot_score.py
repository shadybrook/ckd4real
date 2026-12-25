"""Scores next_plot.py's output against results/next_plot/PASS_MARKS.md. Usage: python next_plot_score.py FILE"""
import json
import math
import sys

R = json.load(open(sys.argv[1])); sites = sorted({r["site"] for r in R}); tot = [0, 0]; series = []; bad0 = 0; worst = 0.0; n_series = 0
print("| Site | Windows without the truth | Accepted (all wrong) | Share | Series | Windows with the truth | Accepted | of these over 10 m wrong |"); print("|---|---|---|---|---|---|---|---|"); order = []
for s in sites:
    w = a = c = ca = cb = ns = 0; by = {}
    for r in (x for x in R if x["site"] == s):
        for k in range(len(r["shifts"])):
            rows = [q for q in r["rows"] if q[0] == k]; ok = [q for q in rows if q[7]]; D = r["shifts"][k]
            if k == 0:
                c += len(rows); ca += len(ok); cb += sum(math.hypot(q[3], q[4]) > 10 for q in ok); continue
            n_series += bool(rows); w += len(rows); a += len(ok); d = round(math.hypot(*D)); by.setdefault(d, [0, 0]); by[d][0] += len(rows); by[d][1] += len(ok)
            hit = [q for i, q in enumerate(ok) if sum(0 <= q[2] - p[2] <= 10 and math.hypot(q[3] - p[3], q[4] - p[4]) < 6 for p in ok[:i + 1]) >= 3]      # itself and two earlier ones
            if hit:
                ns += 1; series.append((s, r["loop"], k, D, len(ok), len(hit), [hit[0][3], hit[0][4]], [round(max(q[2] for q in hit) - min(q[2] for q in hit), 1)]))
    tot[0] += w; tot[1] += a; bad0 += cb; worst = max(worst, a / max(w, 1)); order.append((a / max(w, 1), ca / max(c, 1), s)); print(f"| {s} | {w:,} | {a} | {100 * a / max(w, 1):.2f} % | {ns} | {c:,} | {100 * ca / max(c, 1):.1f} % | {cb} |")
print(f"\nP1 {tot[1]} of {tot[0]:,} = {100 * tot[1] / tot[0]:.3f} % (mark 0.2)   P2 worst site {100 * worst:.2f} % (mark 1)   P3 {len(series)} of {n_series} series (mark 0)   P4 over 10 m wrong with the truth in the window: {bad0} (mark 0); accepted less often than displaced at: {[s for x, y, s in order if y <= x] or 'no site'}")
for q in series:
    print("  series:", q)
