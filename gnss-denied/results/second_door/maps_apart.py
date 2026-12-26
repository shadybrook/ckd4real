"""Do the two photos themselves lie apart where the second way's matches are more than 10 m off? Marks: MAPS_APART.md. Measured without the matchers: phase correlation as in the map check (data/certify_maps.py), at every place with an accepted match.
The test places are built again as for the stored flights (india_wide.fly, india_real.fly_all); instead of flying, the stored flight is read. Run in sim/s0: python ../../results/second_door/maps_apart.py run wide | run real | score"""
import json
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE.parents[1] / "sim" / "s0"), str(HERE.parents[1] / "data")]
import certify_maps as cm                                                        # noqa: E402
import india_real as R                                                           # noqa: E402
import india_wide as W                                                           # noqa: E402

STORED = {"wide": W.OUT / "flights_second2", "real": R.OUT / "day_second2"}; COL = R.COLS.index; OUT = HERE / "maps_apart.npz"; WIN = (208, 416)       # pixels of 0.6 m: 125 m (marks) and the map check's own 250 m (reported)


def places(a):
    """In place of india_real.fly: one row per accepted match: match minus truth (east, north), taken by the second way alone, and for both windows the shift the photos call for (east, north) and the response."""
    name, k = a[0], a[1]; key = f"{name}/{k}"; p = next(p for q in STORED.values() for p in q.glob("*.npz") if name.startswith(p.stem + "_") and key + "/rows" in np.load(p).files); r = np.load(p)[key + "/rows"]
    s = R.GauntletSite(name); A, B = (cm.lcn(np.ascontiguousarray(t.data) * np.float32(255.0), t.res) for t in (s.map_tex, s.world_tex)); res, O = s.map_tex.res, []; assert abs(res - 0.6) < 1e-9
    for f in r[r[:, COL("accepted")] > 0]:
        x, y = f[COL("shot_x")], f[COL("shot_y")]; row = [f[COL("v2_est_x")] - x, f[COL("v2_est_y")] - y, float(np.isclose(f[COL("v2_ncc_margin")], 0.15, atol=1e-6) or np.isclose(f[COL("v2_ncc_best")], 0.2, atol=1e-6)), f[COL("t")]]
        for n in WIN:
            u, v = int(round(x / res - n / 2)), int(round(y / res - n / 2)); w = cv2.createHanningWindow((n, n), cv2.CV_32F)
            if min(u, v) < 0 or max(u, v) + n > A.shape[0]:
                row += [np.nan] * 3; continue
            (dx, dy), q = cv2.phaseCorrelate(A[v:v + n, u:u + n].copy(), B[v:v + n, u:u + n].copy(), w); row += [-dx * res, -dy * res, q]      # rows run north here; what the camera sees at x lies on the map at x - d
        O.append(row)
    return dict(name=name, k=k), np.array(O).reshape(-1, 10), np.array([""])


def one(a):
    try:
        return places(a)
    except StopIteration:                                                        # was not flyable then either
        return a[0], "not flown"


def run(what):
    R.SECOND = 2; T = dict(np.load(OUT)) if OUT.exists() else {}; shift = R.offsets(); R.offsets = lambda: shift         # read before the folder is turned away
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); (d / "pairs.json").write_text((W.OUT / "pairs.json").read_text()); W.OUT, W.one, R.OUT, R.fly = d, one, d, places; what == "wide" and W.fly(3); what == "real" and R.fly_all("dev", "day", None, None, 4)
        for p in d.glob("*/*.npz"):
            z = np.load(p); T.update({f"{p.parent.name}/{k[:-5]}": z[k] for k in z.files if k.endswith("/rows")})
    np.savez_compressed(OUT, **T)


def score():
    z = np.load(OUT); G = {"made from the first (control)": [], "Phalodi, real": [], "Veraval, real": []}
    for k in z.files:
        G["Veraval, real" if k.startswith("day") else "Phalodi, real" if "phalodi0r" in k or "phalodi1r" in k or "phalodi2r" in k or "phalodi3r" in k else "made from the first (control)"].append(z[k])
    print("| Photos | Matches | Window | Measured | Photos apart, median / 95 % / largest | under 1 m / over 4 m | Matches over 10 m off, all / second way alone | the same, shift of the photos taken out |\n|" + "---|" * 8); G = {k: np.concatenate(v) if v else np.zeros((0, 10)) for k, v in G.items()}
    for g, r in G.items():
        for j, w in enumerate(WIN if len(r) else ()):
            s, q, m, two = r[:, 4 + 3 * j:6 + 3 * j], r[:, 6 + 3 * j], r[:, :2], r[:, 2] > 0; ok = q >= cm.MIN_RESPONSE; a, o, left = np.hypot(*s[ok].T), np.hypot(*m.T), np.hypot(*(m - np.where(ok[:, None], s, 0)).T)
            print(f"| {g} | {len(r)}, second way {two.sum()} | {w * 0.6:.0f} m | {100 * ok.mean():.1f} % | {np.median(a):.2f} / {np.percentile(a, 95):.2f} / {a.max():.1f} m | {100 * (a < 1).mean():.1f} / {100 * (a > 4).mean():.1f} % | {(o > 10).sum()} / {(o[two] > 10).sum()} | {(left > 10).sum()} / {(left[two] > 10).sum()} |")
    print("\nEvery match over 10 m off: match minus truth (east, north), photos apart at 125 m and 250 m (response), way")
    for g, r in G.items():
        for f in r[np.hypot(r[:, 0], r[:, 1]) > 10]:
            print(f"- {g}, {f[3]:.1f} s: ({f[0]:+.1f}, {f[1]:+.1f}) | ({f[4]:+.1f}, {f[5]:+.1f}) ({f[6]:.2f}) | ({f[7]:+.1f}, {f[8]:+.1f}) ({f[9]:.2f}) | {'second' if f[2] else 'first'}")


if __name__ == "__main__":
    run(sys.argv[2]) if sys.argv[1] == "run" else score()
