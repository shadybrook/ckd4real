"""Every photo of the 13 areas opens, has the size and bands expected, and how much of it is empty. Writes results/india_wide/check.json (numbers only). Usage: python -I check_india_wide.py"""
import json
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

OUT, STORE = Path(__file__).resolve().parents[1] / "results" / "india_wide", Path("/home/user/india/wide")


def one(a):
    area, name = a; d = cv2.imread(str(STORE / "tiles" / name), cv2.IMREAD_UNCHANGED)
    if d is None or d.shape != (384, 384, 4) or d.dtype != np.uint16:
        return area, name, None if d is None else str((d.shape, d.dtype)), 1.0, 0.0
    return area, name, "ok", float((d.max(-1) == 0).mean()), float((d >= 65535).any(-1).mean())


if __name__ == "__main__":
    cv2.setNumThreads(1); cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR); C = json.loads((OUT / "choice.json").read_text())["areas"]
    with Pool(2) as p:
        R = p.map(one, [(a, k.split("/")[-1]) for a, v in C.items() for k, _ in v["files"]], chunksize=20)
    H = {}
    for f in sorted((STORE / "dem").glob("*.tif")):
        d = cv2.imread(str(f), cv2.IMREAD_UNCHANGED); H[f.stem] = None if d is None else [list(d.shape), float(np.nanmin(d)), float(np.nanmax(d))]
    out = {a: dict(photos=sum(r[0] == a for r in R), bad=[r[1:3] for r in R if r[0] == a and r[2] != "ok"], empty_share=round(float(np.mean([r[3] for r in R if r[0] == a])), 5), photos_over_1_percent_empty=sum(r[0] == a and r[3] > 0.01 for r in R), saturated_share=round(float(np.mean([r[4] for r in R if r[0] == a])), 5)) for a in C}
    (OUT / "check.json").write_text(json.dumps(dict(areas=out, heights=H), indent=1))
    for a, v in out.items():
        print(f"{a:12s} {C[a]['difficulty']:9s} {v['photos']:3d} photos, not readable {len(v['bad'])}, empty {100 * v['empty_share']:.2f} %, photos with gaps {v['photos_over_1_percent_empty']}, saturated {100 * v['saturated_share']:.2f} %, dates {C[a]['dates']}")
    print("heights readable:", sum(v is not None for v in H.values()), "of", len(H), {k[22:33]: v and [v[0][1], round(v[1]), round(v[2])] for k, v in H.items()})
