"""Camera, mounting, undistortion, scaling, loaders (MARKS.md, B6 to B10) and the small parts. Run: python test_ext.py [camera|parts|scorer|mount|lens|scale|visloc|ltc]

The pictures here are rendered from ray directions worked out without frames.py or replay_flight.py (OpenCV's undistortPoints and plain vectors), so a
wrong convention in the adapter cannot cancel against the same mistake in the test."""
import json
import math
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, TiffImagePlugin

import replay_flight as rf                                                       # first: sets the paths
import attitude
import chain
import geo
import geotiff
import ltc
import score_replay
import uavvisloc
from frames import Camera, rot_x, rot_y, rot_z
from render import apply_sensor, raycast, render_frame
from sites import GauntletSite
from trajectory import Loop, LoopParams
from world import Layer, downsample

SITE, PIXEL_M = "amboy", 0.6
_s = []


def site():
    if not _s:
        _s.append(GauntletSite(SITE))
    return _s[0]


def poses(n, start=5.0, step=17.0):
    loop = Loop(LoopParams(altitude_m=float(site().world_dem.data.max()) + 100.0))
    return [loop.state(start + step * i)[::2] for i in range(n)]


def shoot(c, r_wc, k, dist, size, rng):
    """A picture from a camera given as OpenCV gives it: matrix, distortion, camera axes in the world (columns)."""
    w, h = size
    uv = np.stack(np.meshgrid(np.arange(w, dtype=np.float64), np.arange(h, dtype=np.float64)), -1).reshape(-1, 1, 2)
    crit = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 60, 1e-10)
    xy = cv2.undistortPoints(uv, np.array(k, float), None if dist is None else np.array(dist, float), None, None, None, crit).reshape(h, w, 2)
    d = np.concatenate([xy, np.ones((h, w, 1))], -1) @ np.asarray(r_wc).T
    x, y, _, _ = raycast(site().world_dem, np.asarray(c, float), d.astype(np.float32), step_m=1.0)
    k = np.array(k)
    return apply_sensor(site().world_tex.sample(x, y, border_value=0.0), rf.PinholeK(w, h, k[0, 0], k[1, 1], (w - 1) / 2, (h - 1) / 2), rng)


def looking(axis, up):
    """Camera to world from two directions in the world: the optical axis and what the top of the picture points at."""
    z = np.asarray(axis, float) / np.linalg.norm(axis)
    y = -(np.asarray(up, float) - (np.asarray(up, float) @ z) * z); y /= np.linalg.norm(y)
    return np.column_stack([np.cross(y, z), y, z])


def replay_map():
    s = site()
    return rf.ReplayMap(s.map_tex, s.map_dem, dict(name=SITE, map_info=dict(map_bias_bound_m=2.2, status="certified"), stable=rf.StableGround(SITE).__dict__))


def camera():
    rng, std = np.random.default_rng(1), Camera()
    a, b = std, rf.PinholeK.of(std)
    u, v = np.meshgrid(np.arange(0, 640, 7, dtype=np.float32), np.arange(0, 480, 7, dtype=np.float32))
    p = np.stack([rng.uniform(0, 999, 200), rng.uniform(0, 999, 200), rng.uniform(190, 230, 200)], 1)
    for c, r in poses(5):
        assert (a.rays_world(r, u, v) == b.rays_world(r, u, v)).all() and all((x == y).all() for x, y in zip(a.project(c, r, p), b.project(c, r, p)))
    worst = 0.0
    for _ in range(200):
        cam = rf.PinholeK(960, 640, rng.uniform(500, 900), rng.uniform(500, 900), rng.uniform(400, 560), rng.uniform(260, 380))
        r_wc = looking([*rng.uniform(-0.6, 0.6, 2), -1], [math.cos(a := rng.uniform(0, 7)), math.sin(a), 0])
        c, q = np.array([500, 400, 330.0]), rng.uniform(-60, 60, (50, 3)) + [500, 400, 200]
        want = cv2.projectPoints(q, cv2.Rodrigues(r_wc.T)[0], -r_wc.T @ c, np.array([[cam.fx, 0, cam.cx], [0, cam.fy, cam.cy], [0, 0, 1]]), None)[0].reshape(-1, 2)
        got = cam.project(c, rf.body_from_camera(r_wc), q)
        assert (got[2] > 0).all()
        worst = max(worst, float(np.abs(np.stack(got[:2], 1) - want).max()))
    assert worst < 1e-3, worst
    print(f"  ok B6: frames.Camera's numbers give identical results; 200 cameras against OpenCV: at most {worst:.1e} px")


