"""Practice and judging for wires.py. python wire_dev.py moving|wires  points|pictures|none|things  SHARE --worlds A B"""
import argparse
import json
from multiprocessing import Pool

import numpy as np

import extra
import moving
import moving_test
import sim
import wire_share as S
import wires


def one(a):
    who, kind, share, seed, fault = a; sim.Avoid = dict(moving=moving.Avoid2, wires=wires.Avoid3)[who]
    if kind == "things":
        moving.Avoid2, keep = sim.Avoid, moving.Avoid2; moving_test.moving.Avoid2 = sim.Avoid
        try:
            r = moving_test.one(("moving", seed, True))
        finally:
            moving.Avoid2 = keep
        r.pop("track", None); return r
    if kind == "none":
        sim.World = extra.Base; r = sim.fly((seed, True, fault, None))
    else:
        S.Part.share, S.Part.whole = share, kind == "pictures"; extra.KINDS["part"] = S.Part; r = extra.one(("part", seed, True))
    r.pop("track", None); return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("who", choices=("moving", "wires")); ap.add_argument("kind", choices=("points", "pictures", "none", "things")); ap.add_argument("share", type=float); ap.add_argument("--worlds", type=int, nargs=2, default=(0, 60)); ap.add_argument("--fault", default="none"); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--save"); a = ap.parse_args()
    with Pool(a.workers) as pool:
        R = list(pool.imap(one, [(a.who, a.kind, a.share, s, a.fault) for s in range(*a.worlds)], chunksize=1))
    hit = [r for r in R if r["hit"]]; print(f"{a.who}, {a.kind} {100 * a.share:.0f} %, {a.fault}: hit {len(hit)} of {len(R)} (wire {sum(r.get('what') == 'wire' for r in hit)}), arrived {100 * np.mean([r['done'] for r in R]):.1f} %, mean time {np.mean([r['t'] for r in R if r['done']]):.2f} s, least room {min(r['near'] for r in R) - sim.RADIUS:.2f} m, 99 % {np.percentile(np.concatenate([r['ms'] for r in R]), 99):.1f} ms; worlds {[r['seed'] for r in hit]}", flush=True)
    if a.save:
        json.dump(R, open(a.save, "w"))
