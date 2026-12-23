"""Georeferenced pictures and terrain, and the local grids they are put on. OpenCV reads the pixels, Pillow the tags: both are in requirements.lock, no GDAL.

What this does NOT read: a projection other than the one the caller names (it is not checked), rotated grids, JPEG 2000 georeferencing.
"""
import math

import cv2
import numpy as np
from PIL import Image

import replay_flight as rf                                                       # first: sets the paths
import geo
from world import Layer

cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)                # OpenCV warns about every GeoTIFF tag
Image.MAX_IMAGE_PIXELS = None                                                    # only headers are read with Pillow
SCALE, TIEPOINT = 33550, 33922                                                   # GeoTIFF ModelPixelScale, ModelTiepoint


def corners(path):
    """(left, top, pixel width, pixel height) in the file's own units, left and top being the OUTER corner of the first pixel. None without tags."""
    with Image.open(path) as im:
        t = im.tag_v2 if hasattr(im, "tag_v2") else {}
        if SCALE not in t or TIEPOINT not in t:
            return None
        (sx, sy, _), (i, j, _, x, y, _) = t[SCALE][:3], t[TIEPOINT][:6]
        return x - i * sx, y + j * sy, sx, sy


class LocalGrid:
    """Metres east and north of (lat0, lon0) along the meridian and the parallel there. Grid north is true north everywhere, so no heading needs a
    correction. Lengths east-west are off by tan(lat) x (distance north / earth radius): 0.03 % at 3.6 km and 31 deg, for map and truth alike."""

    def __init__(self, lat0, lon0):
        s = 1 - geo.E2 * math.sin(math.radians(lat0)) ** 2
        self.lat0, self.lon0 = lat0, lon0
        self.north = math.radians(1) * geo.A * (1 - geo.E2) / s ** 1.5
        self.east = math.radians(1) * geo.A / math.sqrt(s) * math.cos(math.radians(lat0))

    def xy(self, lat, lon):
        return (np.asarray(lon, float) - self.lon0) * self.east, (np.asarray(lat, float) - self.lat0) * self.north

    def latlon(self, x, y):
        return self.lat0 + np.asarray(y, float) / self.north, self.lon0 + np.asarray(x, float) / self.east


def to_layer(data, left, top, sx, sy, res, shape=None):
    """A north-up raster (row 0 = north; left, top = outer corner, metres in the local grid; sx, sy = pixel size, metres) on a Layer grid of `res`,
    whose origin (0, 0) is the grid's own. Averaged first when it gets coarser. shape: rows, columns of the layer (default: up to the raster's edge)."""
    h, w = data.shape[:2]
    nw, nh = max(1, round(w * min(1.0, sx / res))), max(1, round(h * min(1.0, sy / res)))
    small = data if (nw, nh) == (w, h) else cv2.resize(data, (nw, nh), interpolation=cv2.INTER_AREA)   # also keeps cv2.remap under its 32767 pixel limit
    sx, sy = sx * w / nw, sy * h / nh
    rows, cols = shape or (int((top) / res) + 1, int((left + sx * nw) / res) + 1)
    x, y = np.arange(cols) * res, np.arange(rows) * res
    mx, my = np.meshgrid(((x - left) / sx - 0.5).astype(np.float32), ((top - y) / sy - 0.5).astype(np.float32))
    return Layer(cv2.remap(small.astype(np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), res)


def read(path, grey=True):
    im = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE if grey else cv2.IMREAD_UNCHANGED)
    if im is None:
        raise RuntimeError(f"{path}: OpenCV cannot read it (for more than 2^30 pixels set OPENCV_IO_MAX_IMAGE_PIXELS)")
    return im