def fixes(front, img, c, r_wc, off=(11.0, -8.0)):
    f = front.fix(img, np.array([c[0] + off[0], c[1] + off[1], c[2]]), rf.body_from_camera(r_wc))
    return None if not f["fix_source"] else np.array([f["v2_est_x"], f["v2_est_y"]])


def mount(n=6):
    rng, m, std = np.random.default_rng(2), replay_map(), Camera()
    k = [[610.0, 0, 465.0], [0, 590.0, 338.0], [0, 0, 1]]                         # off-centre, fx not fy, 960 x 640
    lens = rf.Undistort(k, None, (960, 640))
    a, b, gaps, bad = rf.FrontEnd(rf.PinholeK.of(std), m), rf.FrontEnd(lens.cam, m), [], {"transposed": [], "mirrored": [], "top turned by 180 deg": []}
    for i, (c, r) in enumerate(poses(n)):
        img = render_frame(site().world_tex, site().world_dem, std, c, r, rng=rng, step_m=1.0)[0]
        want = fixes(a, img, c, rf.camera_from_body(r))
        axis, ang = -r[:, 2], 0.9 * i + 0.4                                      # the gimbal looks where the standard camera looks, turned about that axis
        r_wc = looking(axis, [math.cos(ang), math.sin(ang), 0])
        pic = lens(shoot(c, r_wc, k, None, (960, 640), rng))
        got = fixes(b, pic, c, r_wc)
        if want is None or got is None:
            print(f"  frame {i}: no fix ({'standard' if want is None else 'gimbal'} camera)"); continue
        gaps.append(float(np.hypot(*(want - got))))
        for name, w in (("transposed", r_wc.T), ("mirrored", r_wc @ np.diag([-1.0, 1, 1])), ("top turned by 180 deg", r_wc @ np.diag([-1.0, -1, 1]))):
            g = fixes(b, pic, c, w) if w[2, 2] < -0.3 else None
            bad[name].append(math.inf if g is None else float(np.hypot(*(want - g))))
    print(f"  B7: {len(gaps)} of {n} pairs, gimbal against standard camera: median {1000 * np.median(gaps):.1f} mm, worst {1000 * max(gaps):.1f} mm; wrong conventions, best case: "
          + ", ".join(f"{q} {min(v):.1f} m" for q, v in bad.items()))
    assert len(gaps) >= n - 1 and max(gaps) <= PIXEL_M and all(min(v) > PIXEL_M for v in bad.values())
    print("  ok B7")


