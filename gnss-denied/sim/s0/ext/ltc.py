"""Leaving the City (Schleiss et al., ECCV 2026) -> the replay format. Written from public documentation; the fields below were checked on the sensor files of one flight on 2026-12-24 (2022-06-10-10-42-22). Never run on its pictures and maps yet.

Read for this: README, data/README.md and the readers of pygeon (github.com/hlzmnhnry/pygeon, MIT), the authors' own tools; README of georaffer. Not read: the
paper and the dataset's page (hosts not reachable from here). What each field is known from:

  field                                                                                         source                     state
  <campaign>/{camera,ins,imu,barometer,gps_*,magnetometer}.csv, calibration/*.json, images/     data/README.md             confirmed
  camera.csv index, timestamp, exposure; ins.csv timestamp, latitude, longitude, altitude, quat.x..w, undulation, position_accuracy.*    csv_readers.py    confirmed
  timestamps in microseconds (argument names t_start_us)                                        vgl_iterator.py            confirmed
  pictures named <timestamp>.png or <index>.png, no leading zeros                               vgl_iterator.py            confirmed: <index>.png (names="index")
  camera.json K (3x3), dist, width, height; OpenCV distortion                                   calibrations.py, images.py confirmed
  extrinsics.json T_bc: camera to body, T_world_camera = T_world_body @ T_bc                    README                     confirmed
  quaternion: body to NED, true north; positions ETRS89, UTM 32N (EPSG:25832)                   README, se3.py             confirmed
  the published T_bc belongs to poses WITHOUT the correction true north -> grid north           README                     confirmed: so none is applied here
  accuracy: INS-stated 1 sigma per sample, m ("a few cm")                                       README                     confirmed; early exports hold zeros
  altitude: above sea level (209.6 m on the ground at the airfield; `undulation` 47.9 m is separate)                                 ins.csv, 2026-12-24        confirmed: altitude="terrain"
  body axes: forward-right-down, taken from "body to NED"                                       -                          UNCONFIRMED (T_bc carries it either way)
  50 pictures per second, 1600 x 1100, 8 bit grey, 1.2 MB each; one zip holds 10,000 of them uncompressed (11 GB), so single ones can be read by HTTP range     data, 2026-12-24           confirmed
  height above ground 290 to 730 m, median 488 m; 45 m/s; INS 200 Hz, 1 sigma 5 cm, roll and pitch 0.08 deg, heading 0.15 deg     data, 2026-12-24           confirmed
  rolling or global shutter                                                                     -                          UNCONFIRMED
  pressure unit in barometer.csv                                                                -                          UNCONFIRMED (not used: height is made from the truth, S1's error)

Maps: georaffer writes GeoTIFFs named <region>_<zone>_<easting>_<northing>_<year>.tif in UTM 32N, 1 km tiles; it needs rasterio and GDAL, which are not in
requirements.lock. Its OUTPUT can be read here without them (geotiff.py).
"""
import csv
import json
from pathlib import Path

import numpy as np

import geotiff
import replay_flight as rf
from geo import ENU_NED, quat_dcm, utm
from world import Layer

ASK = dict(altitude="'terrain' if `altitude` is in the surface model's datum, 'ellipsoid' if `undulation` has to be taken off",
           names="'timestamp' or 'index': what the pictures are named by")
ZONE = 32


def table(path, cols, optional=()):
    with open(path, newline="") as fh:
        r = csv.reader(fh); head = [q.strip() for q in next(r)]
        lost = [q for q in cols if q not in head]
        if lost:
            raise SystemExit(f"{path}: columns {lost} are missing; found {head}")
        T = [q for q in r if q]
    out = {q: np.array([row[head.index(q)] for row in T], np.int64 if q in ("timestamp", "index") else float) for q in cols}
    out.update({q: np.array([row[head.index(q)] for row in T], float) if q in head else np.full(len(T), np.nan) for q in optional})
    return out


def pose_at(ins, t, max_gap_us=100_000):
    """INS sample interpolated to the picture's time (pygeon takes the nearest). Quaternions: normalised linear between neighbours. None across a gap."""
    j = int(np.searchsorted(ins["timestamp"], t))
    if j == 0 or j == len(ins["timestamp"]):
        return None
    t0, t1 = ins["timestamp"][j - 1], ins["timestamp"][j]
    if t1 - t0 > max_gap_us:
        return None
    w = float(t - t0) / float(t1 - t0)
    q0, q1 = (np.array([ins[f"quat.{a}"][i] for a in "wxyz"]) for i in (j - 1, j))
    q = (1 - w) * q0 + w * (q1 if q0 @ q1 >= 0 else -q1)
    lin = lambda name: (1 - w) * ins[name][j - 1] + w * ins[name][j]
    return lin("latitude"), lin("longitude"), lin("altitude"), lin("undulation"), quat_dcm(q)


