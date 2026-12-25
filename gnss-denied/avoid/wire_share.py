"""How much of a wire must the camera report for the layer to steer clear? A measurement for choosing a camera, no pass mark. Text: MOVING_MARKS.md, end.

Worlds with wires as in extra.py. Of every wire point only a share is reported, in two ways: "points" each point on its own; "pictures" the whole wire in that share of the pictures and not at all in the others. What is not reported shows what lies behind it, as with a real stereo camera.
Usage: python wire_share.py points|pictures SHARE --worlds 21300 21360 [--workers 4] [--save FILE]"""
import argparse
import json
from multiprocessing import Pool

import numpy as np

import extra
import moving
import sim


class Part(extra.Wires):
    share, whole = 1.0, False

    def depth(self, p, r_wc, rng):
        if not hasattr(self, "own"):
            self.own = np.random.default_rng([81, int(1000 * self.share), int(self.whole), int(1e4 * self.speed)])
        state = rng.bit_generator.state; full = super().depth(p, r_wc, rng); after = rng.bit_generator.state; rng.bit_generator.state = state; bare = extra.Base.depth(self, p, r_wc, rng); rng.bit_generator.state = after
        keep = self.own.random() < self.share if self.whole else self.own.random(full.shape) < self.share
        return np.where((full != bare) & ~np.asarray(keep), bare, full)


def one(a):
    kind, share, seed = a; Part.share, Part.whole = share, kind == "pictures"; extra.KINDS["part"] = Part; sim.Avoid = moving.Avoid2; r = extra.one(("part", seed, True)); r.pop("track", None); return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("kind", choices=("points", "pictures")); ap.add_argument("share", type=float); ap.add_argument("--worlds", type=int, nargs=2, default=(21300, 21360)); ap.add_argument("--workers", type=int, default=4); ap.add_argument("--save"); a = ap.parse_args()
    with Pool(a.workers) as pool:
        R = list(pool.imap(one, [(a.kind, a.share, s) for s in range(*a.worlds)], chunksize=1))
    hit = [r for r in R if r["hit"]]; print(f"{a.kind} {100 * a.share:.0f} %: collisions {len(hit)} of {len(R)} (wire {sum(r['what'] == 'wire' for r in hit)}), arrived {100 * np.mean([r['done'] for r in R]):.0f} %, least room {min(r['near'] for r in R) - sim.RADIUS:.2f} m")
    if a.save:
        json.dump(R, open(a.save, "w"))