def lens(n=4):
    rng, m, std = np.random.default_rng(3), replay_map(), Camera()
    f, size = 2 * std.fx * 0.92, (1280, 960)                                      # a barrel lens sees more than the pinhole of the same focal length
    k, dist = [[f, 0, 645.0], [0, f, 474.0], [0, 0, 1]], [-0.24, 0.07, 0.0008, -0.0006, -0.008]
    l, raw = rf.Undistort(k, dist, size), rf.Undistort(k, None, size)
    a, b, gaps, without = rf.FrontEnd(rf.PinholeK.of(std), m), rf.FrontEnd(l.cam, m), [], []
    for c, r in poses(n):
        r_wc = rf.camera_from_body(r)
        want = fixes(a, render_frame(site().world_tex, site().world_dem, std, c, r, rng=rng, step_m=1.0)[0], c, r_wc)
        pic = shoot(c, r_wc, k, dist, size, rng)
        got, crude = fixes(b, l(pic), c, r_wc), fixes(b, raw(pic), c, r_wc)
        assert want is not None and got is not None
        gaps.append(float(np.hypot(*(want - got)))); without.append(math.inf if crude is None else float(np.hypot(*(want - crude))))
    print(f"  B8: {n} pictures through a distorted lens: median {1000 * np.median(gaps):.1f} mm, worst {1000 * max(gaps):.1f} mm from the ideal camera (without undistortion: median {1000 * np.median(without):.0f}, worst {1000 * max(without):.0f} mm)")
    assert max(gaps) <= PIXEL_M
    # That mark is weak: radial distortion is symmetric about the patch and hardly moves a fix. So also dots, drawn where OpenCV's distorted lens puts known
    # ground points, out to the edge of the picture: after undistortion and averaging they must sit where the ideal camera projects those points.
    c, r_wc = np.array([0, 0, 100.0]), looking([0.05, -0.03, -1], [0.6, 0.8, 0])
    q = np.array([(x, y, 0.0) for x in range(-66, 67, 12) for y in range(-66, 67, 12)])
    uv = cv2.projectPoints(q, cv2.Rodrigues(r_wc.T)[0], -r_wc.T @ c, np.array(k), np.array(dist))[0].reshape(-1, 2)
    gu, gv, _ = l.cam.project(c, rf.body_from_camera(r_wc), q)
    keep = (gu > 12) & (gu < 627) & (gv > 12) & (gv < 467) & (uv > 25).all(1) & (uv[:, 0] < 1254) & (uv[:, 1] < 934)
    yy, xx = np.mgrid[:960, :1280].astype(np.float32); dots = np.zeros((960, 1280), np.float32)
    for a_, b_ in uv[keep]:
        dots += np.exp(-((xx - a_) ** 2 + (yy - b_) ** 2) / (2 * 3.0 ** 2))
    dots = np.round(250 * np.minimum(dots, 1)).astype(np.uint8)

    def off(im):
        out = []
        for a_, b_ in zip(gu[keep], gv[keep]):
            i, j = int(round(b_)), int(round(a_)); w = im[i - 9:i + 10, j - 9:j + 10].astype(float); my, mx = np.mgrid[-9:10, -9:10]
            out.append(math.inf if w.sum() < 100 else math.hypot((w * mx).sum() / w.sum() + j - a_, (w * my).sum() / w.sum() + i - b_))
        return np.array(out)
    good, crude = off(l(dots)), off(raw(dots))
    print(f"  {keep.sum()} dots across the picture: at most {good.max():.3f} px from the ideal camera; without undistortion median {np.median(crude):.1f} px, {np.isinf(crude).sum()} gone")
    assert keep.sum() > 60 and good.max() < 0.2 < np.median(crude)
    print("  ok B8")


def scale(n=8):
    rng, m, std = np.random.default_rng(4), replay_map(), Camera()
    assert abs(rf.scale_for(100.0, std) - 1) < 1e-12 and abs(rf.scale_for(250.0, std) - 2.5) < 1e-12
    e = {1.0: [], 2.0: []}
    for k in e:
        front = rf.FrontEnd(rf.PinholeK.of(std), m.scaled(k), k)
        for c, r in poses(n):
            ground = float(site().world_dem.sample(np.array([c[0]]), np.array([c[1]]))[0])
            c = np.array([500 + 0.8 * (c[0] - 500), 500 + 0.8 * (c[1] - 500), ground + k * (c[2] - ground)])
            c[2] = max(c[2], site().world_dem.data.max() + 5)
            img = render_frame(site().world_tex, site().world_dem, std, c, r, rng=rng, step_m=1.0)[0]
            p = fixes(front, img, c, rf.camera_from_body(r), off=(11.0 * k, -8.0 * k))
            if p is not None:
                e[k].append(float(np.hypot(*(p - c[:2]))))
    print("  B9: " + "; ".join(f"k = {k:g}: {len(v)} of {n} accepted, error median {np.median(v):.2f} m, worst {max(v):.2f} m" for k, v in e.items()))
    assert max(e[2.0]) <= 10 and np.median(e[2.0]) <= 2 * np.median(e[1.0]) and len(e[2.0]) >= n / 2
    print("  ok B9")


