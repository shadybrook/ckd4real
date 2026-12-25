"""A warning against moving ground from the odometry's own numbers (weather_ground.py). Marks: results/weather/PASS_MARKS.md, "warning against moving ground".
Records: still ground on all 48 clear Veraval flights in full, calm and in gusts; moving ground on 12 flights of VER-3 and VER-4 that part 1 did not use. For choosing: still ground of VER-1 and VER-2 and part 1's records of VER-1 and VER-2.
Usage: python weather_ground_warn.py check | record [--workers 4]"""
import argparse
import time
from multiprocessing import Pool

import weather_ground as wg                                                     # first: work folders
import numpy as np

import weather_fly as wf

GUST = dict(wind_mps=6.0, exposure_ms=8.0, vibration_deg=0.3)                    # as level L2 of the gust flights
JUDGE_PICK = (1, 3, 4, 6, 8, 11)
MOVING = [s for s in wg.setting() if s[1] and (s[1]["kind"] == "drift" or (s[0].startswith("traffic") and s[2] in (0.05, 0.1, 0.2)) or (s[1]["kind"] == "swing" and s[2] in (0.4, 0.7)))]
WORK = wf.WORK / "ground_warn"


def job(a):
    what, name, k = a; out = WORK / what / f"{name}_{k}.npz"; t0 = time.time()
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True); still = [("still", None, 0.0)]
        if what == "moving":
            r = wg.record(name, k, MOVING)
        else:
            T = float(wf.stored(name, k)["t"][-1]); r = wg.record(name, k, still, seconds=int(T), start=0.0, gust=GUST if what == "gust" else None)
        np.savez_compressed(out, **r)
    return what, name, time.time() - t0


def jobs():
    B = {b: wf.prepare(b) for b in wf.BLOCKS}; S = [(w, j[0], j[1]) for b in B for j in B[b] for w in ("calm", "gust")]; return S + [("moving", B[b][i][0], B[b][i][1]) for b in ("VER-3", "VER-4") for i in JUDGE_PICK]


def check():
    p = sorted(wg.WORK.glob("VER-1*.npz"))[0]; z = np.load(p); n, k = p.stem.rsplit("_", 1); r = wg.record(n, int(k), [wg.setting()[0]], seconds=5); assert np.array_equal(r["short"][0], z["short"][0][:10]) and np.array_equal(r["long"][0], z["long"][0][:2]); print("the same numbers as in part 1")
    t0 = time.time(); r = wg.record(n, int(k), [("still", None, 0.0)], seconds=10, gust=GUST); print(f"gust: {(time.time() - t0) / 21:.2f} s a picture; speed {r['speed']:.1f} m/s; false shift over 10 s {np.hypot(*r['short'][0][:, 1:3].sum(0)):.2f} m (short), {np.hypot(*r['long'][0][:, 1:3].sum(0)):.2f} m (long); inliers {r['short'][0][:, 3].mean():.2f} / {r['long'][0][:, 3].mean():.2f}; {len(MOVING)} moving settings")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["check", "record"]); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    if a.what == "check":
        check()
    else:
        with Pool(a.workers) as pool:
            for w, n, s in pool.imap(job, jobs()):
                print(w, n, f"{s:.0f} s", flush=True)
