"""UAV-VisLoc (Xu et al. 2024) -> the replay format. SKELETON: written from public documentation only, never run on the dataset.

Read for this: the dataset's README (github.com/IntelliSensing/UAV-VisLoc) and the README and loader of GeoAnchor (github.com/YusufGUNEL/GeoAnchor, MIT), who ran it.
Not read: the paper (arXiv not reachable from here) and the data themselves. What each field is known from:

  field                              source                                           state
  03/03.csv, 03/drone/03_0001.JPG,   dataset README                                   confirmed
    03/satellite03.tif, satellite_coordinates_range.csv
  columns num, filename, date, lat,  GeoAnchor's loader                               second-hand
    lon, height, Omega, Kappa, Phi1, Phi2 (missing in flight 07)
  Phi1 = heading of the nose, degrees clockwise from true north; Phi2 = direction of travel     GeoAnchor, measured     second-hand
  Kappa = pitch, Omega = roll        GeoAnchor, measured; the dataset says the opposite          second-hand
  sign: +Kappa moves the picture's centre forward, +Omega to the LEFT                 GeoAnchor's model               second-hand
  camera about 2 deg nose-up of straight down (centre 16 m ahead at 466 m)            GeoAnchor, measured on flight 03  second-hand, to be measured on dev
  heading wrong by -2 to -7 deg depending on direction                                GeoAnchor, measured on flight 03  second-hand; over S1's 2 deg spec
  top of the picture = nose          -                                                UNCONFIRMED
  order of the three rotations       heading, pitch, roll assumed; another order turns the picture by sin(pitch) sin(roll), 0.1 deg at 4 and 2 deg       UNCONFIRMED
  height: above sea level, take-off or ground                                         UNCONFIRMED
  focal length, lens distortion      not published                                    UNCONFIRMED
  header of satellite_coordinates_range.csv (README: "filename latitude longitude")   UNCONFIRMED
  date: format, resolution, time zone; runs backwards in flight 06 (GeoAnchor)        UNCONFIRMED
  accuracy of lat, lon               not stated; GeoAnchor measured 1.5 m scatter across straight legs (scatter, not accuracy)    UNCONFIRMED
  map tif: linear in degrees (EPSG:4326) or in Web Mercator (up to 0.6 m apart)       GeoAnchor treats it as degrees  second-hand

load() refuses to run until the caller has answered every UNCONFIRMED point in `assume`; the answers are written into flight.json.
"""
import csv
import math
from datetime import datetime
from pathlib import Path

import numpy as np

import geotiff
import replay_flight as rf
from frames import rot_x, rot_y, rot_z
from world import Layer

ASK = dict(focal_px="focal length in pixels of the full picture (GeoAnchor fits a ground pixel size instead)",
           dist="lens distortion, OpenCV order, or None for 'taken as none'",
           height_datum="'terrain' = same datum as the terrain layer, 'ground' = above the ground below",
           height_offset_m="added to every height, e.g. geoid or take-off height; measure on the dev flight only",
           mount_pitch_deg="camera looks this much ahead of straight down; measure on the dev flight only",
           top_is_nose="True if the top of the picture points along the nose",
           date_format="strptime format of the date column",
           truth_accuracy_m="stated accuracy of lat, lon; None = not stated")
CORNERS = dict(name=("mapname", "filename", "name"), top=("LT_lat_map", "lt_lat"), left=("LT_lon_map", "lt_lon"), bottom=("RB_lat_map", "rb_lat"), right=("RB_lon_map", "rb_lon"))   # guesses


def attitude_wc(heading_deg, pitch_deg, roll_deg, mount_pitch_deg=0.0):
    """Camera to world. Pitch lifts the nose (picture centre moves ahead), roll moves the picture centre to the left; camera fixed under the body."""
    r = rot_z(math.radians(90.0 - heading_deg)) @ rot_y(-math.radians(pitch_deg + mount_pitch_deg)) @ rot_x(math.radians(roll_deg))
    return rf.camera_from_body(r)


def rows(root, flight):
    with open(Path(root) / flight / f"{flight}.csv", newline="", encoding="utf-8-sig") as fh:
        out = list(csv.DictReader(fh))
    need = ["filename", "lat", "lon", "height", "date", "Omega", "Kappa", "Phi1"]
    if not out or [q for q in need if q not in out[0]]:
        raise SystemExit(f"{flight}.csv: columns {[q for q in need if not out or q not in out[0]]} are missing; found {list(out[0]) if out else []}")
    return out


def map_corners(root, flight):
    """(top lat, left lon, bottom lat, right lon) of the map, from the tif's own tags, else from the coordinate table."""
    tif = Path(root) / flight / f"satellite{flight}.tif"
    t = geotiff.corners(tif)
    if t:
        from PIL import Image
        with Image.open(tif) as im:
            w, h = im.size
        return t[1], t[0], t[1] - h * t[3], t[0] + w * t[2]
    with open(Path(root) / "satellite_coordinates_range.csv", newline="", encoding="utf-8-sig") as fh:
        table = list(csv.DictReader(fh))
    col = {q: next((c for c in names if c in table[0]), None) for q, names in CORNERS.items()}
    if None in col.values():
        raise SystemExit(f"satellite_coordinates_range.csv: header not as guessed, found {list(table[0])}; correct CORNERS")
    r = next(r for r in table if f"satellite{flight}" in r[col["name"]])
    return tuple(float(r[col[q]]) for q in ("top", "left", "bottom", "right"))


