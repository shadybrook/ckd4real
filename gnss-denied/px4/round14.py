"""Round 14 live, with the repaired strips S3 (results/strips/PASS_MARKS.md): strips of ground (sim/s0/seq_*.py) and weak matches as witnesses (sim/s0/witness.py), one frame at a time. Marks: results/live14/PASS_MARKS.md.

LiveStrips does per frame what seq_surfaces.py, seq_fuse.decide_loop and fuse_loop do with a stored flight: same functions, same constants, same order. test_round14.py compares it with the exam's table.
Two things exist only in a live flight:
- A hover adds no ground. Odometry noise would count as new ground, so a picture is looked at only when the vehicle has moved MOVE_M since the last look, and path flown in between does not count otherwise.
- When the ground lock corrects the past (flight.renavigate), the strip starts afresh: its looks were laid along the old odometry."""
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sim" / "s0"))
import attitude                                                                  # noqa: E402
import online                                                                    # noqa: E402
from frontend import V2                                                          # noqa: E402
from gates import stage1                                                         # noqa: E402
from matcher_struct import edge_channels                                         # noqa: E402
from matcher_v2 import lcn                                                       # noqa: E402
from recover import as_text                                                      # noqa: E402
from seq_fuse import EVERY_M, RULE, SCORE_MIN, SEQ                               # noqa: E402
from seq_ground import HeldStill                                                 # noqa: E402
from seq_match import Look, SequenceMatcher, rank_evidence                       # noqa: E402
from seq_surfaces import CELL_M, LCN_M, REACH_M, ncc_surface, relevel_shift, to_offsets  # noqa: E402
from witness import Witness, weak                                                # noqa: E402

NAME = online.NAME + "+strips3+witness"                                          # as nav_system_s3witness.NAME (tested)
GROUND = Path(__file__).resolve().parents[1] / "results" / "strips" / "ground"   # seq_ground.py's maps, from archive photos, made before the flight
EVERY, MOVE_M, WARP_M = 2, 2.0, 6.0


class Filter14(online.OnlineFilter):
    """Round 12 that also hears strips (in the frame's own channel "reason") and whose level witnesses can raise, never lower."""

    def __init__(self, init_xy, init_sigma_m, map_info):
        keep = online.FILTER; online.FILTER = replace(keep, strips="S3")
        try:
            super().__init__(init_xy, init_sigma_m, map_info)
        finally:
            online.FILTER = keep
        self.witness = Witness()

    def step(self, f):
        o = super().step(f); f = self.prev                                      # after a loss of the odometry: with the bridge laid over it, as lost.bridge
        if f.get("odo_lost"):                                                   # as lost.watch: a test hears each stretch with odometry by itself
            self.witness = Witness()
        elif self.certified:
            match = (f["v2_est_x"], f["v2_est_y"]) if weak(f, online.GATES) else None
            o["witness"] = self.witness.step(f["t"], (f["odo_x"], f["odo_y"]), (o["est_x"], o["est_y"]), match); o["pl"] = max(o["pl"], o["witness"])
        return o


class LiveStrips:
    def __init__(self, map_tex, map_dem, stable, feats=None):
        """stable(x, y, half_m) -> bool: seq_ground.HeldStill. feats: both matchers' map features, if made already."""
        self.dem, self.res = map_dem, map_tex.res; grey = None if feats else map_tex.data * np.float32(255.0)
        self.feats = feats or (lcn(grey, LCN_M / self.res)[..., None], edge_channels(grey, self.res))
        self.match, self.n, self.issued, self.log = SequenceMatcher(SEQ, stable), 0, -math.inf, []
        self.path, self.odo, self.sens = 0.0, None, {}

    @classmethod
    def of_site(cls, site):
        """None where no ground map from archive photos was made (all Indian places): then there are no strips, as in the stored flights there."""
        return cls(site.map_tex, site.map_dem, HeldStill(site.name, GROUND, RULE).stable) if (GROUND / f"{site.name}.npz").exists() else None

    def reset(self):
        self.match.looks, self.sens, self.odo = [], {}, None

    def step(self, f, prep, c, r, shift=(0.0, 0.0)):
        """f: this frame after fusion, with odometry. prep: navfix._prepare's patch (or its reason, a text), made with the pose c, r. Adds a strip to f["reason"] when one is due and has won.
        shift: only for the comparison with the exam's flights, whose attitude error was replaced afterwards (r is then the replaced attitude)."""
        i, self.n, odo = self.n, self.n + 1, np.array([f["odo_x"], f["odo_y"]], float)
        self.move = 0.0 if self.odo is None else self.move + float(np.hypot(*(odo - self.odo))); self.odo = odo
        if i % EVERY or isinstance(prep, str):
            return
        L = self.match.looks
        if L and np.hypot(*(odo - L[-1].odo)) < MOVE_M:
            self.move = 0.0; return
        self.path += self.move; self.move = 0.0
        ev, org, centre, ground, half, sens = self.look(prep, c, r, odo, shift)
        if ev is None:
            return
        self.match.add(Look(i, self.path, odo, centre, ground, half, ev, org)); self.sens[i] = sens; self.sens = {q.frame: self.sens[q.frame] for q in self.match.looks}
        if stage1(f, V2)[0] or self.path - self.issued < EVERY_M:
            return
        d = self.match.decide()
        if d is None:
            return
        self.log.append((i, d["score"], *(d["offset"] + odo)))
        if d["score"] > SCORE_MIN:
            self.issued = self.path; f["reason"] = as_text(d["offset"] + odo, np.average([self.sens[q.frame] for q in d["looks"]], axis=0, weights=d["weights"]))

    def look(self, prep, c, r, odo, shift):
        """seq_surfaces.job for one picture, then seq_fuse's evidence."""
        res, n, reach = self.res, prep["n"], int(math.ceil(REACH_M / self.res)); q = np.clip(np.round(prep["patch"]), 0, 255).astype(np.uint8).astype(np.float32); r0, c0 = prep["rc"] - n // 2, prep["cc"] - n // 2
        S = [ncc_surface(lcn(q, LCN_M / res), self.feats[0], None, r0, c0, reach, "v2"), ncc_surface(edge_channels(q, res), self.feats[1], None, r0, c0, reach, "struct")]
        g, height = attitude.ground(np.asarray(c, float), r, self.dem); wa = np.arange(-math.ceil(REACH_M / WARP_M), math.ceil(REACH_M / WARP_M) + 1) * WARP_M
        wx, wy = relevel_shift(c, g, n * res / 2, self.dem, wa)
        if np.any(shift):
            import cv2
            M = np.float32([[1, 0, -shift[0] / WARP_M], [0, 1, -shift[1] / WARP_M]]); wx, wy = (cv2.warpAffine(w, M, w.shape[::-1], borderMode=cv2.BORDER_REPLICATE) for w in (wx, wy))
        (a, org), (b, _) = (to_offsets(s, res, shift, (wx, wy, WARP_M), c[:2], odo) for s in S); a, b = (x.astype(np.float16).astype(np.float32) for x in (a, b))
        ok = np.isfinite(a).mean() >= 0.5                                        # mostly off the map
        return (rank_evidence(a) + rank_evidence(b)) / 2 if ok else None, org, np.asarray(c[:2]) - odo, g, n * res / 2, attitude.sensitivity(r, height).ravel()
