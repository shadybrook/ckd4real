"""Checks for matcher_struct on synthetic texture. Run: python test_struct.py"""
import cv2
import numpy as np

from matcher_struct import edge_channels, match_struct
from matcher_v2 import match_v2
from world import spectral_noise


def check(c, msg):
    assert c, msg
    print("  ok:", msg)


def main():
    rng = np.random.default_rng(4)
    fields = np.kron(rng.uniform(60, 200, (12, 12)), np.ones((30, 30))).astype(np.float32)[:334, :334]
    rough = cv2.GaussianBlur(fields + 12 * spectral_noise((334, 334), 2.0, rng), (0, 0), 0.8)
    n, x, y = 134, 71, 118
    feat = edge_channels(rough, 0.6)
    q = rough[y:y + n, x:x + n]

    def err(f):
        return float(np.hypot(f["center_x"] - (x + n / 2), f["center_y"] - (y + n / 2)) * 0.6)
    f = match_struct(q, feat, 0.6)
    check(err(f) < 0.1 and f["best"] > 0.95, f"finds an exact cut-out (error {err(f):.3f} m, peak {f['best']:.2f})")
    f = match_struct(255 - q, feat, 0.6)
    check(err(f) < 0.1 and f["best"] > 0.95, f"finds it with contrast reversed (peak {f['best']:.2f})")
    g = match_v2(255 - q, rough, 0.6)
    check(err(g) > 6, f"(the brightness matcher does not: {err(g):.0f} m off)")
    M = np.float32([[1, 0, 0.4], [0, 1, -0.3]])
    f = match_struct(cv2.warpAffine(rough, M, (334, 334))[y:y + n, x:x + n], feat, 0.6)
    ex, ey = f["center_x"] - (x + n / 2), f["center_y"] - (y + n / 2)
    check(abs(ex + 0.4) < 0.15 and abs(ey - 0.3) < 0.15, f"sub-pixel sign: ({ex:+.2f}, {ey:+.2f}) px, expect (-0.40, +0.30)")
    s = np.tile(np.sin(np.arange(334) / 334 * 2 * np.pi * 20)[None] * 60 + 128, (334, 1)).astype(np.float32)
    f = match_struct(s[y:y + n, x:x + n] + rng.normal(0, 2, (n, n)).astype(np.float32), edge_channels(s, 0.6), 0.6)
    check(f["margin"] < 0.02, f"repeating rows are not distinct (margin {f['margin']:.3f})")
    print("STRUCT MATCHER CHECKS PASSED")


if __name__ == "__main__":
    main()
