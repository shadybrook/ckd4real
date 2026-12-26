"""Read a packed flight map (pack.py) and hand it to the matchers in the form they already use.

File: magic | u32 header length | header (JSON) | index, one record per tile | tile data | SHA-256 over all of it.
  - open_pack() reads the whole file once and refuses it if one byte is off. Give it expected_id (the file number printed by
    pack.py, kept with the flight plan) and it also refuses a different, intact file.
  - In flight every tile is checked again when it is read. A tile that is bad, or was never packed, raises NoMapHere.
    NoMapHere is a ValueError, which px4/chain.py already turns into "no match" while it prepares a window; PackFrontEnd below
    also covers the calls outside that place. The result is "no position", never a guess.
  - Decoded tiles are kept up to mem_limit bytes, the oldest go first.
Rows run south to north, x = col * res, y = row * res, as world.Layer.
"""
import hashlib
import json
import struct
import sys
import zlib
from collections import OrderedDict
from pathlib import Path

import cv2
import numpy as np

S0 = Path(__file__).resolve().parents[1] / "sim" / "s0"
for _p in (S0, S0.parents[1] / "px4", S0.parents[1] / "data"):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))

MAGIC, INDEX = b"OBMAP1\n\0", struct.Struct("<QII8s")                            # offset of the tile, bytes of photo, bytes of heights, first 8 bytes of the tile's SHA-256
MEM_LIMIT = 4 << 20


class BadPack(Exception):
    """The file is changed, cut or not the expected one. Do not fly with it."""


class NoMapHere(ValueError):
    """This part of the map is damaged or was not packed."""


def channel_margin(res):
    """Pixels around a window that edge_channels() looks at: 4 sigma of each of its three blurs, the gradient, rounding."""
    return int(np.ceil(4 * 0.6 / res) + np.ceil(4 * 6.0 / res) + np.ceil(4 * 0.9 / res)) + 6


def tile_hash(key, photo, heights):
    return hashlib.sha256(struct.pack("<ii", *key) + photo + heights).digest()[:8]