def geotif(path, data, left, top, sx, sy):
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    for q, v in ((geotiff.SCALE, (sx, sy, 0.0)), (geotiff.TIEPOINT, (0.0, 0.0, 0.0, left, top, 0.0))):
        tags[q] = v; tags.tagtype[q] = 12
    Image.fromarray(data).save(path, tiffinfo=tags)


def angle(a, b):
    return math.degrees(math.acos(min(1.0, (np.trace(np.asarray(a).T @ b) - 1) / 2)))


def visloc(n=7):
    """A small set in UAV-VisLoc's layout, made of the dev site's pictures: read, converted, replayed."""
    rng, s, tmp = np.random.default_rng(6), site(), Path(tempfile.mkdtemp())
    d = tmp / "99"; (d / "drone").mkdir(parents=True)
    g, res, size = geotiff.LocalGrid(31.2, 120.4), s.res, s.map_tex.data.shape[0]
    half = res / 2                                                               # the site's (0, 0) is a pixel's centre, a tif is given by its corners
    pic = np.flipud(np.round(s.map_tex.data * 255).astype(np.uint8)).copy()
    mark = (411, 903); pic[mark[0] - 1:mark[0] + 2, mark[1] - 1:mark[1] + 2] = 255
    pic[mark[0] - 9:mark[0] - 1, mark[1] - 9:mark[1] + 10] = 0; pic[mark[0] + 2:mark[0] + 10, mark[1] - 9:mark[1] + 10] = 0
    pic[mark[0] - 1:mark[0] + 2, mark[1] - 9:mark[1] - 1] = 0; pic[mark[0] - 1:mark[0] + 2, mark[1] + 2:mark[1] + 10] = 0
    bot_lat, left_lon = g.latlon(0, 0)
    top_lat, right_lon = g.latlon(size * res, size * res)
    geotif(d / "satellite99.tif", pic, float(left_lon), float(top_lat), float(right_lon - left_lon) / size, float(top_lat - bot_lat) / size)
    f, k = 660.0, [[660.0, 0, 479.5], [0, 660.0, 319.5], [0, 0, 1]]
    rows, truth = [], []
    for i in range(n):
        psi, pitch, roll = 20.0 + 53 * i, 2.5 - 0.8 * i, -1.5 + 0.7 * i          # heading from north clockwise
        c = np.array([330.0 + 55 * i, 420.0 + 35 * i, float(s.world_dem.data.max()) + 105.0])
        nose, right = np.array([math.sin(math.radians(psi)), math.cos(math.radians(psi)), 0]), np.array([math.cos(math.radians(psi)), -math.sin(math.radians(psi)), 0])
        # GeoAnchor: the picture's centre lies h tan(Kappa + mount) ahead and h tan(Omega) to the left
        # and the top of the picture points along the vehicle's longitudinal axis, whose azimuth is the heading
        up = math.radians(pitch + 2.0)
        r_wc = looking(nose * math.tan(up) - right * math.tan(math.radians(roll)) - [0, 0, 1], nose * math.cos(up) + [0, 0, math.sin(up)])
        cv2.imwrite(str(d / "drone" / f"99_{i + 1:04d}.JPG"), shoot(c, r_wc, k, None, (960, 640), rng), [cv2.IMWRITE_JPEG_QUALITY, 95])
        lat, lon = g.latlon(c[0] + half, c[1] + half)
        rows.append(dict(num=i + 1, filename=f"99_{i + 1:04d}.JPG", date=f"2018-10-18 13:01:{5 * i:02d}", lat=f"{lat:.9f}", lon=f"{lon:.9f}", height=f"{c[2]:.3f}", Omega=roll, Kappa=pitch, Phi1=psi, Phi2=psi))
        truth.append((c, r_wc))
    rows.insert(3, dict(rows[2], date="2018-10-18 13:01:02"))                    # a stamp that runs backwards
    with open(d / "99.csv", "w", newline="") as fh:
        w = uavvisloc.csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    def terrain(lat, lon):
        x, y = g.xy(lat, lon)
        return s.map_dem.sample(np.atleast_2d(x - half).astype(np.float32), np.atleast_2d(y - half).astype(np.float32)).reshape(np.shape(lat))
    kw = dict(terrain=terrain, map_bound_m=4.0)
    try:
        uavvisloc.load(tmp, "99", dict(focal_px=f), **kw); raise AssertionError("must refuse")
    except SystemExit as e:
        assert "height_datum" in str(e) and "focal_px" not in str(e)
    ask = dict(focal_px=f, dist=None, height_datum="terrain", height_offset_m=0.0, mount_pitch_deg=2.0, top_is_nose=True, date_format="%Y-%m-%d %H:%M:%S", truth_accuracy_m=None)
    uavvisloc.convert(tmp, "99", tmp / "out", assume=ask, **kw)
    fl, m = rf.Flight.load(tmp / "out" / "flight"), rf.ReplayMap.load(tmp / "out" / "map")
    pos = max(float(np.abs(fl.a["true_xyz"][i] - c - [half, half, 0]).max()) for i, (c, _) in enumerate(truth))
    att = max(angle(fl.a["true_r_wc"][i], r) for i, (_, r) in enumerate(truth))
    want = np.array([(mark[1] + 0.5) * res, (size - mark[0] - 0.5) * res])
    q = m.map_tex.data[int((want[1] - 4) / m.map_tex.res):int((want[1] + 4) / m.map_tex.res), int((want[0] - 4) / m.map_tex.res):int((want[0] + 4) / m.map_tex.res)]
    w = np.clip(q - 0.2, 0, None); yy, xx = np.mgrid[:q.shape[0], :q.shape[1]]
    got = (np.array([(w * xx).sum(), (w * yy).sum()]) / w.sum() + [int((want[0] - 4) / m.map_tex.res), int((want[1] - 4) / m.map_tex.res)]) * m.map_tex.res
    assert len(fl) == n and fl.meta["dropped_frames"] == 1 and pos < 0.01 and att < 0.01, (len(fl), pos, att)
    assert np.hypot(*(got - want)) < 0.5 * m.map_tex.res, (got, want)
    corner = uavvisloc.map_corners(tmp, "99")
    Image.fromarray(pic).save(d / "satellite99.tif")                             # without tags: the coordinate table is used
    (tmp / "satellite_coordinates_range.csv").write_text("mapname,LT_lat_map,LT_lon_map,RB_lat_map,RB_lon_map,region\nsatellite99.tif," + ",".join(f"{v:.10f}" for v in corner) + ",x\n")
    assert np.allclose(uavvisloc.map_corners(tmp, "99"), corner, atol=1e-9)
    out, _ = rf.replay(fl, m, k=fl.meta["scale_k"])
    e = [math.hypot(r["v2_est_x"] - r["true_x"], r["v2_est_y"] - r["true_y"]) for r in out if r["fix_source"]]
    print(f"  UAV-VisLoc layout: position {1000 * pos:.2f} mm, attitude {att:.4f} deg, map mark {np.hypot(*(got - want)) / m.map_tex.res:.2f} px; k = {fl.meta['scale_k']:.2f}; "
          f"{len(e)} of {n} pictures give a fix, error median {np.median(e):.1f} m, worst {max(e):.1f} m (S1's attitude error included)")
    assert len(e) >= n - 2 and max(e) < 10
    s_ = score_replay.score(out, fl, m, k=fl.meta["scale_k"])
    t = score_replay.table(s_)
    assert rf.REAL in t and "truth accuracy not stated" in t and s_["verdict"]["A3"] == "not shown"
    print("  ok B10 (UAV-VisLoc)")


