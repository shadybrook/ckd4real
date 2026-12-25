"""Real drone photos over Ohio (OpenDroneMap Aukerman, CC0) against the NAIP photo of 2017. Marks and limits: results/ohio/PASS_MARKS.md
Usage: python ohio_run.py build | run [--workers N]      (run: 2 flights x 10 draws, windows at the truth, at the filter's position, and with the map turned)"""
import argparse
import csv
import json
import math
from multiprocessing import Pool
from pathlib import Path

import replay_flight as rf                                                       # first: sets the paths
import sys

import cv2
import numpy as np

sys.path.append(str(rf.HERE.parents[2] / "data"))
import batch_s0
import certify_maps as cm
import nav_system_memory1 as r17
import score_replay as sr
from frontend import V2
from gates import stage1
from geo import utm
from world import Layer

OUT, MAP, PHOTOS, WORK = rf.HERE.parents[2] / "results" / "ohio", Path("/home/user/ohio/map"), Path("/home/user/opendronemap/odm_data_aukerman/images"), Path("/home/user/ohio/replay")
LAT0, LON0, ZONE, PAUSE_S, WRONG_M, ALERT_M, DRAWS = 41.3041046, -81.7521226, 17, 60, 10.0, 15.0, 10
K, DIST = [[1179.7, 0, 800.0], [0, 1181.6, 600.0], [0, 0, 1]], [0.0043, -0.0065, -0.0019, 0.0037]   # at 1600 x 1200


def quat(q):
    x, y, z, w = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def seconds(path):
    """Time of day the photo was taken (EXIF DateTimeOriginal, whole seconds)."""
    b = path.open("rb").read(200_000); i = b.index(b"Exif\0\0") + 6; e = "little" if b[i:i + 2] == b"II" else "big"; u = lambda o, n: int.from_bytes(b[i + o:i + o + n], e)
    def tags(o): return {u(o + 2 + 12 * j, 2): u(o + 10 + 12 * j, 4) for j in range(u(o, 2))}
    a = tags(tags(u(4, 4))[0x8769])[0x9003]; return sum(int(q) * s for q, s in zip(b[i + a + 11:i + a + 19].decode().split(":"), (3600, 60, 1)))


