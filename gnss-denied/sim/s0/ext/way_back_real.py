"""The measurement of way_back_study.py on the real German pictures: every second picture is compared once with 300 matcher metres around a place near the truth, and the two score surfaces are kept, so that a rule can be tried without the pictures.
Kinds: right (the map as it is), turned (map turned by 180 deg), east and north (the same map 2 km further on: other ground of the same country, the drone at the same height above it). In the last three every place is wrong. The track is as long as the map, so east and north change to the other side when the map ends.
about (picture turned by 180 deg) and other (picture from half the flight away) are searched where the map is full.
Usage: python way_back_real.py right|turned|east|north|about|other OUT.npz"""
import sys

import replay_flight as rf                                                       # first: sets the paths
import cv2
import numpy as np

import ltc_run as lr
import recover
from seq_surfaces import to_offsets

R, FAR = 300.0, 2000.0


def flight():
    """Run f of ltc_run.py: real pictures, the flight's own attitude, real odometry."""
    import math
    fl, m = rf.Flight.load(lr.WORK / "flight"), rf.ReplayMap.load(lr.WORK / "map"); k = m.info["scale_k"]; m.map_tex.res = rf.MAP_RES_M * k; fl.a["r_wc_meas"] = fl.a["true_r_wc"].copy()
    z = np.load(lr.REPO / "results" / "ext" / "vio" / "203000.npz"); t = z["t"] - z["t"][0]; at = lambda q: np.stack([np.interp(fl.a["t"] + (lr.FIRST_S - z["t"][0]), t, z[q][:, i]) for i in (0, 1)], 1)
    A, B = at("true") - at("true")[0], fl.a["true_xyz"][:, :2] - fl.a["true_xyz"][0, :2]; a, b = A[:, 0] + 1j * A[:, 1], B[:, 0] + 1j * B[:, 1]; g = (np.conj(a) @ b) / (np.conj(a) @ a); assert np.abs(g * a - b).max() < 10.0
    v = at("vel"); v = (v[:, 0] - v[0, 0] + 1j * (v[:, 1] - v[0, 1])) * g; fl.a["odo_xy"] = np.stack([v.real, v.imag], 1) + fl.meta["init_xy"]; return fl, m, k


if __name__ == "__main__":
    kind, out = sys.argv[1:3]; cv2.setNumThreads(1); fl, m, k = flight(); a, res = fl.a, m.map_tex.res; H, W = m.map_tex.data.shape; T = a["true_xyz"]
    if kind == "turned":
        m.map_tex.data = np.ascontiguousarray(m.map_tex.data[::-1, ::-1])
    pic, half_way = fl.image, len(fl) // 2
    if kind == "about":                                                          # the picture stands on its head: right ground, full map, no picture matches
        fl.image = lambda i: np.ascontiguousarray(pic(i)[::-1, ::-1])
    if kind == "other":                                                          # the picture comes from half the flight away: other ground of the same country, full map
        fl.image = lambda i: pic((i + half_way) % len(fl))
    axis, room, move = dict(east=0, north=1).get(kind), R * k + 400, np.zeros(2); on = lambda p, d: bool(room < p[axis] + d < (W, H)[axis] * res - room)
    print(kind, "map km", round(W * res / 1e3, 1), round(H * res / 1e3, 1), flush=True)
    feats = recover.map_features(m.map_tex.data * np.float32(255.0)); front = rf.FrontEnd(fl.cam(0), m, k); rng = np.random.default_rng(20261226); ang, far = rng.uniform(0, 2 * np.pi), rng.uniform(0.2, 0.8) * 60 * k; side = far * np.array([np.cos(ang), np.sin(ang)]); keep = {q: [] for q in "frame odo centre true g half org a b".split()}
    for i in range(0, len(fl), 2):
        if axis is not None and (move[axis] == 0 or not on(T[i], move[axis])):   # the other side when the map ends; the reader breaks the strip there (true jumps)
            move = np.zeros(2); move[axis] = next(d for d in (FAR, -FAR) if on(T[i], d))
        c = T[i, :2] + side + move; dz = float(m.map_dem.sample(np.array([c[0]]), np.array([c[1]]))[0] - m.map_dem.sample(np.array([c[0] - move[0]]), np.array([c[1] - move[1]]))[0]); c = np.array([*c, a["z_meas"][i] + dz]); odo = a["odo_xy"][i]; q = recover.surfaces(fl.image(i), fl.cam(i), c, rf.body_from_camera(a["r_wc_meas"][i]), m.map_tex, m.map_dem, feats, front.sizes, R)
        if q is None:
            continue
        (x, y), g, half = q; (A, org), (B, _) = (to_offsets(s, recover.UNIT, (0.0, 0.0), None, c[:2] / k, odo / k) for s in (x, y))
        for n, v in zip(keep, (i, odo / k, c[:2] / k, (T[i, :2] + move) / k, g / k, half / k, org, A.astype(np.float16), B.astype(np.float16))):
            keep[n].append(v)
        if i % 100 == 0:
            print(kind, i, A.shape, flush=True)
    s = {A.shape for A in keep["a"]}; h, w = (max(q[j] for q in s) for j in (0, 1)); pad = lambda A: np.pad(A, ((0, h - A.shape[0]), (0, w - A.shape[1])), constant_values=np.nan)
    np.savez(out, k=k, kind=kind, **{n: np.stack([pad(q) for q in v]) if n in "ab" else np.array(v) for n, v in keep.items()}); print(kind, len(keep["frame"]), "pictures kept", flush=True)
