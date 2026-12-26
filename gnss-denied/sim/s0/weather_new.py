"""New Veraval flights (same photos, new loops and noise: k + 300000) for the second try of the warning against moving ground and for the flights over wide water. Marks: results/weather/PASS_MARKS.md, "second try" and "wide water".
Usage: python weather_new.py check | still | moving | water | matches [--workers 4]      (finished files are skipped)"""
import argparse
import time
from multiprocessing import Pool

import weather_ground as wg                                                     # first: work folders
import numpy as np

import weather_fly as wf
from weather_ground_warn import GUST, MOVING

NEW, PICK, HALF = 300000, (2, 7, 9), 1                                             # HALF: which half of the 48 flights goes over wide water
WATER = [s for s in wg.setting() if s[1] and s[1]["kind"] == "drift" and s[1]["v"] > 0.4 and s[2] in (0.3, 0.5, 0.7)]
WORK = wf.WORK / "ground_new"


def job(a):
    if isinstance(a[1], tuple):                                                    # the shares of one flight one after another: they use the same files in the work folder
        return [job((a[0], s, a[2])) for s in a[1]][-1][:1] + ("all shares",) + (a[2][0], 0.0)
    what, share, j = a; name, k = j[0], j[1] + NEW; out = WORK / (f"{what}{100 * share:.0f}" if share else what) / f"{name}_{k}.npz"; t0 = time.time()
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True); T = int(wg.prepared(name, k)[1].period_s); still = [("still", None, 0.0)]
        if what == "matches":
            (_, _, err), r, _ = wf.fly(((name, k, *j[2:]), dict(flooded_share=share))); assert not err, err
        else:
            r = wg.record(name, k, MOVING) if what == "moving" else wg.record(name, k, WATER if what == "water" else still, seconds=T, start=0.0, gust=GUST if what == "gust" else None)
        np.savez_compressed(out, **r)
    return what, share, name, time.time() - t0


def jobs(what):
    B = {b: wf.prepare(b) for b in wf.BLOCKS}; F = [j for b in B for j in B[b]]; W = F[1::2] if HALF == 2 else F[::2]
    return dict(still=[(w, 0, j) for j in F for w in ("calm", "gust")], moving=[("moving", 0, B[b][i]) for b in B for i in PICK], water=[("water", 0, j) for j in W], matches=[("matches", (0.3, 0.5, 0.7), j) for j in W])[what]


def check():
    """The water of the pictures for the odometry and of those for the matcher must be the same ground."""
    import realism
    j = jobs("water")[0]; name, k = j[2][0], j[2][1] + NEW; s, loop = wg.prepared(name, k); n = [(q[0], q[2]) for q in WATER]; print(len(WATER), "water settings", n, f"flight of {loop.period_s:.0f} s, {loop.p.mean_speed_mps:.1f} m/s")
    a = wg.Scene(s.world_tex, s.world_dem, WATER[1][1], 0.5, k).wet.data; b = realism.flood(s.world_tex, s.world_dem, dict(realism.SPEC, flooded_share=0.5), k)[1].data; assert np.array_equal(a, b); print("same water; share", a.mean())
    t0 = time.time(); wg.record(name, k, WATER, seconds=10, start=0.0); print(f"{(time.time() - t0) / 21:.2f} s a picture"); t0 = time.time(); r = wf.fly(((name, k, *j[2][2:]), dict(flooded_share=0.5))); c = r[1]; print(f"matches: {time.time() - t0:.0f} s, error {r[0][2]}, {len(c['t'])} frames, {np.mean([not x for x in c['v2_reason']]):.0%} with a match, last frame {c['t'][-1]} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", nargs="+", choices=["check", "still", "moving", "water", "matches"]); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--half", type=int, default=1); a = ap.parse_args(); HALF = a.half
    for w in a.what:
        if w == "check":
            check(); continue
        J = jobs(w); t0 = time.time()
        with Pool(a.workers) as pool:
            for i, r in enumerate(pool.imap(job, J)):
                print(i + 1, len(J), *r[:3], f"{r[3]:.0f} s, total {(time.time() - t0) / 60:.0f} min", flush=True)