def build():
    man, rows = json.loads((OUT / "manifest.json").read_text()), list(csv.DictReader((OUT / "photos.csv").open())); res, n = man["res_m"], man["size_px"]
    left, top = man["top_left_utm"]; x0, y0 = left + res / 2, top - n * res + res / 2                                  # pixel centre of the south-west corner
    grey = {y: cv2.cvtColor(cv2.imread(str(MAP / f"naip_{y}.png"), cv2.IMREAD_COLOR), cv2.COLOR_BGR2GRAY) for y in (2017, 2015, 2019)}
    dem = np.load(MAP / "dem_m.npy").astype(np.float32); assert dem.shape == (n, n) and np.isfinite(dem).all(), dem.shape
    # map check, data/certify_maps.py; a tile counts only where the photo is whole
    full = cv2.imread(str(MAP / "naip_2019.png"), cv2.IMREAD_UNCHANGED); whole = (full[..., 3] == 255) if full.shape[2] == 4 else full.any(2); off = (n - cm.GRID * cm.TILE) // 2; pairs = []
    for y in (2019, 2015):
        T = cm.register(grey[2017], grey[y], res)
        for i, t in enumerate(T):
            r, c = off + i // cm.GRID * cm.TILE, off + i % cm.GRID * cm.TILE; t["counted"] = bool(t["counted"] and (y != 2019 or whole[r:r + cm.TILE, c:c + cm.TILE].all()))
        ok = [t for t in T if t["counted"]]; e, q = (float(np.median([t[a] for t in ok])) if ok else None for a in ("east_m", "north_m"))
        pairs.append(dict(year=y, tiles_counted=len(ok), counted=len(ok) >= cm.MIN_TILES, offset_m=None if e is None else math.hypot(e, q), east_m=e, north_m=q, tiles=T))
    good = [p for p in pairs if p["counted"]]; bound = max(cm.FLOOR_M, cm.FACTOR * max(p["offset_m"] for p in good) + cm.MARGIN_M) if good else cm.SPEC_M
    ok = [len(good) == 2 and all(p["tiles"][i]["counted"] for p in good) for i in range(cm.GRID ** 2)]
    info = dict(name="naip_2017", source="USDA NAIP", year=2017, licence="public domain", origin=[x0, y0], map_info=dict(map_bias_bound_m=bound, status="certified" if good else "uncertified (NAIP spec)"), stable=dict(res=res, n=n, tile=cm.TILE, grid=cm.GRID, ok=ok), check=[{k: v for k, v in p.items() if k != "tiles"} for p in pairs])
    m = rf.ReplayMap(Layer(cv2.flip(grey[2017], 0).astype(np.float32) / 255, res), Layer(np.ascontiguousarray(dem[::-1]), res), info); m.save(WORK / "map")
    # the list's axes are true east and north; the map's grid is turned against them by the convergence of the meridians
    o = np.array(utm(LAT0, LON0, ZONE)); g = np.array(utm(LAT0 + 0.001, LON0, ZONE)) - o; turn = math.atan2(-g[0], g[1]); R = np.array([[math.cos(turn), -math.sin(turn), 0], [math.sin(turn), math.cos(turn), 0], [0, 0, 1]])
    P = np.array([[float(r["east_m"]), float(r["north_m"])] for r in rows]); tag = np.array([utm(float(r["tag_lat"]), float(r["tag_lon"]), ZONE) for r in rows]) - o
    a, b = (q[:, 0] + 1j * q[:, 1] for q in (P - P.mean(0), tag - tag.mean(0))); fit = (np.conj(a) @ b) / (np.conj(a) @ a)
    print(f"grid turned by {math.degrees(turn):.3f} deg (convergence); the photos' own GPS tags say {math.degrees(np.angle(fit)):.3f} deg, scale {abs(fit):.4f}")
    xy = P @ R[:2, :2].T + o - [x0, y0]; ground = m.map_dem.sample(xy[:, 0], xy[:, 1]); z = ground + [float(r["height_m"]) for r in rows]
    att = np.stack([R @ quat([float(r[q]) for q in ("qx", "qy", "qz", "qw")]) for r in rows]); down = np.degrees(np.arccos(-att[:, 2, 2])); print("tilt from the list against ours, largest difference", round(float(np.abs(down - [float(r["tilt_deg"]) for r in rows]).max()), 2), "deg")
    size = (4896, 3672); s = size[0] / 1600; k = np.array(K, float); k[:2] *= s; lens = rf.Undistort(k, DIST, size); t = np.array([seconds(PHOTOS / f"DSC00{r['photo']}.JPG") for r in rows], float); cut = int(np.argmax(np.diff(t))) + 1; assert np.diff(t)[cut - 1] > PAUSE_S and sorted(np.diff(t))[-2] < PAUSE_S
    for f, q in enumerate((slice(0, cut), slice(cut, None))):
        N = len(t[q]); c = lens.cam; names = [f"DSC00{r['photo']}.JPG" for r in rows[q]]
        meta = dict(name=f"aukerman_{f + 1}", dataset="OpenDroneMap Aukerman", images="real", label=rf.REAL, size=list(lens.size), frames=N, files=names, truth=dict(accuracy_m=None, source="photogrammetry fitted to the camera's GPS tags"), licence="CC0", init_xy=xy[q][0].tolist(), init_sigma_m=25.0,
                    odometry=dict(model="exam"), attitude_error="none added")
        A = dict(t=t[q] - t[q][0], true_xyz=np.column_stack([xy[q], z[q]]), true_r_wc=att[q], k=np.tile([c.fx, c.fy, c.cx, c.cy], (N, 1)), z_meas=z[q], r_wc_meas=att[q], odo_xy=xy[q], prior_xy=xy[q]); fl = rf.Flight(meta, A); fl.convert(PHOTOS, lens, WORK / f"flight{f + 1}")
        print(f"flight {f + 1}: {N} photos, {A['t'][-1]:.0f} s, {np.hypot(*np.diff(xy[q], axis=0).T).sum():.0f} m; scale from height and lens {rf.scale_for(float(np.median(z[q] - ground[q])), c):.3f}, used 1")
    print("map check", [(p["year"], p["tiles_counted"], p["offset_m"] and round(p["offset_m"], 2)) for p in pairs], "bound", round(bound, 2), "m", info["map_info"]["status"], "tiles that held still", sum(ok), "of 16")


