"""The stored Indian flights again with the heading read from the picture (px4/heading_link.py). Same draws, same pictures as far as the drone's own position belief lets them be.
Run in sim/s0: python ../../results/heading/fly.py real day|hard OUT BLOCK ... | wide OUT | score OUT      OFF=1 in the environment: linked but silent, must give the stored flights to the last bit"""
import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE.parents[1] / "sim" / "s0"), str(HERE.parents[1] / "px4")]
import india_real as R                                                           # noqa: E402
import india_wide as W                                                           # noqa: E402
import heading_link as HL                                                        # noqa: E402

NOW, STORED = {}, dict(real=R.OUT, wide=W.OUT); YAWS = []


def patch():
    R.SECOND = 2; plain_front, plain_filter = R.chain.FrontEnd, R.OnlineFilter; off = os.environ.get("OFF") == "1"
    def front(site):
        NOW["front"] = (plain_front if off else HL.HeadingFront)(site); return NOW["front"]
    def filt(*a):
        f = (plain_filter if off else HL.HeadingFilter)(*a); NOW["front"].filter = f; return f
    R.chain.FrontEnd, R.OnlineFilter = front, filt


def rows(d, level):
    for p in sorted(d.glob("*.npz")):
        z = np.load(p); yield from ((p.stem, k, z[k]) for k in z.files if k.endswith("/rows"))


def score(d):
    print("| Flights | Number | Matched, before / now | At a wrong place (over 10 m) | Trusted, before / now | times | under 10 m | Hazardous / misleading before, now | Largest error while trusted |\n|" + "---|" * 9)
    for sub, kind in (("day_second2", "real"), ("hard_second2", "real"), ("flights_second2", "wide")):
        if not (d / sub).exists():
            continue
        old = {(b, k): r for b, k, r in rows(STORED[kind] / sub, None)}; new = {(b, k): r for b, k, r in rows(d / sub, None)}
        groups = {sub: list(new)} if kind == "real" else {"wide, real photos (Phalodi)": [q for q in new if "phalodi0r" in q[0] or "phalodi1r" in q[0] or "phalodi2r" in q[0]], "wide, made photos": [q for q in new if not any(f"phalodi{i}r" in q[0] for i in range(3))]}
        for g, K in groups.items():
            if not K:
                continue
            assert all(np.array_equal(new[q][:, 1:3], old[q][:, 1:3]) for q in K); A, B = [R.measure(old[q]) for q in K], [R.measure(new[q]) for q in K]; s = lambda M, k: sum(m[k] for m in M); n = s(A, "frames"); t = lambda M, k: 100 * s(M, k) / n
            print(f"| {g} | {len(K)} | {t(A, 'accepted'):.1f} / {t(B, 'accepted'):.1f} % | {s(A, 'wrong')} of {s(A, 'accepted')} / {s(B, 'wrong')} of {s(B, 'accepted')} | {t(A, 'trusted'):.1f} / {t(B, 'trusted'):.1f} % | {s(B, 'trusted') / max(s(A, 'trusted'), 1):.2f} | {t(A, 'under10'):.1f} / {t(B, 'under10'):.1f} % | {s(A, 'hazardous')} / {s(A, 'misleading')}, {s(B, 'hazardous')} / {s(B, 'misleading')} | {max([x for m in B for x in m['err']] or [0]):.1f} m |")
            print("  identical to the stored flights:", sum(np.array_equal(new[q], old[q], equal_nan=True) for q in K), "of", len(K))


if __name__ == "__main__":
    if sys.argv[1] == "real":
        shift = R.offsets(); R.offsets = lambda: shift; patch(); R.OUT = Path(sys.argv[3]); R.fly_all("dev", sys.argv[2], sys.argv[4:], None, 4)
    elif sys.argv[1] == "wide":
        patch(); d = Path(sys.argv[2]); d.mkdir(parents=True, exist_ok=True); (d / "pairs.json").write_text((W.OUT / "pairs.json").read_text()); W.OUT = d; W.fly(4)
    else:
        score(Path(sys.argv[2]))
