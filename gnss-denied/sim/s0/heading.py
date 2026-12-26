"""How far is the assumed heading off? Read from a picture that has already been matched: the patch is turned step by step over the map at the place found, and the turn at which it fits best is the error. Marks: results/heading/PASS_MARKS.md

turn(patch, cut, res): patch as the matchers get it (n x n, straightened with the assumed heading), cut the map around the place found, MARGIN pixels more on every side.
Returns the error in degrees (assumed minus true, counter-clockwise seen from above; rows of both arrays run north), how much better it fits there than 4 degrees beside it, and the fit itself."""
import math

import cv2
import numpy as np

from matcher_struct import CHANNELS, edge_channels
from matcher_v2 import lcn

MARGIN, SHIFT, REACH, STEP = 16, 8, 9, 1.5                                       # pixels, pixels, degrees, degrees
LCN_M, BORDER = 4.0, 4


def turned(patch, deg):
    """The patch turned by -deg about its middle."""
    n = patch.shape[0]; m = (n - 1) / 2; c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return cv2.warpAffine(patch, np.float32([[c, -s, m - c * m + s * m], [s, c, m - s * m - c * m]]), (n, n), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def ncc(q, s):
    """Summed over the channels, best place only."""
    num = sum(cv2.matchTemplate(s[..., c].copy(), q[..., c].copy(), cv2.TM_CCORR) for c in range(q.shape[2])); k = q.shape[0]
    en = cv2.boxFilter((s ** 2).sum(2), -1, (k, k), anchor=(0, 0), normalize=False, borderType=cv2.BORDER_CONSTANT)[:num.shape[0], :num.shape[1]]; return float((num / np.sqrt(np.maximum(en * float((q ** 2).sum()), 1e-9))).max())


def curve(patch, cut, res, degs):
    """Fit of both kinds (grey, edges) at every turn. The corners that a turn leaves empty are never used: a middle square that lies inside the patch at every turn."""
    n = patch.shape[0]; a = math.radians(max(abs(d) for d in degs)); b = BORDER + int(math.ceil(n / 2 * (1 - 1 / (math.cos(a) + math.sin(a))))); lo = MARGIN + b - SHIFT; S = slice(lo, lo + n - 2 * b + 2 * SHIFT); mid = slice(b, n - b)
    g, e = lcn(cut.astype(np.float32), LCN_M / res)[S, S][..., None], edge_channels(cut, res)[S, S]; out = []
    for d in degs:
        p = turned(patch.astype(np.float32), d); out.append((ncc(lcn(p, LCN_M / res)[mid, mid][..., None], g), ncc(edge_channels(p, res)[mid, mid], e)))
    return np.array(out)


def turn(patch, cut, res):
    D = np.arange(-REACH, REACH + 0.1, STEP); C = curve(patch, cut, res, D); s = C.sum(1) / 2; i = int(np.argmax(s))
    if i in (0, len(D) - 1):
        return None, 0.0, float(s[i])
    j = slice(max(0, i - 2), i + 3); k = np.polyfit(D[j] - D[i], s[j], 2); x = float(np.clip(-k[1] / (2 * k[0]), -STEP, STEP)) if k[0] < 0 else 0.0
    side = np.interp([D[i] - 4, D[i] + 4], D, s); return float(D[i] + x), float(s[i] - side.max()), float(s[i])
