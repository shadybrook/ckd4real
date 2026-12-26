"""What the film draws, taken from the flight logs (results/film/SCENES.md). Writes into a folder outside the repository: pictures of the Indian sets are not committed.
Usage (in sim/s0): python ../../film/export.py OUT"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent; sys.path[:0] = [str(ROOT / "sim" / "s0"), str(ROOT / "px4"), str(ROOT / "avoid")]
OUT = Path(sys.argv[1]).resolve(); FPS = 30


def quat(R):
    """w x y z of a rotation matrix, body (ahead, left, up) to world (east, north, up)."""
    w = math.sqrt(max(0.0, 1 + R[0, 0] + R[1, 1] + R[2, 2])) / 2; return [w, (R[2, 1] - R[1, 2]) / 4 / w, (R[0, 2] - R[2, 0]) / 4 / w, (R[1, 0] - R[0, 1]) / 4 / w] if w > 1e-3 else [0, 0, 0, 1.0]


def stretch(M, lo, hi, g):
    return np.clip(np.clip((M - lo) / (hi - lo), 0, 1) ** g * 255, 0, 255).astype(np.uint8)


def india(name="VER-4_1023_1101_H100d", k=388743, level="day"):
    import india
    import india_real as R
    import repeats
    import sites
    H = R.H; block = name.split("_")[0]; group = "veraval" if block in ("VER-1", "VER-2", "VER-3", "VER-4") else "ver2"; work = OUT / "work"; H.WORK = work; india.SITES.update(H.SETS["dev"]); sites.SITES_DIR = work / "sites"; H.build(group, name.split("_")[0], 100); d = OUT / "india"; d.mkdir(parents=True, exist_ok=True)
    site = R.GauntletSite(name); m = site.manifest; ox, oy = m["top_left_utm"]; s = india.SITES[group]; e0, n0 = s["blocks"][name.split("_")[0]]; n1 = n0 + 3 * india.N; size = m["size_px"] * m["res_m"]
    whole = {}
    for role, day in (("world", name.split("_")[2]), ("map", name.split("_")[1])):                                                     # the whole block in colour, 1 m; the window flown over lies inside it
        M = np.zeros((india.BLOCK_M, india.BLOCK_M, 3), np.float32); st = next(v for q, v in s["dates"].items() if q == day)
        for e, n, r, c in india.tile_keys(group, name.split("_")[0]):
            M[r * india.N:(r + 1) * india.N, c * india.N:(c + 1) * india.N] = cv2.imread(str(india.TILES / group / f"{st}_{e}_{n}.tif"), -1)[..., :3]
        v = M.reshape(-1, 3); whole[role] = M; lo, hi = np.percentile(v, .3, axis=0), np.percentile(v, 99.8, axis=0); cv2.imwrite(str(d / f"{role}.png"), stretch(M, lo, hi, 0.75))
    big = H.ground_height(s["zone"], e0, n1, 1.0, india.BLOCK_M); np.save(d / "dem.npy", big)
    z = np.load(ROOT / "results" / "india_real" / level / f"{name.split('_')[0]}.npz"); r = z[f"{name}/{k}/rows"]; why = z[f"{name}/{k}/reason"]; C = {c: r[:, i] for i, c in enumerate(R.COLS)}
    q = R.draw(level, k); import gauntlet; import realism; gauntlet._cache.clear()
    p = H.height.follow_terrain(india.run_random(np.random.default_rng([gauntlet.BASE_SEED, k]), 0.0), site.world_dem, 100.0); spec = dict(realism.SPEC, **{x: v for x, v in q.items() if x in R.PICTURE}); loop = realism.WeatherLoop(p, spec, k)
    T = float(r[-1, 0]); t = np.arange(0, T, 1 / FPS); S = [loop._state(x) for x in t]; P = np.array([a[0] for a in S]); assert np.abs(np.array([loop._state(x)[0][:2] for x in r[:, 0]]) - r[:, 1:3]).max() < 1e-6, "not the flight in the log"
    off = [ox - e0, (n1 - india.BLOCK_M) * -1 + (oy - size)]                                                                         # window's south-west corner inside the block, metres
    out = dict(name=name, k=k, level=level, size=india.BLOCK_M, window=[ox - e0, oy - size - (n1 - india.BLOCK_M), size], fps=FPS, pos=(P + [*[ox - e0, oy - size - (n1 - india.BLOCK_M)], 0]).round(3).tolist(), quat=[[round(float(x), 5) for x in quat(a[2])] for a in S],
               log=dict(t=C["t"].tolist(), err=np.hypot(C["est_x"] - C["true_x"], C["est_y"] - C["true_y"]).round(3).tolist(), est=(np.c_[C["est_x"], C["est_y"]] + [ox - e0, oy - size - (n1 - india.BLOCK_M)]).round(3).tolist(), pl=C["pl"].round(3).tolist(), used=C["used"].astype(int).tolist(), lost=(C["lost"].astype(int) & 1).tolist(), accepted=C["accepted"].astype(int).tolist(),
                        fix=[[None, None] if not np.isfinite(a) else [round(a + ox - e0, 2), round(b + oy - size - (n1 - india.BLOCK_M), 2)] for a, b in zip(C["v2_est_x"], C["v2_est_y"])], why=[str(x) for x in why]), draws={x: v for x, v in q.items() if isinstance(v, (int, float))}, speed=loop.speed, wind=loop.wind.tolist(), sun=[spec["sun_azimuth_deg"], spec["sun_elevation_deg"]])
    (d / "scene.json").write_text(json.dumps(out)); print("india", name, k, "seconds", round(T), "trusted %.1f %%" % (100 * (C["pl"] < 15).mean()), "largest error while trusted %.1f m" % max(e for e, p_ in zip(out["log"]["err"], out["log"]["pl"]) if p_ < 15))


def closed():
    d = OUT / "city"; d.mkdir(parents=True, exist_ok=True); D = ROOT / "data" / "sites" / "garden_city"
    if not D.exists():
        D = Path("/home/user/gd/gnss-denied/data/sites/garden_city")
    m = json.loads((D / "manifest.json").read_text()); cv2.imwrite(str(d / "world.png"), cv2.imread(str(D / "world.png"), -1)[..., :3]); np.save(d / "dem.npy", np.load(D / "dem_m.npy").astype(np.float32)); out = dict(size=m["size_px"] * m["res_m"], res=m["res_m"])
    for tag, f in (("with", "drift_s1"), ("without", "s1_confirm_control")):
        z = np.load(ROOT / "results" / "closed_loop" / f / "garden_city_4.npz"); out[tag] = dict(track=np.round(z["track"].astype(float), 4).tolist(), **{c: np.round(z[c].astype(float), 3).tolist() for c in ("t", "phase", "true_x", "true_y", "cmd_x", "cmd_y", "pl", "used")})
    (d / "scene.json").write_text(json.dumps(out)); print("city", {k: len(v["t"]) for k, v in out.items() if isinstance(v, dict)})


def wood(name="z1_0", seed=34020):
    """One judged world with wires and things that move, flown by PX4 with the obstacle layer (avoid/PX4_BOTH_MARKS.md)."""
    import gzip
    import px4_fly as P
    d = OUT / "wood"; d.mkdir(parents=True, exist_ok=True); r = next(q for q in json.loads((ROOT / "avoid" / "px4_both_judged" / f"{name}.json").read_text()) if q["seed"] == seed); T = np.array(json.load(gzip.open(ROOT / "avoid" / "px4_both_judged" / f"{name}_tracks.json.gz"))[str(seed)])
    P.Strung.share = 0.3; w = P.Both(seed); near = []
    for q in T:
        w.when(float(q[0])); near.append(round(float(w.gap(q[1:4])), 3))
    out = dict(seed=seed, speed=float(w.speed), height=float(w.height), hit=r["hit"], done=r["done"], near=r["near"], cyl=w.cyl.round(3).tolist(), ball=w.fixed.round(3).tolist(), box=w.box.round(3).tolist(), wire=w.wire.round(4).tolist(), start=w.start.round(3).tolist(), vel=w.vel.round(3).tolist(), track=T.round(3).tolist(), gap=near)
    (d / "scene.json").write_text(json.dumps(out)); print("wood", seed, w.kind, "seconds", T[-1, 0], "nearest in the log", r["near"], "again from the track", min(near), len(w.cyl), "trunks and poles", len(w.wire), "wires", len(w.start), "things")


def real():
    """The recorded flight in Germany: real photos, the state's aerial photo as map, and where the software put each picture (results/second_door/real_flights.json, way open)."""
    L = Path("/home/user/ltc/replay_203000"); d = OUT / "real"; (d / "cam").mkdir(parents=True, exist_ok=True); z = np.load(L / "flight" / "frames.npz"); R = next(q["rows"] for q in json.loads((ROOT / "results" / "second_door" / "real_flights.json").read_text()) if q["job"] == ["german", "open"]); m = json.loads((L / "map" / "map.json").read_text()); q = np.load(L / "map" / "layers.npz")
    assert len(R) == len(z["t"]); ok = np.array([r["pl"] < 15 for r in R]); run = best = 0
    for i, o in enumerate(ok):
        run = run + 1 if o else 0; best = max(best, (run, i))if isinstance(best, tuple) else (run, i)
    out = dict(origin=m["origin"], res=float(q["res"]), shape=list(q["grey"].shape), true=z["true_xyz"].round(2).tolist(), yaw=[round(math.atan2(-a[1, 1], -a[0, 1]), 4) for a in z["true_r_wc"]], t=z["t"].round(2).tolist(), rows=[dict(off=r["off"], err=round(r["err"], 2), pl=round(r["pl"], 4), used=r["used"]) for r in R], trusted=float(ok.mean()), longest=list(map(int, best)))
    (d / "scene.json").write_text(json.dumps(out)); print("real", len(R), "pictures, trusted %.1f %%" % (100 * ok.mean()), "longest stretch", best, "used", sum(r["used"] for r in R), "z", z["true_xyz"][:, 2].min().round(), z["true_xyz"][:, 2].max().round())


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True); [dict(india=india, city=closed, wood=wood, real=real)[q]() for q in sys.argv[2:] or ["india", "city", "wood", "real"]]