def load(campaign, assume, m, origin, start_us, stop_us, rate_hz=2.0, rng=None, odometry="s1", odo_kw=None):
    """One slice of a campaign. m: ReplayMap on a grid whose (0, 0) is `origin` (easting, northing, UTM 32N). Returns Flight and the lens (Undistort)."""
    missing = [f"  {q}: {why}" for q, why in ASK.items() if q not in assume]
    if missing:
        raise SystemExit("Leaving the City: not confirmed by public documentation, answer in `assume`:\n" + "\n".join(missing))
    c = Path(campaign)
    rng = rng or np.random.default_rng([2026, sum(map(ord, c.name))])
    cal, ext = json.loads((c / "calibration" / "camera.json").read_text()), json.loads((c / "calibration" / "extrinsics.json").read_text())
    T_bc = np.array(ext["T_bc"], float).reshape(4, 4)
    assert np.allclose(T_bc @ np.array(ext["T_cb"], float).reshape(4, 4), np.eye(4), atol=1e-6), "T_bc and T_cb are not inverses"
    lens = rf.Undistort(np.array(cal["K"], float), np.array(cal["dist"], float).ravel(), (int(cal["width"]), int(cal["height"])))
    pics = table(c / "camera.csv", ["index", "timestamp"])
    ins = table(c / "ins.csv", ["timestamp", "latitude", "longitude", "altitude", "quat.x", "quat.y", "quat.z", "quat.w", "undulation"], ["position_accuracy.x", "position_accuracy.y"])
    a, files, next_t, no_pose = {q: [] for q in ("t", "true_xyz", "true_r_wc")}, [], start_us, 0
    for idx, ts in zip(pics["index"], pics["timestamp"]):
        if ts < next_t or ts > stop_us:
            continue
        p = pose_at(ins, ts)
        if p is None:
            no_pose += 1; continue
        lat, lon, alt, und, r_ned = p
        e, n = utm(lat, lon, ZONE)
        r_wb = ENU_NED @ r_ned                                                    # true north on purpose, see the table above
        xyz = np.array([e - origin[0], n - origin[1], alt - (und if assume["altitude"] == "ellipsoid" else 0.0)]) + r_wb @ T_bc[:3, 3]
        a["t"].append((ts - start_us) * 1e-6); a["true_xyz"].append(xyz); a["true_r_wc"].append(rf.mounted(r_wb, T_bc[:3, :3]))
        files.append(f"{ts if assume['names'] == 'timestamp' else idx}.png")
        next_t = ts + 0.98e6 / rate_hz
    a = {q: np.array(v) for q, v in a.items()}
    a["t"] = a["t"] - a["t"][0]
    near = (ins["timestamp"] >= start_us) & (ins["timestamp"] <= stop_us)
    acc = np.hypot(ins["position_accuracy.x"][near], ins["position_accuracy.y"][near])
    acc = float(np.percentile(acc, 95)) if np.isfinite(acc).all() and (acc > 0).all() else None    # zeros: an early export without the values
    cam, n = lens.cam, len(files)
    odo = rf.s1_odometry(a["t"], a["true_xyz"], rng, **(odo_kw or {})) if odometry == "s1" else rf.exam_odometry(a["t"], a["true_xyz"][:, :2], rng, **(odo_kw or {}))
    a.update(k=np.tile([cam.fx, cam.fy, cam.cx, cam.cy], (n, 1)), z_meas=rf.degrade_height(a["true_xyz"][:, 2], rng), r_wc_meas=rf.degrade_attitude(a["t"], a["true_r_wc"], rng),
             odo_xy=odo, prior_xy=np.full((n, 2), np.nan))
    meta = dict(name=f"ltc_{c.name}", dataset="Leaving the City", images="real", label=rf.REAL, size=list(lens.size), frames=n, files=files,
                truth=dict(accuracy_m=acc, source="RTK / INS, 95 % of the stated 1 sigma"), licence="CC BY 4.0, Fraunhofer FKIE",
                init_xy=(a["true_xyz"][0, :2] + rng.normal(0, 2.0, 2)).tolist(), init_sigma_m=3.0, odometry=dict(model=odometry, **(odo_kw or {})),
                attitude_error="INS attitude, S1's 0.5 / 2 deg added", assume=dict(assume), frames_without_pose=no_pose,
                agl_median_m=float(np.median(a["true_xyz"][:, 2] - m.map_dem.sample(a["true_xyz"][:, 0], a["true_xyz"][:, 1]))))
    return rf.Flight(meta, a), lens


def map_from_tiles(images, surfaces, origin, size_m, res, map_info, name, year, stable=None):
    """1 km tiles as georaffer writes them (GeoTIFF, UTM 32N) on one local grid. images, surfaces: paths. origin: (easting, northing) of (0, 0), size_m: (east, north)."""
    def mosaic(paths, res, grey):
        shape = (int(size_m[1] / res) + 1, int(size_m[0] / res) + 1)
        out, seen = np.zeros(shape, np.float32), np.zeros(shape, bool)
        xs, ys = np.arange(shape[1]) * res + origin[0], np.arange(shape[0]) * res + origin[1]
        for p in paths:
            left, top, sx, sy = geotiff.corners(p)
            im = geotiff.read(p, grey)
            h, w = im.shape[:2]
            c = np.flatnonzero((xs >= left) & (xs < left + w * sx)); r = np.flatnonzero((ys <= top) & (ys > top - h * sy))
            if len(c) and len(r):
                x0, y0 = xs[c[0]], ys[r[0]]
                out[r[0]:r[-1] + 1, c[0]:c[-1] + 1] = geotiff.to_layer(im, left - x0, top - y0, sx, sy, res, (len(r), len(c))).data
                seen[r[0]:r[-1] + 1, c[0]:c[-1] + 1] = True
        if not seen.all():
            raise SystemExit(f"{name}: {100 * (1 - seen.mean()):.1f} % of the map has no tile")
        return Layer(out, res)
    tex = mosaic(images, res, True)
    return rf.ReplayMap(Layer(tex.data / np.float32(255.0), res), mosaic(surfaces, max(res, 1.0), False),
                        dict(name=name, source="state orthophoto and surface model, via georaffer", year=year, licence="dl-de/zero-2-0 (NRW), dl-de/by-2-0 (RLP)", origin=list(origin), map_info=map_info, stable=stable))