def one(a):
    """One replay. kind: truth (window within 40 m of the truth, no attitude error), flight (window at the filter's position), turned (the same, map turned by 180 deg)."""
    f, draw, kind = a; fl, m = rf.Flight.load(WORK / f"flight{f}"), rf.ReplayMap.load(WORK / "map"); rng = np.random.default_rng([2026, f, draw]); A = fl.a; off = batch_s0.make_prior(rng.uniform(0, 2 * math.pi, 4))
    A["prior_xy"] = A["true_xyz"][:, :2] + np.array([off("drift", t, rng) for t in A["t"]]); A["odo_xy"] = rf.exam_odometry(A["t"], A["true_xyz"][:, :2], rng); fl.meta["init_xy"] = A["prior_xy"][0].tolist()
    if kind != "truth":
        A["z_meas"] = rf.degrade_height(A["true_xyz"][:, 2], rng); A["r_wc_meas"] = rf.degrade_attitude(A["t"], A["true_r_wc"], rng)
    if kind == "turned":
        m.map_tex.data = np.ascontiguousarray(m.map_tex.data[::-1, ::-1])
    rows, _ = rf.replay(fl, m, 1.0, window="prior" if kind == "truth" else "prediction"); out = []
    r2 = r17.navigate([{q: v for q, v in r.items() if q not in ("true_x", "true_y", "est_x", "est_y", "pl", "used", "why")} for r in rows], tuple(fl.meta["init_xy"]), 25.0, m.info["map_info"]) if kind == "flight" else None
    for i, r in enumerate(rows):
        p = sr.perfect_match(fl, m, i, (r["prior_x"], r["prior_y"])); hit = r["match_x"] is not None
        out.append(dict(flight=f, draw=draw, kind=kind, i=i, photo=fl.meta["files"][i][5:8], accepted=bool(stage1(r, V2)[0]), source=r["fix_source"], used=bool(r["used"]), why=r["why"], de=r["match_x"] - p[0] if hit else None, dn=r["match_y"] - p[1] if hit else None, margin=r["v2_ncc_margin"],
                        ex=r["est_x"] - r["true_x"], ey=r["est_y"] - r["true_y"], pl=r["pl"], **(dict(ex17=r2[i]["est_x"] - r["true_x"], ey17=r2[i]["est_y"] - r["true_y"], pl17=r2[i]["pl"]) if r2 else {})))
    return out


def run(workers):
    jobs = [(f, d, k) for k in ("truth", "flight", "turned") for f in (1, 2) for d in range(DRAWS)]
    with Pool(workers) as pool:
        R = [r for x in pool.imap(one, jobs) for r in x]
    json.dump(R, (OUT / "rows.json").open("w")); report(R)


def report(R):
    T = [r for r in R if r["kind"] == "truth"]; acc = [r for r in T if r["accepted"]]; S = np.median([(r["de"], r["dn"]) for r in acc], 0) if acc else np.zeros(2); print(f"common shift of the accepted matches: {S[0]:.2f} m east, {S[1]:.2f} m north ({math.hypot(*S):.2f} m)")
    far = lambda r, s: math.hypot(r["de"] - s[0], r["dn"] - s[1]) if r["de"] is not None else math.inf
    for name, s in (("shift taken out", S), ("as it is", np.zeros(2))):
        e = np.array([far(r, s) for r in T]); q = np.array([far(r, s) for r in acc]); first = [r for r in T if r["draw"] == 0]
        print(f"\n{name}\n O1 best place within 10 m: {100 * (e <= WRONG_M).mean():.1f} % of {len(e)} (draw 0 alone: {sum(far(r, s) <= WRONG_M for r in first)} of {len(first)} photos)\n O2 accepted {len(q)} ({100 * len(q) / len(e):.1f} %), over 10 m wrong {(q > WRONG_M).sum()}, median {np.median(q):.2f} m, 95 % {np.percentile(q, 95):.2f} m, worst {q.max():.2f} m")
        for kind, tail, who in (("flight", "", "O3, O4 round 12"), ("flight", "17", "round 17"), ("turned", "", "O5 map turned, round 12")):
            X = [r for r in R if r["kind"] == kind]; err = np.array([math.hypot(r["ex" + tail] - s[0], r["ey" + tail] - s[1]) for r in X]); pl = np.array([r["pl" + tail] for r in X])
            print(f" {who}: hazardous {((err > ALERT_M) & (pl < ALERT_M)).sum()}, misleading {(err > pl).sum()}, trusted {100 * (pl < ALERT_M).mean():.1f} % of {len(X)}, error where trusted median {np.median(err[pl < ALERT_M]) if (pl < ALERT_M).any() else float('nan'):.2f} m, accepted {sum(r['accepted'] for r in X)}, used {sum(r['used'] for r in X)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=["build", "run", "report"]); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args()
    build() if a.what == "build" else run(a.workers) if a.what == "run" else report(json.load((OUT / "rows.json").open()))
