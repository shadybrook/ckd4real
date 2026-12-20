"""Gauntlet sites (data/sites/<name>, fetched by data/fetch_sites.py), same interface as world.Desert.

As real.KelsoSite: world = newest NAIP, map = an older NAIP flight, both on the same 0.6 m grid.
World DEM = 3DEP 1/3 arc-second as delivered; onboard DEM = a degraded copy (smoothed, noisy,
biased). Rows are flipped on load (PNG rows run north to south, the sim's south to north).
"""

import json
from pathlib import Path

import cv2
import numpy as np

from world import Layer, spectral_noise

SITES_DIR = Path(__file__).resolve().parents[2] / "data" / "sites"


def site_names(split=None):
    out = []
    for d in sorted(p for p in SITES_DIR.iterdir() if (p / "manifest.json").exists()):
        m = json.loads((d / "manifest.json").read_text())
        if split is None or m["split"] == split:
            out.append(d.name)
    return out


class GauntletSite:
    def __init__(self, name, seed=5, dem_blur_m=3.0, dem_noise_m=0.4, dem_bias_m=0.7):
        d = SITES_DIR / name
        m = json.loads((d / "manifest.json").read_text())
        n, res = int(m["size_px"]), float(m["res_m"])
        self.name, self.manifest, self.res = name, m, res

        def gray(role):
            im = cv2.imread(str(d / f"{role}.png"), cv2.IMREAD_UNCHANGED)
            if im is None or im.shape != (n, n, 4) or not (im[..., 3] == 255).all():
                raise RuntimeError(f"{name} {role}: missing or masked PNG; run data/fetch_sites.py")
            g = cv2.cvtColor(np.ascontiguousarray(im[..., :3]), cv2.COLOR_BGR2GRAY)
            return np.flipud(g).astype(np.float32) / 255.0

        dem = np.flipud(np.load(d / "dem_m.npy")).astype(np.float32)
        if dem.shape != (n, n) or not np.isfinite(dem).all():
            raise RuntimeError(f"{name}: DEM missing or invalid")
        rng = np.random.default_rng(seed)
        onboard = (cv2.GaussianBlur(dem, (0, 0), dem_blur_m / res)
                   + dem_noise_m * spectral_noise(dem.shape, 3.0, rng) + dem_bias_m).astype(np.float32)
        self.world_tex = Layer(gray("world"), res)
        self.map_tex = Layer(gray("map"), res)
        self.world_dem = Layer(np.ascontiguousarray(dem), res)
        self.map_dem = Layer(onboard, res)
        self.dem_error = onboard - dem
        self.params = dict(site=name, terrain=m["terrain"], split=m["split"],
                           world=m["files"]["world"]["item"], map=m["files"]["map"]["item"],
                           dem_blur_m=dem_blur_m, dem_noise_m=dem_noise_m, dem_bias_m=dem_bias_m, seed=seed)

    def anticheat_correlation(self) -> float:
        a = self.world_tex.data - self.world_tex.data.mean()
        b = self.map_tex.data - self.map_tex.data.mean()
        return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))

    def summary(self) -> dict:
        err = self.dem_error
        return dict(source="NAIP + 3DEP (data/sites)", params=self.params,
                    world_dem_range_m=[float(self.world_dem.data.min()), float(self.world_dem.data.max())],
                    onboard_dem_error_m=dict(mean=float(err.mean()), std=float(err.std()),
                                             max_abs=float(np.abs(err).max())),
                    anticheat_correlation=self.anticheat_correlation())
