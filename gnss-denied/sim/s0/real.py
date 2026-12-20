"""Kelso Dunes real data, presented with the same interface as world.Desert.

Local frame: x east, y north in metres, origin at the centre of the south-west
pixel. A local (x, y) maps to UTM 11N as
    E = top_left_E + 0.3 + x,   N = top_left_N - 0.6 * n_px + 0.3 + y
(PixelIsArea: the GeoTIFF corner is the outer edge of pixel (0, 0)).
The PNGs run north to south, so rows are flipped on load to match the sim's
south-to-north rows.

What differs between world and map here is real: a different NAIP year, sun,
season and dune positions. The only elevation source is 3DEP ~10 m, so the
world DEM is that product as delivered, and the onboard DEM is a degraded copy
(smoothed, noisy, biased) so terrain knowledge is not perfect either.
"""

import json
import math
from pathlib import Path

import cv2
import numpy as np

from world import Layer, spectral_noise

DATA = Path(__file__).resolve().parents[2] / "data" / "kelso"


class KelsoSite:
    def __init__(self, window: str = "mixed", map_year: str = "2020", world_year: str = "2024",
                 seed: int = 5, dem_blur_m: float = 3.0, dem_noise_m: float = 0.4, dem_bias_m: float = 0.7):
        manifest = json.loads((DATA / "manifest.json").read_text())
        win = manifest["windows"][window]
        res, n = float(manifest["res_m"]), int(manifest["size_px"])
        self.window, self.map_year, self.world_year = window, map_year, world_year
        self.res = res
        x0, y1 = win["top_left_utm"]
        self.utm_origin = (x0 + res / 2.0, y1 - res * n + res / 2.0)

        def gray(year):
            im = cv2.imread(str(DATA / f"{window}_naip_{year}.png"), cv2.IMREAD_UNCHANGED)
            if im is None or im.shape != (n, n, 4) or not (im[..., 3] == 255).all():
                raise RuntimeError(f"{window} {year}: missing or masked PNG; run data/verify_kelso.py")
            g = cv2.cvtColor(np.ascontiguousarray(im[..., :3]), cv2.COLOR_BGR2GRAY)
            return np.flipud(g).astype(np.float32) / 255.0

        dem = np.flipud(np.load(DATA / f"{window}_dem_m.npy")).astype(np.float32)
        if dem.shape != (n, n) or not np.isfinite(dem).all():
            raise RuntimeError("DEM missing or invalid; run data/verify_kelso.py")
        rng = np.random.default_rng(seed)
        onboard = (cv2.GaussianBlur(dem, (0, 0), dem_blur_m / res)
                   + dem_noise_m * spectral_noise(dem.shape, 3.0, rng) + dem_bias_m).astype(np.float32)

        self.world_tex = Layer(gray(world_year), res)
        self.map_tex = Layer(gray(map_year), res)
        self.world_dem = Layer(np.ascontiguousarray(dem), res)
        self.map_dem = Layer(onboard, res)
        self.dem_error = onboard - dem
        self.registration = win["files"][f"naip_{map_year}"].get("vs_2024")
        self.params = dict(window=window, world_year=world_year, map_year=map_year, res_m=res,
                           dem_blur_m=dem_blur_m, dem_noise_m=dem_noise_m, dem_bias_m=dem_bias_m, seed=seed)

    def to_utm(self, x, y):
        return self.utm_origin[0] + x, self.utm_origin[1] + y

    def anticheat_correlation(self) -> float:
        a = self.world_tex.data - self.world_tex.data.mean()
        b = self.map_tex.data - self.map_tex.data.mean()
        return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))

    def summary(self) -> dict:
        err = self.dem_error
        return dict(source="NAIP + 3DEP, Kelso Dunes CA (data/kelso/manifest.json)", params=self.params,
                    utm_origin_of_local_0_0=self.utm_origin,
                    world_dem_range_m=[float(self.world_dem.data.min()), float(self.world_dem.data.max())],
                    onboard_dem_error_m=dict(mean=float(err.mean()), std=float(err.std()),
                                             max_abs=float(np.abs(err).max())),
                    imagery_registration_vs_2024=self.registration,
                    anticheat_correlation=self.anticheat_correlation())