class PackedMap:
    def __init__(self, path, expected_id=None, mem_limit=MEM_LIMIT):
        self.f = open(path, "rb")
        self.id = self._check(expected_id)
        self.f.seek(len(MAGIC))
        n = struct.unpack("<I", self.f.read(4))[0]
        h = self.h = json.loads(self.f.read(n))
        self.shape, self.res, self.T = tuple(h["shape"]), float(h["res_m"]), h["tile_px"]
        self.ny, self.nx = (-(-s // self.T) for s in self.shape)
        self.index = [INDEX.unpack(self.f.read(INDEX.size)) for _ in range(self.ny * self.nx)]
        self.data0 = self.f.tell()
        self.scale = h["stored_res_m"] / self.res                               # stored pixel j lies at output pixel j * scale
        self.mem_limit, self.used, self.cache = mem_limit, 0, OrderedDict()
        self.map_tex, self.map_dem = _Tex(self), _Dem(self)
        self.feat, self.name, self.bound_m = _Feat(self), h["site"], h["check"]["bound_m"]
        self.ground = _ground(h)

    def _check(self, expected_id):
        self.f.seek(0, 2)
        left = self.f.tell() - 32
        self.f.seek(0)
        s = hashlib.sha256()
        if left < len(MAGIC) + 4:
            raise BadPack("too short")
        while left:
            b = self.f.read(min(left, 1 << 16))
            if not b:
                raise BadPack("file ended early")
            s.update(b)
            left -= len(b)
        if self.f.read(32) != s.digest():
            raise BadPack("checksum does not match: changed or cut")
        self.f.seek(0)
        if self.f.read(len(MAGIC)) != MAGIC:
            raise BadPack("not a map file")
        if expected_id is not None and not s.hexdigest().startswith(expected_id.lower()):
            raise BadPack("an intact map, but not the one for this flight")
        return s.hexdigest()

    # ---- tiles
    def tile(self, i, j):
        """(photo uint8 on the stored grid, heights int32 in units on the coarse grid) of tile row i, column j."""
        if (i, j) in self.cache:
            self.cache.move_to_end((i, j))
            return self.cache[i, j]
        off, a, b, want = self.index[i * self.nx + j]
        if a == 0:
            raise NoMapHere(f"tile {i},{j} not packed")
        try:
            self.f.seek(self.data0 + off)
            raw = self.f.read(a + b)
        except OSError as e:
            raise NoMapHere(f"tile {i},{j}: {e}") from e
        if len(raw) != a + b or tile_hash((i, j), raw[:a], raw[a:]) != want:
            raise NoMapHere(f"tile {i},{j} damaged")
        t = decode_photo(raw[:a], self.h), decode_heights(raw[a:], self.T // self.h["dem"]["step_px"] + 1)
        self.used += t[0].nbytes + t[1].nbytes
        self.cache[i, j] = t
        while self.used > self.mem_limit and len(self.cache) > 1:
            _, old = self.cache.popitem(last=False)
            self.used -= old[0].nbytes + old[1].nbytes
        return t

    def _span(self, r0, r1, c0, c1):
        return range(r0 // self.T, (r1 - 1) // self.T + 1), range(c0 // self.T, (c1 - 1) // self.T + 1)

    def have(self, r0, r1, c0, c1):
        """Every tile under this window can be read; else NoMapHere."""
        for i in self._span(r0, r1, c0, c1)[0]:
            for j in self._span(r0, r1, c0, c1)[1]:
                self.tile(i, j)

    def photo(self, r0, r1, c0, c1):
        """Window of the photo, float32 0..1 on the output grid."""
        k, (H, W) = self.scale, self.shape
        if k == 1.0:
            out = np.empty((r1 - r0, c1 - c0), np.float32)
            for i in self._span(r0, r1, c0, c1)[0]:
                for j in self._span(r0, r1, c0, c1)[1]:
                    y, x = i * self.T, j * self.T
                    a, b, u, v = max(r0, y), min(r1, y + self.T), max(c0, x), min(c1, x + self.T)
                    out[a - r0:b - r0, u - c0:v - c0] = self.tile(i, j)[0][a - y:b - y, u - x:v - x]
        else:                                                                    # coarser photo: put the stored pixels together, then interpolate
            first = lambda t: int(np.ceil(t * self.T / k - 1e-9))
            hs, ws = stored_shape(self.shape, k)
            R0, R1, C0, C1 = max(0, int(r0 / k) - 2), min(hs, int(r1 / k) + 4), max(0, int(c0 / k) - 2), min(ws, int(c1 / k) + 4)
            m = np.empty((R1 - R0, C1 - C0), np.float32)
            rows = [i for i in range(self.ny) if first(i) < R1 and min(first(i + 1), hs) > R0]
            cols = [j for j in range(self.nx) if first(j) < C1 and min(first(j + 1), ws) > C0]
            for i in rows:
                for j in cols:
                    y, x = first(i), first(j)
                    t = self.tile(i, j)[0]
                    a, b, u, v = max(R0, y), min(R1, y + t.shape[0]), max(C0, x), min(C1, x + t.shape[1])
                    m[a - R0:b - R0, u - C0:v - C0] = t[a - y:b - y, u - x:v - x]
            gx, gy = np.meshgrid((np.arange(c0, c1) / k - C0).astype(np.float32), (np.arange(r0, r1) / k - R0).astype(np.float32))
            out = np.clip(cv2.remap(m, gx, gy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), 0, 255)
        out /= 255.0
        return out

    def heights(self, x, y):
        """Heights at pixel coordinates (float arrays), bilinear on the coarse grid."""
        d, T, (H, W) = self.h["dem"], self.T, self.shape
        x, y = np.clip(x, 0, W - 1), np.clip(y, 0, H - 1)
        s, out, g = d["step_px"], np.empty(x.shape, np.float32), T // d["step_px"]
        i0, i1, j0, j1 = int(y.min()) // T, int(y.max()) // T, int(x.min()) // T, int(x.max()) // T
        m = np.empty(((i1 - i0 + 1) * g + 1, (j1 - j0 + 1) * g + 1), np.float32)
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                m[(i - i0) * g:(i - i0 + 1) * g + 1, (j - j0) * g:(j - j0 + 1) * g + 1] = self.tile(i, j)[1] * d["unit_m"] + d["base_m"]
        flat = lambda v, o: ((v - o * T) / s).astype(np.float32).reshape(1, -1) if x.ndim != 2 else ((v - o * T) / s).astype(np.float32)
        out = cv2.remap(m, flat(x, j0), flat(y, i0), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return out.reshape(x.shape)


def stored_shape(shape, k):
    return tuple(int((s - 1) / k + 1e-9) + 1 for s in shape)


def decode_photo(b, h):
    im = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_GRAYSCALE)
    if im is None:
        raise NoMapHere("tile cannot be decoded")
    return (im.astype(np.uint16) * 255 // (h["levels"] - 1)).astype(np.uint8) if h["levels"] else im


def decode_heights(b, n):
    d = np.frombuffer(zlib.decompress(b), np.uint8).reshape(2, n * n)            # low bytes, then high bytes, of the differences
    return np.cumsum(np.cumsum((d[0] | d[1].astype(np.uint16) << 8).view(np.int16).reshape(n, n).astype(np.int32), axis=0), axis=1)


class _Window:
    """Stands where Layer.data stands: only [r0:r1, c0:c1] is ever asked of it."""

    def __init__(self, m):
        self.m, self.shape, self.ndim = m, m.shape, 2

    def _box(self, k):
        (r0, r1, a), (c0, c1, b) = (s.indices(n) for s, n in zip(k[:2], self.shape))
        assert a == b == 1 and r1 > r0 and c1 > c0
        return r0, r1, c0, c1


class _TexData(_Window):
    def __getitem__(self, k):
        r0, r1, c0, c1 = self._box(k)
        g, (H, W) = channel_margin(self.m.res), self.shape                       # the edge matcher will want this border next: refuse now, where the caller expects it
        self.m.have(max(0, r0 - g), min(H, r1 + g), max(0, c0 - g), min(W, c1 + g))
        return self.m.photo(r0, r1, c0, c1)


class _DemData(_Window):
    def __getitem__(self, k):
        r0, r1, c0, c1 = self._box(k)
        gx, gy = np.meshgrid(np.arange(c0, c1, dtype=np.float32), np.arange(r0, r1, dtype=np.float32))
        return self.m.heights(gx, gy)

    def min(self):
        return self.m.h["dem"]["min_m"]

    def max(self):
        return self.m.h["dem"]["max_m"]


class _Tex:
    def __init__(self, m):
        self.data, self.res, self.extent_m = _TexData(m), m.res, (m.shape[0] - 1) * m.res


class _Top:
    """For render.raycast: 'nowhere near here is the ground higher than this'. It only uses that to skip steps, so the highest point of the
    whole map is always a true answer, and the table of the whole map that raycast would otherwise build is not needed."""

    def __init__(self, shape, top):
        self.shape, self.top = shape, top

    def __getitem__(self, k):
        return np.full(np.shape(k[0]), self.top)


class _Dem:
    def __init__(self, m):
        from render import BLOCK
        self.data, self.res, self.extent_m = _DemData(m), m.res, (m.shape[0] - 1) * m.res
        self._high = (BLOCK + 3, self.data, _Top(m.shape, m.h["dem"]["max_m"]))   # render._dilated_max's own cache, for its default step of one pixel

    def sample(self, x, y, border_value=None):
        x, y = np.asarray(x, np.float32), np.asarray(y, np.float32)
        return self.data.m.heights(x / self.res, y / self.res)


class _Feat(_Window):
    """matcher_struct.edge_channels(whole photo)[r0:r1, c0:c1], worked out from the window and its border alone."""

    def __getitem__(self, k):
        r0, r1, c0, c1 = self._box(k)
        g, (H, W), m = channel_margin(self.m.res), self.shape, self.m
        R0, R1, C0, C1 = max(0, r0 - g), min(H, r1 + g), max(0, c0 - g), min(W, c1 + g)
        e = edges(m.photo(R0, R1, C0, C1) * np.float32(255.0), m.res, m.h["edge_mean"])
        return e[r0 - R0:r1 - R0, c0 - C0:c1 - C0]


def edges(img, res, mean):
    """matcher_struct.edge_channels(), line by line, but the mean edge strength is that of the whole map (from the header),
    not of this window. test_onboard_map.py holds it equal to the original."""
    from matcher_struct import CHANNELS
    g = cv2.GaussianBlur(img, (0, 0), 0.6 / res)
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    mag = np.sqrt(gx * gx + gy * gy)
    w = np.minimum(mag / (cv2.GaussianBlur(mag, (0, 0), 6.0 / res) + 0.05 * mean + 1e-6), 3.0)
    pos = (np.arctan2(gy, gx) % np.pi) / np.pi * CHANNELS
    out = np.empty(img.shape + (CHANNELS,), np.float32)
    for c in range(CHANNELS):
        d = np.abs(pos - c)
        d = np.minimum(d, CHANNELS - d)
        out[..., c] = cv2.GaussianBlur(w * np.maximum(0.0, 1.0 - d), (0, 0), 0.9 / res)
    return out - out.mean(axis=2, keepdims=True)


def _ground(h):
    """frontend.StableGround from the header. Without two older photos every tile is 'not known', and the second way stays shut."""
    from frontend import StableGround
    g, c = StableGround.__new__(StableGround), h["check"]
    g.res, g.n, g.tile, g.grid, g.ok = float(h["res_m"]), h["shape"][0], c["tile_px"], c["grid"], c["ok"]
    return g


def open_pack(path, expected_id=None, mem_limit=MEM_LIMIT):
    return PackedMap(path, expected_id, mem_limit)


def pack_front_end(m):
    """px4/chain.FrontEnd on a packed map. A bad tile, wherever it is touched, gives the same answer as 'no match'."""
    import attitude
    import chain

    class PackFrontEnd(chain.FrontEnd):
        def __init__(self, m):
            self.s, self.cam, self.ground, self.feat = m, chain.Pinhole(), m.ground, m.feat

        def fix(self, img, c_est, r_est):
            try:
                return super().fix(img, c_est, r_est)
            except NoMapHere:
                self.last = ("no_map_here", c_est, r_est)
                f = dict(v2_reason="no_map_here", v2_est_x=None, v2_est_y=None, fix_source="",
                         **{f"v2_{k}": None for k in ("raw_std", "ncc_best", "ncc_second", "ncc_margin", "agree_m")})
                f.update(zip(attitude.FIELDS, attitude.sensitivity(r_est, float(c_est[2]) - self.s.map_dem.data.min()).ravel().tolist()))
                return f
    return PackFrontEnd(m)
