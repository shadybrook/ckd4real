"""Positions, vectors and attitudes between PX4 / SIH and our maps. Both ways, tested in test_geo.py.

Ours: site x, y in metres, UTM grid (x grid east, y grid north), body FLU, attitude body -> grid ENU.
      x = 0, y = 0 is the CENTRE of the south-west pixel (world.Layer), i.e. half a pixel inside the window's corner.
SIH:  WGS84 latitude / longitude, true north, body FRD, attitude body -> NED.
PX4:  local NED on a SPHERE of radius 6371 km around its origin (src/lib/geo), so its local metres differ from real
      ones by up to 0.3 %. Setpoints must therefore go through px4_local(), not through our metres.

Convergence g: angle from true north to grid north, clockwise. A vector in true ENU becomes rot_z(+g) v in the grid.
"""
import json
import math
from pathlib import Path

import numpy as np

A, F = 6378137.0, 1 / 298.257222101          # GRS80 (NAD83), as in data/fetch_sites.py; WGS84 differs by 0.1 mm
E2 = F * (2 - F)
EP2, K0 = E2 / (1 - E2), 0.9996
R_PX4 = 6371000.0                            # CONSTANTS_RADIUS_OF_EARTH
SITES = Path(__file__).resolve().parents[1] / "data" / "sites"
FLU_FRD = np.diag([1.0, -1.0, -1.0])
ENU_NED = np.array([[0.0, 1, 0], [1, 0, 0], [0, 0, -1]])


def _meridian(phi):
    return A * ((1 - E2 / 4 - 3 * E2 ** 2 / 64 - 5 * E2 ** 3 / 256) * phi - (3 * E2 / 8 + 3 * E2 ** 2 / 32 + 45 * E2 ** 3 / 1024) * math.sin(2 * phi)
                + (15 * E2 ** 2 / 256 + 45 * E2 ** 3 / 1024) * math.sin(4 * phi) - (35 * E2 ** 3 / 3072) * math.sin(6 * phi))


def utm(lat, lon, zone):
    """Easting, northing (Snyder 1987, northern hemisphere)."""
    phi, dl = math.radians(lat), math.radians(lon - (6 * zone - 183))
    n, t, c, a = A / math.sqrt(1 - E2 * math.sin(phi) ** 2), math.tan(phi) ** 2, EP2 * math.cos(phi) ** 2, math.cos(phi) * dl
    e = 500000 + K0 * n * (a + (1 - t + c) * a ** 3 / 6 + (5 - 18 * t + t * t + 72 * c - 58 * EP2) * a ** 5 / 120)
    return e, K0 * (_meridian(phi) + n * math.tan(phi) * (a * a / 2 + (5 - t + 9 * c + 4 * c * c) * a ** 4 / 24
                                                          + (61 - 58 * t + t * t + 600 * c - 330 * EP2) * a ** 6 / 720))


def lonlat(e, n, zone):
    """Inverse of utm() by Newton steps on the forward formula: returns lat, lon."""
    lat, lon = math.degrees(n / K0 / 6367449.0), 6 * zone - 183 + math.degrees((e - 500000) / A)
    for _ in range(8):
        e0, n0 = utm(lat, lon, zone)
        h = 1e-5
        j = np.array([[(utm(lat + h, lon, zone)[i] - utm(lat - h, lon, zone)[i]) / (2 * h),
                       (utm(lat, lon + h, zone)[i] - utm(lat, lon - h, zone)[i]) / (2 * h)] for i in (0, 1)])
        d = np.linalg.solve(j, [e - e0, n - n0])
        lat, lon = lat + float(d[0]), lon + float(d[1])
    return lat, lon


def convergence(lat, lon, zone):
    phi, dl = math.radians(lat), math.radians(lon - (6 * zone - 183))
    return math.atan(math.tan(dl) * math.sin(phi))


class SiteFrame:
    def __init__(self, name):
        m = json.loads((SITES / name / "manifest.json").read_text())
        res, n = float(m["res_m"]), int(m["size_px"])
        family, self.zone = divmod(int(m["epsg"]), 100); assert family in (269, 326) and 1 <= self.zone <= 60, "NAD83 or WGS84 UTM, northern hemisphere"      # until 2026-12-25 only the first: no flight over India
        self.e0, self.n0 = m["top_left_utm"][0] + res / 2, m["top_left_utm"][1] - n * res + res / 2
        self.gamma = convergence(*self.to_latlon(n * res / 2, n * res / 2), self.zone)   # varies by < 0.003 deg over a site
        c, s = math.cos(self.gamma), math.sin(self.gamma)
        self.r = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])                          # true ENU -> grid ENU

    def to_latlon(self, x, y):
        return lonlat(self.e0 + x, self.n0 + y, self.zone)

    def to_xy(self, lat, lon):
        e, n = utm(lat, lon, self.zone)
        return e - self.e0, n - self.n0

    def vec_from_ned(self, v):
        return self.r @ ENU_NED @ np.asarray(v, float)

    def vec_to_ned(self, v):
        return ENU_NED.T @ self.r.T @ np.asarray(v, float)

    def att_from_ned(self, r_ned_frd):
        return self.r @ ENU_NED @ r_ned_frd @ FLU_FRD

    def att_to_ned(self, r_grid_flu):
        return ENU_NED.T @ self.r.T @ r_grid_flu @ FLU_FRD

    def yaw_to_ned(self, yaw_grid):
        """Grid yaw (from east, counter-clockwise) -> PX4 heading (from true north, clockwise), -pi..pi."""
        v = self.vec_to_ned([math.cos(yaw_grid), math.sin(yaw_grid), 0.0])
        return math.atan2(v[1], v[0])


def quat_dcm(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def px4_local(lat, lon, lat0, lon0):
    """PX4's MapProjection::project (azimuthal equidistant on a sphere): north, east."""
    p, p0, dl = math.radians(lat), math.radians(lat0), math.radians(lon - lon0)
    c = math.acos(max(-1.0, min(1.0, math.sin(p0) * math.sin(p) + math.cos(p0) * math.cos(p) * math.cos(dl))))
    k = 1.0 if c < 1e-12 else c / math.sin(c)
    return (k * R_PX4 * (math.cos(p0) * math.sin(p) - math.sin(p0) * math.cos(p) * math.cos(dl)), k * R_PX4 * math.cos(p) * math.sin(dl))


def px4_global(north, east, lat0, lon0):
    """PX4's MapProjection::reproject, inverse of px4_local."""
    x, y, p0 = north / R_PX4, east / R_PX4, math.radians(lat0)
    c = math.hypot(x, y)
    if c < 1e-15:
        return lat0, lon0
    lat = math.asin(math.cos(c) * math.sin(p0) + x * math.sin(c) * math.cos(p0) / c)
    return math.degrees(lat), lon0 + math.degrees(math.atan2(y * math.sin(c), c * math.cos(p0) * math.cos(c) - x * math.sin(p0) * math.sin(c)))