def load(root, flight, assume, terrain, map_bound_m, k=None, rng=None, odometry="s1", odo_kw=None, max_frames=None):
    """terrain(lat, lon) -> metres, for arrays. map_bound_m: max(4 m, measured on the dev flight). Returns Flight (pictures not read yet), ReplayMap and the lens."""
    missing = [f"  {q}: {why}" for q, why in ASK.items() if q not in assume]
    if missing:
        raise SystemExit("UAV-VisLoc: not confirmed by public documentation, answer in `assume`:\n" + "\n".join(missing))
    assert assume["top_is_nose"], "another mounting: change attitude_wc"
    rng = rng or np.random.default_rng([1405, int(flight)])
    T = rows(root, flight)
    when = np.array([datetime.strptime(r["date"], assume["date_format"]).timestamp() for r in T])
    keep, last = [], -math.inf                                                    # time must increase: equal or backward stamps are dropped and counted
    for i, t in enumerate(when):
        if t > last:
            keep.append(i); last = t
    dropped = len(T) - len(keep)
    T, when = [T[i] for i in keep[:max_frames]], when[keep[:max_frames]]
    num = lambda q: np.array([float(r[q]) for r in T])
    lat, lon, height = num("lat"), num("lon"), num("height") + assume["height_offset_m"]
    top, left, bottom, right = map_corners(root, flight)
    grid = geotiff.LocalGrid(bottom, left)                                        # origin: the map's south-west corner
    x, y = grid.xy(lat, lon)
    ground = np.asarray(terrain(lat, lon), float)
    z = height + ground if assume["height_datum"] == "ground" else height
    r_wc = np.stack([attitude_wc(h, p, r, assume["mount_pitch_deg"]) for h, p, r in zip(num("Phi1"), num("Kappa"), num("Omega"))])
    # picture size from the first file, then one undistortion for all
    first = geotiff.read(Path(root) / flight / "drone" / T[0]["filename"])
    h, w = first.shape
    lens = rf.Undistort([[assume["focal_px"], 0, (w - 1) / 2], [0, assume["focal_px"], (h - 1) / 2], [0, 0, 1]], assume["dist"], (w, h))
    k = k or rf.scale_for(float(np.median(z - ground)), lens.cam)
    # map and terrain on the local grid
    tif = geotiff.read(Path(root) / flight / f"satellite{flight}.tif")
    sx, sy = (right - left) * grid.east / tif.shape[1], (top - bottom) * grid.north / tif.shape[0]
    tex = geotiff.to_layer(tif, 0.0, (top - bottom) * grid.north, sx, sy, rf.MAP_RES_M * k)
    gy, gx = np.meshgrid(np.arange(0, tex.data.shape[0] * tex.res + 30, 30.0), np.arange(0, tex.data.shape[1] * tex.res + 30, 30.0), indexing="ij")
    dem = Layer(np.asarray(terrain(*grid.latlon(gx, gy)), np.float32), 30.0)
    m = rf.ReplayMap(Layer(tex.data / np.float32(255.0), tex.res), dem,
                     dict(name=f"satellite{flight}", source="Google satellite, from UAV-VisLoc", licence="Google's terms; do not publish pictures", origin=[bottom, left],
                          map_info=dict(map_bias_bound_m=map_bound_m, status="measured"), stable=None))
    t, xyz = when - when[0], np.column_stack([x, y, z])
    odo = rf.s1_odometry(t, xyz, rng, **(odo_kw or {})) if odometry == "s1" else rf.exam_odometry(t, xyz[:, :2], rng, **(odo_kw or {}))
    a = dict(t=t, true_xyz=xyz, true_r_wc=r_wc, k=np.tile([lens.cam.fx, lens.cam.fy, lens.cam.cx, lens.cam.cy], (len(t), 1)), z_meas=rf.degrade_height(z, rng),
             r_wc_meas=rf.degrade_attitude(t, r_wc, rng), odo_xy=odo, prior_xy=np.full((len(t), 2), np.nan))
    meta = dict(name=f"visloc{flight}", dataset="UAV-VisLoc", images="real", label=rf.REAL, size=list(lens.size), frames=len(t), files=[r["filename"] for r in T],
                truth=dict(accuracy_m=assume["truth_accuracy_m"], source="lat, lon of the csv; its attitude is the vehicle's own, not a survey"),
                licence="none stated on GitHub; academic research only, no redistribution (Zenodo copy, second-hand)",
                init_xy=(xyz[0, :2] + rng.normal(0, 2.0, 2)).tolist(), init_sigma_m=3.0, odometry=dict(model=odometry, **(odo_kw or {})),
                attitude_error="recorded attitude taken as truth, S1's 0.5 / 2 deg added", assume={q: v for q, v in assume.items()}, dropped_frames=dropped, scale_k=k)
    return rf.Flight(meta, a), m, lens


def convert(root, flight, out, **kw):
    fl, m, lens = load(root, flight, **kw)
    fl.convert(Path(root) / flight / "drone", lens, Path(out) / "flight"); m.save(Path(out) / "map")
