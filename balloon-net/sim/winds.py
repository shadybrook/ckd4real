"""Real GFS wind fields for the India region, fetched from the Open-Meteo
historical-forecast API (archived GFS 0.25 deg runs, pressure levels).

Why Open-Meteo: it serves GFS pressure-level fields as JSON, so the model needs
only numpy (no GRIB/cfgrib/eccodes stack). For ERA5 instead, swap BASE_URL for
https://archive-api.open-meteo.com/v1/archive with models=era5 (fewer levels),
or load CDS GRIB yourself and fill the same array layout.

Array layout cached to data/gfs/<tag>.npz:
  times  (T,)            unix seconds, hourly
  lats   (NY,), lons (NX,)
  levels (L,)            hPa
  f      (T, NY, NX, L, 4) float32: u [m/s], v [m/s], geopotential height [m], T [K]

Usage:
  python3 sim/winds.py fetch 2025-01-01 2025-01-28 jan2025
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data", "gfs")
BASE_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"

LEVELS = [850, 700, 500, 300, 250, 200, 150, 100, 70, 50]  # ~1.5 .. 20.6 km
LATS = np.arange(5.0, 37.6, 2.5)   # 14 rows
LONS = np.arange(60.0, 100.1, 2.5)  # 17 cols
CHUNK = 10                         # locations per request (rate limit friendly)


def _vars():
    out = []
    for p in LEVELS:
        out += [f"wind_speed_{p}hPa", f"wind_direction_{p}hPa",
                f"geopotential_height_{p}hPa", f"temperature_{p}hPa"]
    return out


def fetch(start: str, end: str, tag: str) -> str:
    os.makedirs(DATA, exist_ok=True)
    pts = [(la, lo) for la in LATS for lo in LONS]
    vars_ = _vars()
    raw = []
    for i in range(0, len(pts), CHUNK):
        chunk = pts[i:i + CHUNK]
        q = {
            "latitude": ",".join(f"{p[0]:.2f}" for p in chunk),
            "longitude": ",".join(f"{p[1]:.2f}" for p in chunk),
            "hourly": ",".join(vars_),
            "models": "gfs_seamless",
            "start_date": start, "end_date": end,
            "wind_speed_unit": "ms", "timezone": "GMT",
        }
        url = BASE_URL + "?" + urllib.parse.urlencode(q)
        for attempt in range(6):
            try:
                with urllib.request.urlopen(url, timeout=120) as r:
                    d = json.load(r)
                break
            except Exception as e:  # rate limit or transient
                wait = 30 * (attempt + 1)
                print(f"  chunk {i}: {e}; retry in {wait}s", flush=True)
                time.sleep(wait)
        else:
            raise RuntimeError("fetch failed")
        if isinstance(d, dict):
            d = [d]
        raw += d
        print(f"  fetched {i + len(chunk)}/{len(pts)}", flush=True)
        time.sleep(8)

    times = raw[0]["hourly"]["time"]
    T = len(times)
    f = np.full((T, len(LATS), len(LONS), len(LEVELS), 4), np.nan, np.float32)
    for k, d in enumerate(raw):
        iy, ix = divmod(k, len(LONS))
        h = d["hourly"]
        for li, p in enumerate(LEVELS):
            spd = np.array(h[f"wind_speed_{p}hPa"], float)
            dirn = np.radians(np.array(h[f"wind_direction_{p}hPa"], float))
            # meteorological direction = where wind comes FROM
            f[:, iy, ix, li, 0] = -spd * np.sin(dirn)
            f[:, iy, ix, li, 1] = -spd * np.cos(dirn)
            f[:, iy, ix, li, 2] = np.array(h[f"geopotential_height_{p}hPa"], float)
            f[:, iy, ix, li, 3] = np.array(h[f"temperature_{p}hPa"], float) + 273.15
    # fill rare gaps by time interpolation / nearest
    for idx in np.argwhere(np.isnan(f).any(axis=0)):
        iy, ix, li, c = idx
        s = f[:, iy, ix, li, c]
        ok = ~np.isnan(s)
        if ok.any():
            f[:, iy, ix, li, c] = np.interp(np.arange(T), np.flatnonzero(ok), s[ok])
    tsec = np.array([time.mktime(time.strptime(t, "%Y-%m-%dT%H:%M")) - time.timezone
                     for t in times], float)
    path = os.path.join(DATA, f"{tag}.npz")
    np.savez_compressed(path, times=tsec, lats=LATS, lons=LONS,
                        levels=np.array(LEVELS, float), f=f)
    print("saved", path)
    return path


class WindField:
    """Bilinear in lat/lon, linear in time, linear in height between levels."""

    def __init__(self, tag: str):
        d = np.load(os.path.join(DATA, f"{tag}.npz"))
        self.tag = tag
        self.times = d["times"]
        self.lats = d["lats"]
        self.lons = d["lons"]
        self.levels = d["levels"]
        self.f = d["f"].astype(np.float64)
        self.t0 = float(self.times[0])
        self.dt = float(self.times[1] - self.times[0])
        self.dlat = float(self.lats[1] - self.lats[0])
        self.dlon = float(self.lons[1] - self.lons[0])
        self.t_end = float(self.times[-1])

    def inside(self, lat, lon):
        return (self.lats[0] <= lat <= self.lats[-1]) and (self.lons[0] <= lon <= self.lons[-1])

    def column(self, t, lat, lon):
        """Return (L,4) column [u, v, z, T] at a point."""
        ft = (t - self.t0) / self.dt
        it = min(max(int(ft), 0), len(self.times) - 2)
        wt = min(max(ft - it, 0.0), 1.0)
        fy = (lat - self.lats[0]) / self.dlat
        iy = min(max(int(fy), 0), len(self.lats) - 2)
        wy = min(max(fy - iy, 0.0), 1.0)
        fx = (lon - self.lons[0]) / self.dlon
        ix = min(max(int(fx), 0), len(self.lons) - 2)
        wx = min(max(fx - ix, 0.0), 1.0)
        c = self.f[it:it + 2, iy:iy + 2, ix:ix + 2]           # (2,2,2,L,4)
        c = c[0] * (1 - wt) + c[1] * wt
        c = c[0] * (1 - wy) + c[1] * wy
        return c[0] * (1 - wx) + c[1] * wx

    def at(self, t, lat, lon, z):
        """u, v [m/s], p [Pa], T_air [K] at height z [m]."""
        col = self.column(t, lat, lon)
        zs = col[:, 2]
        if z <= zs[0]:
            # below 850 hPa: hydrostatic extrapolation with the 850 hPa temperature
            Tl = col[0, 3] + 0.0065 * (zs[0] - z)
            p = self.levels[0] * 100 * math.exp(-(z - zs[0]) * 9.80665 / (287.05 * 0.5 * (Tl + col[0, 3])))
            return col[0, 0], col[0, 1], p, Tl
        if z >= zs[-1]:
            Tt = col[-1, 3] + 0.001 * (z - zs[-1])  # weak stratospheric warming
            p = self.levels[-1] * 100 * math.exp(-(z - zs[-1]) * 9.80665 / (287.05 * 0.5 * (Tt + col[-1, 3])))
            return col[-1, 0], col[-1, 1], p, Tt
        k = int(np.searchsorted(zs, z)) - 1
        w = (z - zs[k]) / (zs[k + 1] - zs[k])
        u = col[k, 0] + w * (col[k + 1, 0] - col[k, 0])
        v = col[k, 1] + w * (col[k + 1, 1] - col[k, 1])
        Ta = col[k, 3] + w * (col[k + 1, 3] - col[k, 3])
        lp = math.log(self.levels[k]) + w * (math.log(self.levels[k + 1]) - math.log(self.levels[k]))
        return u, v, math.exp(lp) * 100, Ta


class ForecastField(WindField):
    """What the balloon's steering logic *believes*: the analysis plus a
    synthetic forecast error. GFS has no archived pressure-level forecasts at
    lead time on Open-Meteo, so the error is modelled, not measured:

      * per-component standard deviation `sigma` [m/s] (default 3.5 m/s, about
        5 m/s vector RMSE: typical of tropical 200-250 hPa winds at 12-24 h lead)
      * spatial correlation ~0.6 at 275 km (one 1-2-1 filter pass on the 2.5 deg grid)
      * vertical correlation over ~2 adjacent levels
      * time correlation: AR(1) on 6-hourly knots, rho = 0.6, linear in between
    Height and temperature are left exact (they only set pressure).
    """

    def __init__(self, base: WindField, sigma: float = 3.5, seed: int = 1):
        self.__dict__.update({k: v for k, v in base.__dict__.items() if k != "f"})
        self.f = base.f.copy()
        rng = np.random.default_rng(seed)
        T, NY, NX, L, _ = self.f.shape
        step = max(1, int(round(6 * 3600 / self.dt)))
        knots = np.arange(0, T + step, step)
        err = np.zeros((len(knots), NY, NX, L, 2))
        prev = None
        for k in range(len(knots)):
            e = rng.standard_normal((NY, NX, L, 2))
            for ax in (0, 1, 2):
                e = 0.25 * np.roll(e, 1, ax) + 0.5 * e + 0.25 * np.roll(e, -1, ax)
            e /= e.std()
            prev = e if prev is None else 0.6 * prev + 0.8 * e
            err[k] = prev
        hours = np.arange(T)
        kf = hours / step
        k0 = np.minimum(kf.astype(int), len(knots) - 2)
        w = (kf - k0)[:, None, None, None, None]
        e = (1 - w) * err[k0] + w * err[k0 + 1]
        self.f[..., 0:2] += e * (sigma / e.std())
        self.sigma = sigma


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "fetch":
        fetch(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        print(__doc__)