def utm_truth(e, n):
    lat, lon = geo.lonlat(e, n, 32)
    return f"{lat:.12f}", f"{lon:.12f}"


def ltc_():
    """A small campaign in Leaving the City's layout: INS at 100 Hz, pictures at 10 Hz, camera turned by 90 deg and tilted under the wing."""
    tmp = Path(tempfile.mkdtemp()); c = tmp / "2022-06-10-10-42-22"; (c / "calibration").mkdir(parents=True); (c / "images").mkdir()
    r_bc = looking([math.tan(math.radians(4)), math.tan(math.radians(-3)), 1.0], [0, 1.0, 0])    # in body axes forward-right-down: top of the picture to the right wing
    T = np.eye(4); T[:3, :3] = r_bc; T[:3, 3] = [0.4, -1.2, 0.3]
    (c / "calibration" / "camera.json").write_text(json.dumps(dict(K=[1500.0, 0, 1023.5, 0, 1500.0, 767.5, 0, 0, 1], dist=[-0.1, 0.05, 0, 0, 0], width=2048, height=1536)))
    (c / "calibration" / "extrinsics.json").write_text(json.dumps(dict(T_bc=T.ravel().tolist(), T_cb=np.linalg.inv(T).ravel().tolist())))
    e0, n0, t0 = 372000.0, 5605000.0, 1654857742000000

    def state(t):                                                                # aerospace angles written out: heading, pitch, roll
        h, p, r = math.radians(70 + 2 * t), math.radians(3 + 0.5 * t), math.radians(-8 + t)
        ch, sh, cp, sp, cr, sr = math.cos(h), math.sin(h), math.cos(p), math.sin(p), math.cos(r), math.sin(r)
        ned = np.array([[ch * cp, ch * sp * sr - sh * cr, ch * sp * cr + sh * sr], [sh * cp, sh * sp * sr + ch * cr, sh * sp * cr - ch * sr], [-sp, cp * sr, cp * cr]])
        return np.array([e0 + 40 * t, n0 + 15 * t, 700.0 + t]), ned
    L = ["timestamp,latitude,longitude,altitude,quat.x,quat.y,quat.z,quat.w,angle.x,angle.y,angle.z,velocity.x,velocity.y,velocity.z,undulation,status.type,position_accuracy.x,position_accuracy.y"]
    for i in range(1001):
        p, r = state(i * 0.01)
        w = math.sqrt(max(0, 1 + np.trace(r))) / 2
        q = [(r[2, 1] - r[1, 2]) / (4 * w), (r[0, 2] - r[2, 0]) / (4 * w), (r[1, 0] - r[0, 1]) / (4 * w), w]
        L.append(f"{t0 + i * 10000}," + ",".join(utm_truth(p[0], p[1])) + f",{p[2] + 47.3}," + ",".join(f"{v:.12f}" for v in q) + ",0,0,0,0,0,0,47.3,0,0.02,0.03")
    (c / "ins.csv").write_text("\n".join(L) + "\n")
    stamps = [t0 + 300000 + 100000 * i + 3700 for i in range(90)]
    (c / "camera.csv").write_text("index,timestamp,exposure\n" + "".join(f"{i},{t},500\n" for i, t in enumerate(stamps)))
    # two map tiles side by side, one marked pixel in the second, and a surface model
    tile = np.full((500, 500), 90, np.uint8); tile2 = tile.copy(); tile2[120, 77] = 255
    for j, im in enumerate((tile, tile2)):
        geotif(tmp / f"rlp_32_{j}.tif", im, 371900.0 + 250 * j, 5605200.0, 0.5, 0.5)
        geotif(tmp / f"dsm_32_{j}.tif", np.full((250, 250), 210.0 + j, np.float32), 371900.0 + 250 * j, 5605200.0, 1.0, 1.0)
    origin = (371910.0, 5604960.0)
    m = ltc.map_from_tiles([tmp / f"rlp_32_{j}.tif" for j in (0, 1)], [tmp / f"dsm_32_{j}.tif" for j in (0, 1)], origin, (480.0, 230.0), 0.5, dict(map_bias_bound_m=4.0, status="measured"), "t", 2021)
    r, cc = np.unravel_index(m.map_tex.data.argmax(), m.map_tex.data.shape)
    got, want = np.array([cc, r]) * 0.5 + origin, np.array([371900.0 + 250 + 77.5 * 0.5, 5605200.0 - 120.5 * 0.5])
    assert np.abs(got - want).max() <= 0.25 + 1e-6, (got, want)
    assert m.map_dem.data[5, 5] == 210 and m.map_dem.data[5, -5] == 211
    try:
        ltc.load(c, {}, m, origin, stamps[0], stamps[-1]); raise AssertionError("must refuse")
    except SystemExit as e:
        assert "altitude" in str(e)
    fl, lens_ = ltc.load(c, dict(altitude="ellipsoid", names="timestamp"), m, origin, stamps[0], stamps[-1])
    pos = att = 0.0
    for i in range(len(fl)):
        t = fl.a["t"][i] + (stamps[0] - t0) * 1e-6
        p, ned = state(t)
        axes = np.array([[0, 1.0, 0], [1, 0, 0], [0, 0, -1]]) @ ned                # body axes in east-north-up
        pos = max(pos, float(np.abs(fl.a["true_xyz"][i] + [*origin, 0] - (p + axes @ T[:3, 3])).max()))
        att = max(att, angle(fl.a["true_r_wc"][i], axes @ r_bc))
    assert len(fl) == 18 and pos < 0.01 and att < 0.01, (len(fl), pos, att)
    assert fl.meta["files"][0] == f"{stamps[0]}.png" and abs(fl.meta["truth"]["accuracy_m"] - math.hypot(0.02, 0.03)) < 1e-6 and lens_.size == (640, 480)
    fl.check()
    print(f"  ok B10 (Leaving the City): {len(fl)} frames at 2 Hz, position {1000 * pos:.2f} mm, attitude {att:.4f} deg, map mark within half a pixel")


