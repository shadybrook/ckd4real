"""A recorded flight in one common format, and its replay through our navigation chain, one frame at a time.

On disk, a flight is a folder: flight.json (what it is, truth accuracy, licence, label), frames.npz (one row per frame) and
img/000000.png ... (undistorted, grey, lossless). A map is a folder too: map.json and layers.npz (grey 8 bit, terrain float32).
Positions are metres in a local grid, x east, y north, on world.Layer's convention (row 0 is the SOUTH edge). Layer samples with
float32 coordinates, so the origin must be local: UTM northings themselves would be half a metre coarse.

A camera attitude is kept as recorded, camera to world (OpenCV axes: x right, y down, z along the optical axis). Our front end wants
a body attitude with the camera fixed under it (frames.R_BC). body_from_camera() gives the body attitude such a vehicle would have;
the front end only ever forms r_wb @ R_BC, so navfix.py, relevel.py and attitude.py stay as they are.

Scale k: the matcher is tuned at 100 m above ground. The map is resampled to k x 0.6 m, patch and search radius are k times larger,
and the matcher is told the resolution is still 0.6 m, so its own lengths in metres (contrast window 4 m, runner-up distance 6 m, edge
blurs, 3 m agreement of the two matchers) grow with k as well. k is fixed per flight. k = 1 changes nothing, to the bit.

Truth is in the record for scoring and for making odometry and attitude errors; Replay never passes it to the front end or the filter.
"""
import json
import math
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[2] / "px4")]

import cv2                                                                       # noqa: E402
import numpy as np                                                               # noqa: E402

import attitude                                                                  # noqa: E402
import online                                                                    # noqa: E402
import repeats                                                                   # noqa: E402
from chain import PATCH_SIZES, RADIUS_M, Vio                                     # noqa: E402
from frames import R_BC, Camera, rot_x, rot_y, rot_z                             # noqa: E402
from frontend import StableGround, fuse                                          # noqa: E402
from matcher_struct import edge_channels, match_struct                           # noqa: E402
from matcher_v2 import match_v2                                                  # noqa: E402
from navfix import _prepare, _to_world                                           # noqa: E402
from relevel import relevel                                                      # noqa: E402
from run_s0 import BARO_BIAS_M, BARO_SIGMA_M, ODO_SCALE_ERR, ODO_STEP_SIGMA_M, ODO_YAW_DRIFT_RAD_PER_S  # noqa: E402
from world import Layer                                                          # noqa: E402

cv2.setNumThreads(1)
MAP_RES_M, SHORT_PX, DESIGN_AGL_M = 0.6, 480, 100.0
SHORT_SIDE_M = DESIGN_AGL_M * SHORT_PX / Camera().fy                             # ground under the short side of the simulator's picture: 105 m
REAL, SIM = "real images, simulated odometry", "simulated images, simulated odometry"
READS = ("v2_raw_std", "v2_ncc_best", "v2_ncc_second", "v2_ncc_margin", "v2_agree_m")


# ---------------------------------------------------------------- camera
@dataclass(frozen=True)
class PinholeK:
    """frames.Camera with its numbers given instead of derived from a field of view. Same methods, the very same code."""
    width: int
    height: int
    fx: float
    fy: float
    cx: float
    cy: float
    rays_world, project = Camera.rays_world, Camera.project

    @classmethod
    def of(cls, cam):
        return cls(cam.width, cam.height, cam.fx, cam.fy, cam.cx, cam.cy)


def body_from_camera(r_wc):
    return np.asarray(r_wc, float) @ R_BC.T


def camera_from_body(r_wb):
    return np.asarray(r_wb, float) @ R_BC


def mounted(r_wb, r_bc):
    """Camera to world, from the vehicle's attitude and a gimbal or mount: camera axes written in body axes."""
    return np.asarray(r_wb, float) @ np.asarray(r_bc, float)


