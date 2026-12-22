"""Second matcher: where do the EDGE DIRECTIONS of the patch line up with the map?

matcher_v2 correlates (locally normalised) brightness, so a field that turned from dark to bright
between the map year and today works against it. This one throws brightness sign and size away:
  1. gradients of the lightly smoothed image; magnitude divided by its local mean (so a faint field
     edge counts about as much as a road);
  2. split into 8 edge-direction channels over 180 deg (an edge and its reverse are the same);
  3. each channel blurred ~1 m, then matched by normalised correlation summed over the channels.
Output: peak, runner-up at least 6 m away, sub-pixel location. No decision here (see frontend.py).
It sees the same patch and pose as matcher_v2, so it is a different test of the same evidence, not a
separate sensor. How independent it is in practice is measured, not assumed.
"""

import math

import cv2
import numpy as np

CHANNELS = 8


def edge_channels(img, res_m, pre_m=0.6, norm_m=6.0, post_m=0.9):
    """(H, W, CHANNELS) float32 edge-direction maps, each with zero mean over directions."""
    g = cv2.GaussianBlur(img.astype(np.float32), (0, 0), pre_m / res_m)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    mag = np.sqrt(gx * gx + gy * gy)
    w = mag / (cv2.GaussianBlur(mag, (0, 0), norm_m / res_m) + 0.05 * float(mag.mean()) + 1e-6)
    w = np.minimum(w, 3.0)
    pos = (np.arctan2(gy, gx) % math.pi) / math.pi * CHANNELS
    out = np.empty(img.shape + (CHANNELS,), np.float32)
    for c in range(CHANNELS):
        d = np.abs(pos - c)
        d = np.minimum(d, CHANNELS - d)
        out[..., c] = cv2.GaussianBlur(w * np.maximum(0.0, 1.0 - d), (0, 0), post_m / res_m)
    return out - out.mean(axis=2, keepdims=True)


def match_struct(query, search_feat, res_m, exclusion_m=6.0, border_px=4):
    """query: grey patch (n x n). search_feat: edge_channels() of the map window. Centre convention as match_v2."""
    n = query.shape[0]
    b = border_px                                      # patch borders have no valid gradient neighbourhood
    q = edge_channels(query, res_m)[b:n - b, b:n - b]
    num = sum(cv2.matchTemplate(search_feat[..., c].copy(), q[..., c].copy(), cv2.TM_CCORR) for c in range(CHANNELS))
    energy = cv2.boxFilter((search_feat ** 2).sum(2), -1, (n - 2 * b, n - 2 * b), anchor=(0, 0), normalize=False,
                           borderType=cv2.BORDER_CONSTANT)[:num.shape[0], :num.shape[1]]
    surf = num / np.sqrt(np.maximum(energy * float((q ** 2).sum()), 1e-9))
    _, best, _, (x, y) = cv2.minMaxLoc(surf)
    e = int(math.ceil(exclusion_m / res_m))
    masked = surf.copy()
    masked[max(0, y - e):y + e + 1, max(0, x - e):x + e + 1] = -1.0
    second = float(masked.max())

    def sub(a, m, c):
        d = a - 2 * m + c
        return 0.0 if d >= -1e-9 else float(np.clip(0.5 * (a - c) / d, -0.5, 0.5))
    dx = sub(surf[y, x - 1], best, surf[y, x + 1]) if 0 < x < surf.shape[1] - 1 else 0.0
    dy = sub(surf[y - 1, x], best, surf[y + 1, x]) if 0 < y < surf.shape[0] - 1 else 0.0
    return dict(center_x=x - b + dx + n / 2.0, center_y=y - b + dy + n / 2.0, best=float(best), second=second,
                margin=float(best - second))
