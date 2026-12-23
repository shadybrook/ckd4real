"""Judge S1's moving flight (README, "S1 requirements"): sets s1_moving (with our fixes) and s1_moving_control (without).

A flight passes if the true position stays within 15 m of the commanded point during the hold and the survey, and the filter gives no hazardous output.
It counts only if its control flight (same site, seed, sensor errors, our fixes withheld) leaves 15 m in the survey.
Usage: python s1_mark.py [--with SET] [--control SET]
"""
import argparse
import json
from pathlib import Path

import numpy as np

from flight import PHASES

OUT, LIMIT_M, MIN_FLIGHTS, MIN_SITES = Path(__file__).resolve().parents[1] / "results" / "closed_loop", 15.0, 20, 4


def load(name):
    out = {}
    for p in sorted((OUT / name).glob("*.json")):
        d, z = json.loads(p.read_text()), np.load(p.with_suffix(".npz"))
        c = np.hypot(z["true_x"] - z["cmd_x"], z["true_y"] - z["cmd_y"]); e = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"])
        far = [float(c[z["phase"] == PHASES.index(q)].max()) if (z["phase"] == PHASES.index(q)).any() else float("inf") for q in ("hold", "survey")]
        loop = c[z["phase"] == PHASES.index("confirm")]                         # stricter than the mark: the confirming loop must stay within 15 m too
        far[0] = max(far[0], float(loop.max())) if len(loop) else far[0]
        assert d["vio_bias"] == 0.05, f"{p.name}: not flown with the extra VIO error"
        out[(d["site"], d["seed"])] = (*far, int(((e > LIMIT_M) & (z["pl"] < LIMIT_M)).sum()), float((z["pl"] < LIMIT_M).mean()), d["outcome"])
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--with", dest="full", default="s1_moving"); ap.add_argument("--control", default="s1_moving_control"); a = ap.parse_args()
    A, C = load(a.full), load(a.control)
    print("| Site | Seed | With our fixes: hold / survey max (m) | Hazardous | Healthy | Without: survey max (m) | Counts | Passes |\n|---|---|---|---|---|---|---|---|")
    n, ok, sites = 0, 0, set()
    for k in sorted(A):
        h, s, hz, healthy, how = A[k]
        counts = k in C and C[k][1] > LIMIT_M
        good = h < LIMIT_M and s < LIMIT_M and hz == 0 and how == "flown"
        n += counts; ok += counts and good; sites |= {k[0]} if counts else set()
        print(f"| {k[0]} | {k[1]} | {h:.1f} / {s:.1f} | {hz} | {100 * healthy:.0f}% | {f'{C[k][1]:.1f}' if k in C else 'not flown'} | {'yes' if counts else 'no'} | {'yes' if good else 'NO'} |")
    enough = n >= MIN_FLIGHTS and len(sites) >= MIN_SITES
    print(f"\n{ok} of {n} counting flights pass, on {len(sites)} sites. " + ("S1 MOVING FLIGHT: " + ("PASS" if ok == n else "FAIL") if enough else f"NOT ENOUGH FLIGHTS (need {MIN_FLIGHTS} on {MIN_SITES} sites)"))


if __name__ == "__main__":
    main()