class Undistort:
    """Lens distortion (OpenCV's model k1 k2 p1 p2 k3 ...) taken out once per picture, then the picture averaged down to a short side of SHORT_PX.

    Averaging matters: a 0.1 m picture point-sampled on a 3 m map grid would be noise. Afterwards one map pixel is about 2.7 picture
    pixels, as in the simulator."""

    def __init__(self, k, dist, size, short_px=SHORT_PX):
        k, (w, h) = np.asarray(k, float).reshape(3, 3), size
        assert k[0, 1] == 0, "skew is not modelled"
        self.maps = None if dist is None or not np.any(dist) else cv2.initUndistortRectifyMap(k, np.asarray(dist, float), None, k, (w, h), cv2.CV_32FC1)
        s = min(1.0, short_px / min(w, h))
        self.size = (round(w * s), round(h * s))
        sx, sy = self.size[0] / w, self.size[1] / h
        self.cam = PinholeK(*self.size, k[0, 0] * sx, k[1, 1] * sy, (k[0, 2] + 0.5) * sx - 0.5, (k[1, 2] + 0.5) * sy - 0.5)

    def __call__(self, img):
        if img.ndim == 3:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        if self.maps is not None:
            img = cv2.remap(img, *self.maps, cv2.INTER_LINEAR)
        return img if self.size == img.shape[1::-1] else cv2.resize(img, self.size, interpolation=cv2.INTER_AREA)


# ---------------------------------------------------------------- map
def coarser(layer, res):
    """Averaged down to a coarser grid, as world.downsample, which cuts a map that is not square."""
    f = res / layer.res
    if f == 1.0:
        return layer
    data = cv2.GaussianBlur(layer.data, (0, 0), 0.5 * f) if f > 1 else layer.data
    h, w = (int(math.floor((n - 1) * layer.res / res + 1e-9)) + 1 for n in data.shape)
    mx, my = np.meshgrid(np.arange(w, dtype=np.float32) * np.float32(f), np.arange(h, dtype=np.float32) * np.float32(f))
    return Layer(cv2.remap(data, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), res)


SHUT = False                                     # True: maps without another year as they were treated before 2026-12-26; replays stored before then were made that way


class NoArchive:
    """One map and no other year: nothing shows which ground held still, so the second matcher may not rescue a weak match (frontend.fuse, branch B). As it was until 2026-12-26."""

    def stable(self, x, y, half_m):
        return False


class NoRepeat:
    """The same map as in px4/chain.second_way: both matchers agreeing count where it does not look like itself within 200 m (repeats.py). Tested: results/second_door/REAL_MARKS.md.
    In the matcher's metres: k times higher up everything is k times larger, the 200 m too, as FrontEnd scales the matchers."""

    def __init__(self, tex):
        self.k = tex.res / MAP_RES_M; self.g = repeats.Ground(SimpleNamespace(data=tex.data, res=MAP_RES_M))

    def stable(self, x, y, half_m):
        return self.g.stable(x / self.k, y / self.k, half_m / self.k)


@dataclass
class ReplayMap:
    map_tex: Layer
    map_dem: Layer
    info: dict                                 # name, source, year, licence, origin, map_info {map_bias_bound_m, status}, stable (tiles) or None

    @property
    def ground(self):
        s = self.info.get("stable")
        if not s:
            return NoArchive() if SHUT else NoRepeat(self.map_tex)
        g = StableGround.__new__(StableGround); g.__dict__.update(s)
        return g

    def scaled(self, k):
        return replace(self, map_tex=coarser(self.map_tex, MAP_RES_M * k))

    def save(self, folder):
        d = Path(folder); d.mkdir(parents=True, exist_ok=True)
        grey = np.round(self.map_tex.data * 255.0).astype(np.uint8)
        np.savez(d / "layers.npz", grey=grey, dem=self.map_dem.data, res=self.map_tex.res, dem_res=self.map_dem.res)
        (d / "map.json").write_text(json.dumps(self.info, indent=2))

    @classmethod
    def load(cls, folder):
        z = np.load(Path(folder) / "layers.npz")
        return cls(Layer(z["grey"].astype(np.float32) / 255.0, float(z["res"])), Layer(z["dem"], float(z["dem_res"])), json.loads((Path(folder) / "map.json").read_text()))


def scale_for(agl_m, cam):
    """k from the height above ground, or from the ground the picture covers if that is less: with a narrower lens than the simulator's 70 deg a patch
    scaled by height alone does not fit into the picture."""
    footprint = agl_m * min(cam.width / cam.fx, cam.height / cam.fy)
    return min(agl_m / DESIGN_AGL_M, footprint / SHORT_SIDE_M)


