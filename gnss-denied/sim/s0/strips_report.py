"""Strips swarm (swarm_strips.py), base against strips, paired per random development site.
Usage: python strips_report.py [DIR]      (default results/swarm/wave2_strips)"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "results" / "swarm" / "wave2_strips"
A = [json.loads(p.read_text()) for p in sorted(DIR.glob("r*.json"))]
D = [d for d in A if d.get("flights")]
F = [f for d in D for f in d["flights"]]
total = lambda fl, s, k: sum(f[s][k] for f in fl)
avail = lambda d, s: 100 * total(d["flights"], s, "available") / total(d["flights"], s, "frames")
attack = lambda d, s: sum(sum(f[s]["injected_hmi"].values()) for f in d["flights"])

print(f"{len(D)} sites, {len(F)} flights ({sum(f['same_as_wave1'] for f in F)} reproduce wave 1), {len(A) - len(D)} failed; systems {dict(Counter(d['system'] for d in D))}\n")
print("| | Available (all frames) | Sites at 0 % | Natural hazardous / misleading | Worst error while healthy | " + " / ".join(F[0]["base"]["injected_hmi"]) + " |\n|---|---|---|---|---|---|")
for s in ("base", "strips"):
    inj = Counter(); [inj.update(f[s]["injected_hmi"]) for f in F]
    print(f"| {s} | {100 * total(F, s, 'available') / total(F, s, 'frames'):.1f}% | {sum(avail(d, s) == 0 for d in D)} | {total(F, s, 'hmi')} / {total(F, s, 'mi')} | {max(f[s]['err_max'] or 0 for f in F):.1f} m | "
          + " / ".join(str(inj[k]) for k in F[0]["base"]["injected_hmi"]) + " |")
rng = np.random.default_rng(1)
for name, fn in (("availability (points)", avail), ("injected hazards", attack)):
    x = np.array([fn(d, "strips") - fn(d, "base") for d in D]); lo, hi = np.percentile([rng.choice(x, len(x)).mean() for _ in range(5000)], [2.5, 97.5])
    print(f"\nper site, {name}: mean {x.mean():+.2f} (95 % {lo:+.2f} to {hi:+.2f}); up {(x > .5).sum()}, same {(abs(x) <= .5).sum()}, down {(x < -.5).sum()}")
e = [(d["site"], x) for d in D for f in d["flights"] for x in f["strip_errors_m"]]
print(f"\nstrip fixes {len(e)}, median error {np.median([x for _, x in e]):.1f} m, > 10 m: {sum(x > 10 for _, x in e)}", dict(Counter(s for s, x in e if x > 10).most_common()))
