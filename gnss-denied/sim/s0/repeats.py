"""Where does a map look like itself somewhere else? Seen from the map photo alone, before the flight (results/second_door/PASS_MARKS.md, second try).
For a patch of the map: both matchers' scores at every other place within REACH_M, 6 m around itself left out. likeness = the best mean of the two scores at one and the same place."""
import math

import cv2
import numpy as np

from matcher_struct import CHANNELS, edge_channels
from matcher_v2 import lcn

REACH_M, OWN_M, LCN_M, BORDER = 200.0, 6.0, 4.0, 4                               # the last three as in the two matchers
LIMIT = 0.20                                                                     # set on the false matches of the 13 wide areas (results/second_door/PASS_MARKS.md), before any flight with it


class Map:
    def __init__(self, grey, res):
        """grey: 0 to 255. Rows may run either way; x and y below are columns and rows of this very array."""
        self.res, self.g, self.v, self.e = res, grey.astype(np.float32), lcn(grey.astype(np.float32), LCN_M / res), edge_channels(grey.astype(np.float32), res)
        self.e2 = (self.e ** 2).sum(2); self.reach = int(round(REACH_M / res)); self.own = int(math.ceil(OWN_M / res))

    def likeness(self, x, y, n):
        """Patch of n x n pixels with its corner at (x, y). (likeness, right, down in metres of the look-alike)."""
        H, W = self.g.shape; x0, y0, x1, y1 = max(0, x - self.reach), max(0, y - self.reach), min(W, x + n + self.reach), min(H, y + n + self.reach); b = BORDER
        v = cv2.matchTemplate(self.v[y0:y1, x0:x1], self.v[y:y + n, x:x + n], cv2.TM_CCOEFF_NORMED); q = self.e[y + b:y + n - b, x + b:x + n - b]; S = self.e[y0 + b:y1 - b, x0 + b:x1 - b]
        num = sum(cv2.matchTemplate(S[..., c].copy(), q[..., c].copy(), cv2.TM_CCORR) for c in range(CHANNELS)); en = cv2.boxFilter(self.e2[y0 + b:y1 - b, x0 + b:x1 - b], -1, (n - 2 * b, n - 2 * b), anchor=(0, 0), normalize=False, borderType=cv2.BORDER_CONSTANT)[:num.shape[0], :num.shape[1]]
        s = (v + num / np.sqrt(np.maximum(en * float((q ** 2).sum()), 1e-9))) / 2; i, j, o = y - y0, x - x0, self.own; s[max(0, i - o):i + o + 1, max(0, j - o):j + o + 1] = -1; k = np.unravel_index(int(s.argmax()), s.shape)
        return float(s[k]), (k[1] - j) * self.res, (k[0] - i) * self.res


class Ground:
    """For frontend.fuse in place of StableGround: may the second way be used at this place of the map? Asked here when it is needed; on board it is a table made before the flight."""

    def __init__(self, tex):
        self.map, (self.n, self.w), self.asked = Map(tex.data * np.float32(255.0), tex.res), tex.data.shape[:2], []

    def stable(self, x, y, half_m):
        """Patch centre (metres east, north from the lower left corner) and half width."""
        k = int(round(2 * half_m / self.map.res)); u, v = int(round(x / self.map.res - k / 2)), int(round(y / self.map.res - k / 2))                      # row 0 of a Layer is the south edge (sites.py); until 2026-12-26 this counted from the north and asked at the mirrored place
        if u < 0 or v < 0 or u + k > self.w or v + k > self.n:
            return False
        q = self.map.likeness(u, v, k)[0]; self.asked.append(q); return q < LIMIT
