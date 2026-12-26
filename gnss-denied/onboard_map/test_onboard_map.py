"""Tests of the packed map on one development site. Run: python test_onboard_map.py [--full]   (--full: 1,000 changed bytes and 200 cuts, as mark f asks; else a tenth)"""
import math
import resource
import sys
import tempfile
import time
from pathlib import Path

import pack
import reader
from reader import BadPack, NoMapHere, open_pack
import cv2
import numpy as np

from frames import Camera
from matcher_struct import edge_channels
from navfix import map_fix_both
from render import render_frame
from sites import GauntletSite
from trajectory import Loop, LoopParams

SITE, WIN = "kelso_mixed", 334
cv2.setNumThreads(1)


def refused(path, **k):
    try:
        open_pack(path, **k)
    except BadPack:
        return True
    return False


def no_map(f):
    try:
        f()
    except NoMapHere:
        return True
    return False


def main():
    s, rng, d = GauntletSite(SITE), np.random.default_rng(1), Path(tempfile.mkdtemp())
    H, W = s.map_tex.data.shape
    full = edge_channels(s.map_tex.data * np.float32(255.0), s.res)

    a = pack.pack_site(s, d / "a", codec="png")
    m = open_pack(d / "a", a["id"])
    assert m.map_tex.data.shape == (H, W)
    assert (m.photo(0, H, 0, W) == s.map_tex.data).all()
    for r, c in [(0, 0), (0, W - WIN), (H - WIN, 0), (H - WIN, W - WIN)] + [tuple(rng.integers(0, H - WIN, 2)) for _ in range(12)]:
        assert (m.map_tex.data[r:r + WIN, c:c + WIN] == s.map_tex.data[r:r + WIN, c:c + WIN]).all()
        assert np.abs(m.feat[r:r + WIN, c:c + WIN] - full[r:r + WIN, c:c + WIN]).max() < 1e-4
    print("  ok: a lossless pack gives today's photo bit for bit and today's edge channels, corners and edges of the map included")

    b = pack.pack_site(s, d / "b")
    m = open_pack(d / "b", b["id"])
    x, y = rng.uniform(0, m.map_dem.extent_m, (2, 200, 50))
    e = np.concatenate([np.abs(m.map_dem.sample(x[k:k + 1], y[k:k + 1]) - s.map_dem.sample(x[k:k + 1], y[k:k + 1])).ravel() for k in range(200)])
    assert e.max() < 0.5
    far = np.array([-50.0, 5000.0])
    assert np.abs(m.map_dem.sample(far, far) - s.map_dem.sample(far, far)).max() < 0.5
    print(f"  ok: heights within {np.percentile(e, 95):.2f} m (95 %), {e.max():.2f} m (largest); outside the map as today")

    cam, loop = Camera(), Loop(LoopParams(altitude_m=float(s.world_dem.data.max()) + 100))
    near, lossless = 0, open_pack(d / "a")
    for k, t in enumerate(np.linspace(5, loop.period_s - 5, 6)):
        p, _, r = loop.state(float(t))
        img = render_frame(s.world_tex, s.world_dem, cam, p, r, rng=np.random.default_rng(k), step_m=0.6)[0]
        guess = p + np.array([12.0, -9.0, 1.0])
        one, two = (map_fix_both(img, cam, guess, r, *L, patch_sizes_m=(80.0, 70.0, 60.0))[1] for L in ((s.map_tex, s.map_dem), (lossless.map_tex, lossless.map_dem)))
        assert one["reason"] == two["reason"]
        if one["est_xy"] and one["ncc_margin"] > 0.15:
            near += 1
            assert math.dist(one["est_xy"], two["est_xy"]) < 0.3
    assert near
    print(f"  ok: the unchanged navfix.py works on the reader and finds the same place ({near} clear matches of 6 pictures)")

    raw, n = (d / "b").read_bytes(), 1000 if "--full" in sys.argv else 100
    for k in range(n):
        z, i = bytearray(raw), int(rng.integers(len(raw)))
        z[i] ^= int(rng.integers(1, 256))
        (d / "c").write_bytes(z)
        assert refused(d / "c"), i
    for k in range(n // 5):
        (d / "c").write_bytes(raw[:int(rng.integers(len(raw)))])
        assert refused(d / "c")
    (d / "c").write_bytes(raw + b"x")
    assert refused(d / "c") and refused(d / "b", expected_id=a["id"]) and not refused(d / "b", expected_id=b["id"])
    print(f"  ok: refused: {n} changed bytes, {n // 5} cuts, one byte too many, the wrong map")

    (d / "c").write_bytes(raw)
    m = open_pack(d / "c")
    off, la, lb, _ = m.index[3 * m.nx + 3]
    with open(d / "c", "r+b") as f:                                              # the card goes bad after the check at the start
        f.seek(m.data0 + off + la // 2)
        f.write(bytes([raw[m.data0 + off + la // 2] ^ 1]))
    T, ok = m.T, open_pack(d / "b")
    hit = miss = 0
    for _ in range(300):
        r, c = rng.integers(0, H - WIN, 2)
        g = reader.channel_margin(s.res)
        touches = r - g < 4 * T and r + WIN + g > 3 * T and c - g < 4 * T and c + WIN + g > 3 * T
        m.cache.clear()
        m.used = 0
        assert no_map(lambda: m.map_tex.data[r:r + WIN, c:c + WIN]) == touches
        hit, miss = hit + touches, miss + (not touches)
        if not touches:
            assert (m.map_tex.data[r:r + WIN, c:c + WIN] == ok.map_tex.data[r:r + WIN, c:c + WIN]).all()
    p = np.array([[3.5 * T * s.res]])
    assert no_map(lambda: m.map_dem.sample(p, p)) and hit and miss
    print(f"  ok: a tile that goes bad in the air: {hit} windows refused, {miss} others unchanged")

    fe = reader.pack_front_end(m)
    level, over = np.eye(3), np.array([p[0, 0], p[0, 0], float(s.world_dem.data.max()) + 100])
    f = fe.fix(np.zeros((cam.height, cam.width), np.uint8), over, level)
    assert f["v2_est_x"] is None and f["fix_source"] == "" and f["v2_reason"]
    print(f"  ok: the front end of px4/chain.py over the bad tile: no position ({f['v2_reason']})")

    plan = dict(waypoints_m=[[300, 300], [700, 300]], height_m=100, drift_m=20, tilt_deg=20)
    c = pack.pack_site(s, d / "p", plan)
    m = open_pack(d / "p")
    reach = plan["drift_m"] + plan["height_m"] * math.tan(math.radians(20))
    for _ in range(300):
        q, an = np.array([rng.uniform(300, 700), 300.0]), rng.uniform(0, 2 * math.pi)
        q = q + reach * rng.uniform(0, 1) * np.array([math.cos(an), math.sin(an)])
        j, i = (int(round(v / s.res)) for v in q)
        r0, c0 = i - WIN // 2, j - WIN // 2
        if min(r0, c0) >= 0 and max(r0, c0) + WIN <= H:
            m.map_tex.data[r0:r0 + WIN, c0:c0 + WIN]
    assert c["tiles"] < b["tiles"] and no_map(lambda: m.map_tex.data[H - WIN:H, 0:WIN])
    print(f"  ok: cut to a plan: {c['tiles']} of {b['tiles']} tiles, every window within reach is there, outside is 'no map'")

    m, t = open_pack(d / "b", mem_limit=1 << 20), []
    for _ in range(100):
        r, c = rng.integers(0, H - WIN, 2)
        t0 = time.perf_counter()
        m.map_tex.data[r:r + WIN, c:c + WIN]
        t.append(time.perf_counter() - t0)
        assert m.used <= m.mem_limit
    print(f"  ok: memory for decoded tiles never above 1 MB; window {1e3 * np.median(t):.1f} ms; whole process {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB (site and simulator included)")
    print("ONBOARD MAP TESTS PASSED")


if __name__ == "__main__":
    main()
