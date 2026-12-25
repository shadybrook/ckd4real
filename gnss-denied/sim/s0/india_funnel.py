"""Where does the trusted time go over Indian ground? Every output of india_real.py's flights falls into one class; nothing is flown. Usage: python india_funnel.py [--level day] [--second]"""
import argparse

import india_real as R
import numpy as np

WINDOW_S = 15.0


def since(t, hit):
    """Seconds since the last frame with a hit."""
    last, out = -np.inf, np.empty(len(t))
    for i in range(len(t)):
        last = t[i] if hit[i] else last; out[i] = t[i] - last
    return out


def classes(c):
    pl, told, a, u = c["pl"], c["lost"].astype(int) % 2 == 1, since(c["t"], c["accepted"] > 0) <= WINDOW_S, since(c["t"], c["used"] > 0) <= WINDOW_S; trust = pl < 15; rest = ~trust & ~told
    return np.array([trust, told, rest & u, rest & ~u & a, rest & ~u & ~a])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--level", default="day"); ap.add_argument("--second", type=int, nargs="?", const=1, default=0); a = ap.parse_args(); R.SECOND = a.second; T = {}
    for p in sorted((R.OUT / R.FOLDER(a.level)).glob("*.npz")):
        z = np.load(p); T[p.stem] = [{x: z[k][:, i] for i, x in enumerate(R.COLS)} for k in z.files if k.endswith("/rows")]
    T["**all**"] = [c for v in list(T.values()) for c in v]; print(f"Level {a.level}, second way {('shut', 'open', 'open where the map does not repeat')[a.second]}. Share of the time, %.\n\n| Block | Trusted | Odometry reported lost | A match was used within {WINDOW_S:.0f} s, but the level is 15 m or more | A match came within {WINDOW_S:.0f} s, but none was used: waiting for proof | No match for {WINDOW_S:.0f} s | Pictures refused, the right place on top (5 m) | Level over error while trusted, median |\n|" + "---|" * 8)
    for b, F in T.items():
        n = sum(len(c["t"]) for c in F); k = sum(classes(c).sum(1) for c in F); assert k.sum() == n; w = {x: np.concatenate([c[x] for c in F]) for x in R.COLS}; e = np.hypot(w["est_x"] - w["true_x"], w["est_y"] - w["true_y"]); t = w["pl"] < 15
        m = np.hypot(w["v2_est_x"] - w["shot_x"], w["v2_est_y"] - w["shot_y"]); no = (w["accepted"] == 0) & np.isfinite(m); print(f"| {b} | " + " | ".join(f"{100 * q / n:.0f}" for q in k) + f" | {100 * (m[no] < 5).mean():.0f} | {np.median(w['pl'][t] / np.maximum(e[t], 0.1)):.1f} |")
