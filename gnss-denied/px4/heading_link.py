"""The heading read from matched pictures, put between the front end and the filter (results/heading/PASS_MARKS.md). A candidate, not in use: chain.FrontEnd and online.OnlineFilter are unchanged and know nothing of it.

HeadingFront   straightens the picture with the heading the filter believes in, reads after a match how far that is still off (sim/s0/heading.py), and gives fix and reading back as if the raw heading had been used:
               the filter's state is the error of the raw heading, so it needs no change of meaning.
HeadingFilter  the filter in use plus one line of evidence: after a fix it has used, the reading goes into the heading error it already carries. A fix that is refused brings no reading.
link(front, filter) joins the two."""
import math
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "sim" / "s0")]
import attitude                                                                  # noqa: E402
import chain                                                                     # noqa: E402
import heading                                                                   # noqa: E402
import online                                                                    # noqa: E402
from frames import rot_z                                                         # noqa: E402
from gates import stage1                                                         # noqa: E402

SIGMA_DEG, FLOOR_DEG, GAIN_MIN, WEAK, GATE = 2.0, 0.7, 0.02, 0.04, 3.0            # a reading's error counted as white (0.64 deg in truth, but alike for about 3 s); a single one's own size; least gain, weak below; refused beyond
YAW, FIELD = 6, "turn_deg"


class HeadingFront(chain.FrontEnd):
    filter = None

    def fix(self, img, c_est, r_est):
        off = float(self.filter.s[YAW]) if self.filter is not None else 0.0; r = rot_z(-off) @ np.asarray(r_est, float) if off else r_est
        real, got = chain.fuse, {}
        def fuse(*a):
            out = real(*a); got["x"], got["y"] = out[0]["v2_est_x"], out[0]["v2_est_y"]; return out             # the place in the map before the height is put right
        chain.fuse = fuse
        try:
            f = super().fix(img, c_est, r)
        finally:
            chain.fuse = real
        prep = self.last[0]
        if got and not isinstance(prep, str) and stage1(f, online.GATES)[0]:
            n, res, m = prep["n"], prep["res"], heading.MARGIN; x, y = (int(round((got[a] - c_est[i]) / res + prep[c] - prep[c0] - n // 2)) - m for i, (a, c, c0) in enumerate((("x", "cc", "c0"), ("y", "rc", "r0")))); s = prep["search"]
            if min(x, y) >= 0 and x + n + 2 * m <= s.shape[1] and y + n + 2 * m <= s.shape[0]:
                deg, gain, _ = heading.turn(np.clip(np.round(prep["patch"]), 0, 255).astype(np.uint8), np.clip(np.round(s[y:y + n + 2 * m, x:x + n + 2 * m]), 0, 255).astype(np.uint8), res)
                if deg is not None and gain >= GAIN_MIN:
                    f[FIELD], f["turn_gain"] = deg + math.degrees(off), gain
        if off and f["v2_est_x"] is not None:
            f["v2_est_x"] += f["fix_dx_dyaw"] * off; f["v2_est_y"] += f["fix_dy_dyaw"] * off
        return f


class HeadingFilter(online.OnlineFilter):
    def step(self, f):
        o = super().step(f)
        if o["used"] and f.get(FIELD) is not None:
            z, sig = math.radians(f[FIELD]) - self.s[YAW], SIGMA_DEG * (1.0 if f["turn_gain"] >= WEAK else 1.4); v = float(self.P[YAW, YAW])
            if z * z < GATE ** 2 * (v + math.radians(FLOOR_DEG) ** 2):
                k = self.P[:, YAW] / (v + math.radians(sig) ** 2); self.s = self.s + k * z; P = self.P - np.outer(k, self.P[YAW]); self.P = 0.5 * (P + P.T); o = dict(o, turned=True, bias=self.s[4:].tolist())
        return o


def link(front, filt):
    front.filter = filt; return front, filt