def parts():
    t = np.arange(50) * 0.5
    assert (rf.persistent_errors(t, np.random.default_rng(1)) == attitude.persistent_errors(t, np.random.default_rng(1))).all()
    t = np.cumsum(np.random.default_rng(2).uniform(0.3, 9.0, 4000))
    e = np.degrees(np.concatenate([rf.persistent_errors(t[:400], np.random.default_rng(q))[::40] for q in range(300)]))
    assert np.allclose(e.std(0), [0.5, 0.5, 2.0], rtol=0.06), e.std(0)            # the size does not depend on the frame rate
    s = site()
    a, b = rf.coarser(s.map_tex, 1.2).data, downsample(s.map_tex, 1.2).data
    n = min(len(a), len(b)); assert np.abs(a[:n, :n] - b[:n, :n]).max() < 1e-6
    assert rf.coarser(Layer(s.map_tex.data[:300], 0.6), 1.5).data.shape == (120, 667)
    assert score_replay.upper95(0, 597) >= 0.005 > score_replay.upper95(0, 598) and abs(score_replay.upper95(2, 100) - 0.0616) < 2e-4
    which, k = score_replay.patches([(0, 0), (30, 0), (90, 0), (5, 5), (200, 0)], 80.0)
    assert k == 3 and which.tolist() == [0, 0, 1, 0, 2]
    # the same frame through px4/chain.py's front end and through this one
    fe, mine = chain.FrontEnd(s), rf.FrontEnd(rf.PinholeK.of(Camera()), replay_map())
    rng, n = np.random.default_rng(5), 0
    for c, r in poses(6, 3.0, 29.0):
        img = render_frame(s.world_tex, s.world_dem, Camera(), c, r, rng=rng, step_m=1.0)[0]
        ce, re = c + [9.0, -14.0, 1.7], rot_z(0.02) @ r @ rot_x(0.006) @ rot_y(-0.004)
        x, y = fe.fix(img, ce, re), mine.fix(img, ce, rf.body_from_camera(rf.camera_from_body(re)))
        assert all(x[q] == y[q] for q in x), {q: (x[q], y[q]) for q in x if x[q] != y[q]}
        n += x["fix_source"] != ""
    # the filter at k = 1 is the champion's own object; at k = 5 only its two ground steps differ
    i = dict(map_bias_bound_m=2.0, status="certified")
    f1, f5 = rf.make_filter((0, 0), 3.0, i).cfg.as_dict(), rf.make_filter((0, 0), 3.0, i, k=5.0).cfg.as_dict()
    assert {q for q in f1 if f1[q] != f5[q]} == {"confirm_step_m", "conflict_step_m"} and rf.online.FILTER.confirm_step_m == 80
    print(f"  ok: persistent error, map averaging, upper limit, patch count, filter settings; 6 frames ({n} fixes) identical to px4/chain.py's front end")