# ---------------------------------------------------------------- the record
ARRAYS = dict(t=(), true_xyz=(3,), true_r_wc=(3, 3), k=(4,), z_meas=(), r_wc_meas=(3, 3), odo_xy=(2,), prior_xy=(2,))


@dataclass
class Flight:
    """meta: name, dataset, images (real | simulated), label, truth {accuracy_m, source}, licence, size, init_xy, init_sigma_m, and how odometry, height and
    attitude errors were made. Arrays, one row per frame: t (s), true_xyz (m), true_r_wc (camera to world), k (fx fy cx cy), z_meas (m, same datum as
    the terrain), r_wc_meas, odo_xy (m), prior_xy (m, the simulator's own prior; NaN where there is none)."""
    meta: dict
    a: dict
    folder: Path = None
    img: dict = field(default_factory=dict)    # pictures held in memory, before saving

    def __len__(self):
        return len(self.a["t"])

    def image(self, i):
        if i in self.img:
            return self.img[i]
        p = Path(self.folder) / "img" / f"{i:06d}.png"
        im = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        if im is None or im.shape[::-1] != tuple(self.meta["size"]):
            raise RuntimeError(f"{p}: missing, or not {self.meta['size']}")
        return im

    def cam(self, i):
        return PinholeK(*self.meta["size"], *map(float, self.a["k"][i]))

    def check(self):
        n = len(self)
        for name, shape in ARRAYS.items():
            assert self.a[name].shape == (n, *shape), (name, self.a[name].shape)
            assert name == "prior_xy" or np.isfinite(self.a[name]).all(), f"{name}: not finite"
        assert (np.diff(self.a["t"]) > 0).all(), "time must increase"
        for name in ("true_r_wc", "r_wc_meas"):
            r = self.a[name]
            assert np.abs(r @ r.transpose(0, 2, 1) - np.eye(3)).max() < 1e-6 and (np.linalg.det(r) > 0).all(), f"{name}: not rotations"
            assert (r[:, 2, 2] < 0).all(), f"{name}: the camera looks at or above the horizon"
        assert self.meta["label"] == dict(real=REAL, simulated=SIM)[self.meta["images"]]
        assert "accuracy_m" in self.meta["truth"], "the truth's stated accuracy, or null"
        return self

    def save(self, folder):
        self.check()
        d = Path(folder); (d / "img").mkdir(parents=True, exist_ok=True)
        for i, im in self.img.items():
            assert im.dtype == np.uint8 and im.shape[::-1] == tuple(self.meta["size"])
            cv2.imwrite(str(d / "img" / f"{i:06d}.png"), im, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        np.savez(d / "frames.npz", **{q: self.a[q] for q in ARRAYS})
        (d / "flight.json").write_text(json.dumps(self.meta, indent=2))

    def convert(self, source, lens, folder):
        """Writes the record and its pictures (meta["files"], looked up in `source`), undistorted, one in memory at a time."""
        self.save(folder)
        for i, name in enumerate(self.meta["files"]):
            im = cv2.imread(str(Path(source) / name), cv2.IMREAD_GRAYSCALE)
            if im is None:
                raise RuntimeError(f"{source}/{name}: missing")
            cv2.imwrite(str(Path(folder) / "img" / f"{i:06d}.png"), lens(im), [cv2.IMWRITE_PNG_COMPRESSION, 1])

    @classmethod
    def load(cls, folder):
        z = np.load(Path(folder) / "frames.npz")
        return cls(json.loads((Path(folder) / "flight.json").read_text()), {q: z[q] for q in ARRAYS}, Path(folder)).check()


# ---------------------------------------------------------------- errors put on a recorded truth
def persistent_errors(t, rng, tilt_deg=None, yaw_deg=None, const_share=0.5, tau_s=attitude.TAU_S):
    """attitude.persistent_errors for frames that are not evenly spaced (that one takes the first step for all). Same draws, same result when they are."""
    s = np.radians([tilt_deg or attitude.ROLL_PITCH_SIGMA_DEG] * 2 + [yaw_deg or attitude.YAW_SIGMA_DEG])
    sc, sw = s * math.sqrt(const_share), s * math.sqrt(1 - const_share)
    const, w, out = rng.normal(0, 1, 3) * sc, rng.normal(0, 1, 3) * sw, []
    for i in range(len(t)):
        out.append(const + w)
        a = math.exp(-(t[min(i + 1, len(t) - 1)] - t[min(i, len(t) - 2)]) / tau_s)
        w = a * w + math.sqrt(1 - a * a) * rng.normal(0, 1, 3) * sw
    return np.array(out)


def degrade_attitude(t, r_wc, rng, **kw):
    """S1's spec on a recorded attitude: 0.5 deg roll and pitch, 2 deg heading, half constant and half wandering with 60 s, as px4/chain.py Sensors."""
    e = persistent_errors(t, rng, **kw)
    return np.stack([camera_from_body(rot_z(q[2]) @ body_from_camera(r) @ rot_x(q[0]) @ rot_y(q[1])) for q, r in zip(e, r_wc)])


def degrade_height(z, rng):
    return np.asarray(z, float) + BARO_BIAS_M + rng.normal(0, BARO_SIGMA_M, len(z))


def exam_odometry(t, xy, rng, scale=ODO_SCALE_ERR, yaw_rate=ODO_YAW_DRIFT_RAD_PER_S, step_sigma_m=ODO_STEP_SIGMA_M):
    """run_s0.run's VIO: exact scale error, heading that starts right and drifts, white noise per FRAME (not per second)."""
    odo, out = np.array(xy[0], float), [np.array(xy[0], float)]
    for i in range(1, len(t)):
        ang = yaw_rate * float(t[i] - t[0])
        c, s = math.cos(ang), math.sin(ang)
        d = (xy[i] - xy[i - 1]) * (1.0 + scale)
        odo = odo + np.array([c * d[0] - s * d[1], s * d[0] + c * d[1]]) + rng.normal(0.0, step_sigma_m, 2)
        out.append(odo)
    return np.array(out)


class _Grid:
    vec_from_ned = vec_to_ned = staticmethod(lambda v: np.asarray(v, float))


def s1_odometry(t, xyz, rng, scale=0.015, yaw_deg=1.5, bias_mps=0.05):
    """The closed loop's VIO (px4/chain.py): scale and heading error unknown at the start and wandering, plus a constant velocity error."""
    v, out = Vio(_Grid, rng, scale=scale, yaw_deg=yaw_deg, bias_mps=bias_mps), []
    for i in range(len(t)):
        dt = float(t[i] - t[i - 1]) if i else 0.0
        v.step(dt, xyz[i], (xyz[i] - xyz[i - 1]) / dt if i else np.zeros(3))
        out.append(v.frame_odo() if i else (0.0, 0.0))
    return np.array(out) + np.asarray(xyz[0][:2])


# ---------------------------------------------------------------- the replay
class FrontEnd:
    """px4/chain.py FrontEnd with camera, map, patch sizes, radius and scale as inputs. With the simulator's values it returns the same fields, to the bit."""

    def __init__(self, cam, m, k=1.0):
        self.cam, self.m, self.k, self.ground = cam, m, k, m.ground
        self.unit = m.map_tex.res / k                                            # what the matcher is told: 0.6 m whatever the height
        self.feat = edge_channels(m.map_tex.data * np.float32(255.0), self.unit)
        self.sizes, self.radius = tuple(k * p for p in PATCH_SIZES), k * RADIUS_M

    def fix(self, img, c_est, r_est):
        m, k, res = self.m, self.k, self.m.map_tex.res
        prep = _prepare(img, self.cam, c_est, r_est, m.map_tex, m.map_dem, self.sizes[0], self.radius, self.sizes)
        ok = not isinstance(prep, str)
        v2 = match_v2(prep["patch"], prep["search"], self.unit) if ok else {}
        xy = _to_world(prep, c_est, v2["center_x"], v2["center_y"]) if ok else None
        f = dict(v2_reason="" if ok else prep, v2_est_x=xy and xy[0] / k, v2_est_y=xy and xy[1] / k, **{q: v2.get(q[3:]) for q in READS})
        source, half = "", 0.0
        if ok:
            half = prep["n"] * res / 2
            q = np.clip(np.round(prep["patch"]), 0, 255).astype(np.uint8)
            s = match_struct(q, self.feat[prep["r0"]:prep["r0"] + prep["search"].shape[0], prep["c0"]:prep["c0"] + prep["search"].shape[1]], self.unit)
            e = _to_world(prep, c_est, s["center_x"], s["center_y"])
            f, source = fuse(f, dict(est_x=e[0] / k, est_y=e[1] / k, margin=s["margin"]), self.ground, prep["cc"] * res + xy[0] - c_est[0],
                             prep["rc"] * res + xy[1] - c_est[1], half)            # fuse compares the two positions in matcher metres
        f = dict(f, fix_source=source, match_x=xy and xy[0], match_y=xy and xy[1], v2_est_x=xy and xy[0], v2_est_y=xy and xy[1],
                 patch_n=prep["n"] if ok else 0)                                    # match_x, y: before terrain levelling
        g, height = attitude.ground(np.asarray(c_est, float), r_est, m.map_dem)
        if ok:
            f["v2_est_x"], f["v2_est_y"], height = relevel(xy, c_est, g, half, m.map_dem)
        f.update(zip(attitude.FIELDS, attitude.sensitivity(r_est, height).ravel().tolist()))
        return f


def make_filter(init_xy, init_sigma_m, map_info, k=1.0, **over):
    """The champion, px4/online.py. Only its two "independent ground" steps follow the patch: 80 m means "no shared ground" for an 80 m patch, not for a 400 m one."""
    if k != 1.0:
        over = dict(dict(confirm_step_m=80.0 * k, conflict_step_m=80.0 * k), **over)
    info = dict(map_info, status="certified") if map_info["status"] == "measured" else map_info   # one map, bound measured on the dev flight: no certificate is possible
    keep, online.FILTER = online.FILTER, replace(online.FILTER, **over)
    try:
        return online.OnlineFilter(init_xy, init_sigma_m, info)
    finally:
        online.FILTER = keep


def replay(fl, m, k=1.0, window="prediction", frames=None, stop=False, flt=None, over=None, say=None, helper=None):
    """One row per frame: the fields the filter reads, its output, truth for the scorer.

    window: "prediction" (as in flight: the filter's own position) or "prior" (the simulator's logged prior, always within 40 m of the truth).
    stop: end at the first hazardous output (MARKS.md A9). frames: a range, to split a long replay; give the same flt again to go on.
    helper: class like recover.Recovery, may add a strip fix to the row before the filter sees it (needs over = dict(strips="S1"))."""
    assert window in ("prediction", "prior")
    if m.map_tex.res != MAP_RES_M * k:
        m = m.scaled(k)
    a, rows, front = fl.a, [], FrontEnd(fl.cam(0), m, k)
    flt = flt or make_filter(fl.meta["init_xy"], fl.meta["init_sigma_m"], m.info["map_info"], k, **(over or {}))
    helper = helper and helper(front)
    for i in frames if frames is not None else range(len(fl)):
        front.cam, odo = fl.cam(i), a["odo_xy"][i]
        p = flt.predict_xy(odo[0], odo[1]) if window == "prediction" else a["prior_xy"][i]
        f = front.fix(fl.image(i), np.array([p[0], p[1], a["z_meas"][i]]), body_from_camera(a["r_wc_meas"][i]))
        f.update(t=float(a["t"][i]), odo_x=float(odo[0]), odo_y=float(odo[1]))
        if helper:
            f = helper(i, fl.image(i), np.array([p[0], p[1], a["z_meas"][i]]), body_from_camera(a["r_wc_meas"][i]), odo, math.sqrt(float(np.linalg.eigvalsh(flt.P[0:2, 0:2]).max())), f)
        o = flt.step(f)
        x, y = a["true_xyz"][i][:2]
        rows.append(dict(f, true_x=float(x), true_y=float(y), prior_x=float(p[0]), prior_y=float(p[1]), est_x=o["est_x"], est_y=o["est_y"], pl=o["pl"],
                         used=o["used"], why=o["reason"] or ""))
        if say and i % say == 0:
            print(f"  frame {i}: {f['fix_source'] or f['v2_reason'] or 'refused'}, error {math.hypot(o['est_x'] - x, o['est_y'] - y):.1f} m, protection level {o['pl']:.1f} m", flush=True)
        if stop and math.hypot(o["est_x"] - x, o["est_y"] - y) > 15.0 > o["pl"]:
            print(f"STOPPED at the first hazardous output, frame {i}"); break
    return rows, flt
