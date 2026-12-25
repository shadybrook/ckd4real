"""Is a photo stretched, and does Sentinel-2 show which one? From results/india_sets/sentinel.md (offsets per block and date) and the direct comparisons in the same file, which do not use Sentinel-2.
A plane per date is fitted to the offsets of all blocks but one; at the block left out it is taken off, and the direct comparison of two dates must shrink. Usage: python india_stretch.py"""
import re
from pathlib import Path

import numpy as np

import fetch_india_sets as sets
import india

T = (Path(__file__).resolve().parents[2] / "results/india_sets/sentinel.md").read_text(); D = ("1023", "1101", "1124")
AT = {**india.SITES["veraval"]["blocks"], **{b: v[2:4] for b, v in sets.BLOCKS.items() if b.startswith("VER")}}
two = lambda c: [float(x) for x in re.match(r"\s*([-+\d.]+) / ([-+\d.]+)", c).groups()]
S = {(r[0], d): two(c) for r in re.findall(r"^\| (VER-\d) \| ([^|]+\)) \| ([^|]+\)) \| ([^|]+\)) \|", T, re.M) for d, c in zip(D, r[1:])}
P = {(b, a, c): two(v) for b, a, c, v in re.findall(r"^\| (VER-\d) \| (\d{4}) - (\d{4}) \| ([^|]+) \|", T, re.M)}
B = sorted({b for b, _ in S}); X = np.array([[1, (AT[b][0] - 644000) / 1000, (AT[b][1] - 2322000) / 1000] for b in B]); print(len(B), "blocks,", len(P), "direct comparisons; from south to north", round(np.ptp(X[:, 2]), 1), "km, west to east", round(np.ptp(X[:, 1]), 1), "km\n")
print("| Photo | offset east changes, m per km north | offset north changes, m per km north | left over after the plane, east / north (rms, m) |\n|---|---|---|---|")
for d in D:
    y = np.array([S[b, d] for b in B]); k, *_ = np.linalg.lstsq(X, y, rcond=None); r = y - X @ k; f = np.sqrt((r ** 2).sum(0) / (len(B) - 3)); print(f"| {d} | {k[2, 0]:+.2f} | {k[2, 1]:+.2f} | {f[0]:.1f} / {f[1]:.1f} |")
old, new, rows = [], [], []
for (b, a, c), v in P.items():
    i = B.index(b); keep = [j for j in range(len(B)) if j != i]; e = {d: X[i] @ np.linalg.lstsq(X[keep], np.array([S[B[j], d] for j in keep]), rcond=None)[0] for d in (a, c)}; w = np.array(v) - (e[a] - e[c]); old.append(np.hypot(*v)); new.append(np.hypot(*w)); rows.append((b, a, c, old[-1], new[-1]))
print("\n| Direct comparison of two dates | median | 95 % | largest |\n|---|---|---|---|"); q = lambda n, v: print(f"| {n} | {np.median(v):.1f} m | {np.percentile(v, 95):.1f} m | {max(v):.1f} m |"); q("as they are", old); q("planes taken off (block left out of the fit)", new)
for a, c in (("1023", "1101"), ("1023", "1124"), ("1101", "1124")):
    q(f"{a} - {c}, as they are", [r[3] for r in rows if r[1:3] == (a, c)]); q(f"{a} - {c}, planes taken off", [r[4] for r in rows if r[1:3] == (a, c)])
