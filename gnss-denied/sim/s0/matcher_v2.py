"""Matcher v2: contrast-normalised matching plus measures of how distinctive the match is.

Location: the NCC peak, refined to sub-pixel by your ECC step (match_ported.py,
unchanged) started at that peak. v1 starts ECC from phase correlation instead,
but phase correlation whitens the spectrum and fails on smooth, low-frequency
texture (dunes): in test_s0 it lands 168 m off on a patch NCC finds exactly.
Phase correlation is kept as an independent second opinion (agree_m). v2
decides nothing. Thresholds live in gates.py, so they can be
calibrated on one run and tested on others without re-rendering.

1. Local contrast normalisation (LCN) on the patch AND the map window:
   (I - local mean) / local std, Gaussian window of sigma lcn_m metres. It
   removes brightness and sun-strength differences, and it gives low-contrast
   dunes a fair test instead of failing an absolute std > 10 grey-level gate.
2. A normalised cross-correlation (NCC) surface over the whole search window
   gives the best peak and the best peak at least exclusion_m away (the
   runner-up). A unique place has a clear winner; a repetitive one does not.
3. Phase-correlation location vs NCC location: a second opinion (agree_m).
4. A noise floor: raw patch std must exceed what sensor noise alone gives.
"""

import math

import cv2
import numpy as np

from match_ported import phase_match, refine_ecc


def lcn(img: np.ndarray, sigma_px: float, eps: float = 1e-3) -> np.ndarray:
    x = img.astype(np.float32)
    mean = cv2.GaussianBlur(x, (0, 0), sigma_px)
    d = x - mean
    var = cv2.GaussianBlur(d * d, (0, 0), sigma_px)
    return d / np.sqrt(var + eps * eps * float(var.mean() + 1e-12))


def match_v2(query: np.ndarray, search: np.ndarray, res_m: float,
             lcn_m: float = 4.0, exclusion_m: float = 6.0) -> dict:
    """query, search: grey levels 0-255 on the same map grid. Returns raw features, no decision."""
    n = query.shape[0]
    raw_std = float(query.std())
    sig = lcn_m / res_m
    q = lcn(query, sig)
    s = lcn(search, sig)
    # Distinctiveness and location: full NCC surface (top-left positions).
    surf = cv2.matchTemplate(s, q, cv2.TM_CCOEFF_NORMED)
    _, best, _, (bx, by) = cv2.minMaxLoc(surf)
    excl = int(math.ceil(exclusion_m / res_m))
    masked = surf.copy()
    masked[max(0, by - excl):by + excl + 1, max(0, bx - excl):bx + excl + 1] = -1.0
    _, second, _, _ = cv2.minMaxLoc(masked)
    ncc_cx, ncc_cy = bx + n / 2.0, by + n / 2.0
    cx, cy, ecc_score = refine_ecc(q, s, float(bx), float(by))   # sub-pixel, guarded against jumps
    pdx, pdy, phase_response = phase_match(q, s)
    agree_m = float(math.hypot(pdx + n / 2.0 - ncc_cx, pdy + n / 2.0 - ncc_cy) * res_m)
    return dict(center_x=float(cx), center_y=float(cy), ncc_best=float(best), ncc_second=float(second),
                ncc_margin=float(best - second), agree_m=agree_m, raw_std=raw_std,
                phase_response=float(phase_response), ecc_score=ecc_score)