def scorer():
    """Verdicts, stop rule, and that the truth in the record never reaches the front end or the filter."""
    rng, std, P = np.random.default_rng(8), Camera(), poses(4, 3.0, 0.5)
    n, a = len(P), {}
    a["t"], a["true_xyz"], a["true_r_wc"] = np.arange(n) * 0.5, np.array([c for c, _ in P]), np.stack([rf.camera_from_body(r) for _, r in P])
    a.update(k=np.tile([std.fx, std.fy, std.cx, std.cy], (n, 1)), z_meas=a["true_xyz"][:, 2] + 1.5, r_wc_meas=a["true_r_wc"].copy(), odo_xy=a["true_xyz"][:, :2].copy(), prior_xy=np.full((n, 2), np.nan))
    meta = dict(name="t", dataset="t", images="real", label=rf.REAL, size=[640, 480], frames=n, truth=dict(accuracy_m=1.5, source="t"), licence="", init_xy=(a["true_xyz"][0, :2] + 2).tolist(),
                init_sigma_m=3.0, odometry=dict(model="none"), attitude_error="none")
    img = {i: render_frame(site().world_tex, site().world_dem, std, c, r, rng=rng, step_m=1.0)[0] for i, (c, r) in enumerate(P)}
    fl, m = rf.Flight(meta, a, img=img).check(), replay_map()
    rows, _ = rf.replay(fl, m)
    moved = rf.Flight(meta, dict(a, true_xyz=a["true_xyz"] + 7.0, true_r_wc=a["true_r_wc"] @ rot_z(0.3)), img=img)
    assert all(p[q] == r[q] for p, r in zip(rows, rf.replay(moved, m)[0]) for q in p if q not in ("true_x", "true_y"))
    s = score_replay.score(rows, fl, m)
    assert s["verdict"]["A3"] == "not shown" and s["patches"]["accepted"] == 1 and "below truth" in score_replay.table(s) and rf.REAL in score_replay.table(s)
    wrong = [dict(r, v2_est_x=r["v2_est_x"] + 12, match_x=r["match_x"] + 12) if i == 2 else r for i, r in enumerate(rows)]
    s = score_replay.score(wrong, fl, m)
    assert (s["wrong"], s["wrong_place"], s["patches"]["wrong"], s["verdict"]["A3"], s["verdict"]["A4"]) == (1, 1, 1, "failed", "proved wrong")
    none = [dict(r, v2_reason="search_window_off_map", used=False, pl=40.0) for r in rows]
    s = score_replay.score(none, fl, m); score_replay.table(s)
    assert (s["accepted"], s["verdict"]["A1"], s["verdict"]["A3"], s["patches"]["wrong_upper95"]) == (0, "not shown", "not shown", None)
    bad = [dict(r, est_x=r["true_x"] + 16.0, est_y=r["true_y"], pl=14.0) if i == 1 else r for i, r in enumerate(rows)]
    s = score_replay.score(bad, fl, m)
    assert (s["hazardous"], s["misleading"], s["verdict"]["A1"]) == (1, 1, "failed")
    sure = rf.Flight(dict(meta, init_xy=(a["true_xyz"][0, :2] + [30, 0]).tolist(), init_sigma_m=0.5), a, img={i: np.full((480, 640), 128, np.uint8) for i in range(n)})   # sure of a wrong start, and nothing to see
    assert len(rf.replay(sure, m, stop=True)[0]) == 1 and len(rf.replay(sure, m)[0]) == n
    print("  ok: verdicts met / failed / not shown, hazardous and misleading counts, below-truth note, stop at the first hazardous output; moving the truth changes no output")


if __name__ == "__main__":
    T = dict(camera=camera, parts=parts, scorer=scorer, mount=mount, lens=lens, scale=scale, visloc=visloc, ltc=ltc_)
    for q in sys.argv[1:] or T:
        T[q]()
    print("EXT CHECKS PASSED")
