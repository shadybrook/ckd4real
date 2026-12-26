"""The camera pictures of one stored Indian flight exactly as the navigation software received them: the flight is flown again, every picture is kept, and the result must equal the log.
Usage (in sim/s0): python ../../film/pictures.py OUT"""
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent; sys.path[:0] = [str(ROOT / "sim" / "s0"), str(ROOT / "px4")]
import india                                                                     # noqa: E402
import india_real as R                                                           # noqa: E402
import frontend                                                                  # noqa: E402
import sites                                                                     # noqa: E402

OUT = Path(sys.argv[1]).resolve(); NAME, K, LEVEL = "VER-5_1023_1101_H100a", 314510, "day"
work = OUT / "work"; R.H.WORK = work; sites.SITES_DIR = frontend.SITES_DIR = work / "sites"; india.SITES.update(R.H.SETS["dev"]); R.SECOND = 0; d = OUT / "india" / "cam"; d.mkdir(parents=True, exist_ok=True); n = [0]


class Front(R.chain.FrontEnd):
    def fix(self, img, c, r):
        cv2.imwrite(str(d / f"{n[0]:04d}.jpg"), np.clip(img, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92]); n[0] += 1; return super().fix(img, c, r)


R.chain.FrontEnd = Front; w, rows, why = R.fly((NAME, K, LEVEL, int(NAME.split("-")[1][0]), None)); old = np.load(ROOT / "results" / "india_real" / LEVEL / f"{NAME.split('_')[0]}.npz")[f"{NAME}/{K}/rows"]
print(n[0], "pictures; equal to the log:", np.array_equal(rows, old, equal_nan=True), "largest difference", float(np.nanmax(np.abs(rows - old))))
