"""Table of the flights with odometry from the pictures. Usage: python summary.py FOLDER (practice, or . for the judged ones)"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sim" / "s0"))
import india_real as R                                                           # noqa: E402

print("| Season | Flights | Minutes | Trusted | Hazardous / misleading | Largest error while trusted | Accepted matches, over 10 m off | Motion sensing lost | Its error over the way of a step, rms per axis |\n|---|---|---|---|---|---|---|---|---|")
for d in sorted((Path(__file__).resolve().parent / sys.argv[1]).glob("*_seen")):
    A = []
    for p in sorted(d.glob("*.npz")):
        z = np.load(p)
        for k in z.files:
            if k.endswith("/rows"):
                r = z[k]; c = {x: r[:, i] for i, x in enumerate(R.COLS)}; s = z[k[:-5] + "/steps"][1:]; e = np.hypot(c["est_x"] - c["true_x"], c["est_y"] - c["true_y"]); t = c["pl"] < 15; off = np.hypot(c["v2_est_x"] - c["shot_x"], c["v2_est_y"] - c["shot_y"]); a = c["accepted"] > 0; ok = c["lost"][1:].astype(int) % 2 == 0
                A.append((len(r), t.sum(), (t & (e > 15)).sum(), (e > c["pl"]).sum(), e[t].max() if t.any() else 0, a.sum(), (a & (off > 10)).sum(), (~ok).sum(), ((s[ok, 2:4] - s[ok, :2]) ** 2).mean(), (s[ok, :2] ** 2).mean()))
    if A:
        A = np.array(A, float); S = A.sum(0); print(f"| {d.name[:-5]} | {len(A)} | {S[0] / 120:.0f} | {100 * S[1] / S[0]:.1f} % | {S[2]:.0f} / {S[3]:.0f} | {A[:, 4].max():.1f} m | {S[5]:.0f}, {S[6]:.0f} | {100 * S[7] / S[0]:.1f} % | {100 * np.sqrt(A[:, 8].mean() / A[:, 9].mean()):.1f} % |")
