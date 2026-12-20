"""Procedural desert: a 'today' world for the camera and an older onboard map.

Grid convention (every layer): pixel (row, col) has its centre at
x = col * res, y = row * res. Row 0 is the SOUTH edge, rows grow northward.

The two products deliberately differ, so the matcher is never comparing an
image with itself (the anti-cheating rule):
  - world: dunes migrated downwind, new vehicle tracks, some new shrubs,
    sun from one direction, fine 0.25 m texture, true terrain heights.
  - map:   older dune positions, some shrubs gone, no tracks, sun from another
    direction, different contrast, 0.5 m pixels, blurred, and an onboard DEM
    that is smoothed, noisy and biased like a real elevation product.
Persistent features (rocks, dry washes, a road, terrain base) are shared.
"""

from dataclasses import dataclass, asdict
import math

import cv2
import numpy as np


@dataclass
class DesertParams:
    size_m: float = 1000.0
    dem_res: float = 0.5
    tex_res: float = 0.25
    map_res: float = 0.5
    seed: int = 7
    wind_deg: float = 20.0          # dunes migrate toward this direction (from east, CCW)
    dune_wavelength_m: float = 85.0
    dune_height_m: float = 9.0
    base_relief_m: float = 4.0
    migration_m: float = 4.0         # world dunes moved this far downwind since the map
    world_sun_az_deg: float = 135.0  # from north, clockwise
    world_sun_el_deg: float = 50.0
    map_sun_az_deg: float = 160.0
    map_sun_el_deg: float = 62.0
    shrub_density_per_m2: float = 1.0 / 300.0
    map_shrub_keep: float = 0.8
    world_new_shrub_frac: float = 0.1
    n_tracks: int = 6
    map_dem_blur_m: float = 3.0
    map_dem_noise_m: float = 0.4
    map_dem_bias_m: float = 0.7


class Layer:
    """A georeferenced 2-D raster sampled with bilinear interpolation."""

    def __init__(self, data: np.ndarray, res: float):
        self.data = np.ascontiguousarray(data, dtype=np.float32)
        self.res = float(res)

    @property
    def extent_m(self) -> float:
        return (self.data.shape[0] - 1) * self.res

    def sample(self, x, y, border_value=None) -> np.ndarray:
        x = np.asarray(x, dtype=np.float32)
        y = np.asarray(y, dtype=np.float32)
        shape = x.shape
        mx = (x / self.res).reshape(shape if x.ndim == 2 else (1, -1))
        my = (y / self.res).reshape(mx.shape)
        if border_value is None:
            out = cv2.remap(self.data, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        else:
            out = cv2.remap(self.data, mx, my, cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_CONSTANT, borderValue=float(border_value))
        return out.reshape(shape)


def spectral_noise(shape, beta: float, rng: np.random.Generator) -> np.ndarray:
    """Zero-mean, unit-std noise with a 1/f^beta power spectrum."""
    h, w = shape
    fy = np.fft.fftfreq(h).astype(np.float32)[:, None]
    fx = np.fft.rfftfreq(w).astype(np.float32)[None, :]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    amp = f ** (-beta / 2.0)
    amp[0, 0] = 0.0
    spec = (rng.standard_normal(amp.shape, dtype=np.float32)
            + 1j * rng.standard_normal(amp.shape, dtype=np.float32)) * amp
    n = np.fft.irfft2(spec, s=shape).astype(np.float32)
    n -= n.mean()
    n /= n.std()
    return n


def resample(data: np.ndarray, src_res: float, dst_res: float, n: int,
             interp=cv2.INTER_LINEAR) -> np.ndarray:
    """Point-sample a raster onto a new grid with the same pixel-centre convention."""
    idx = np.arange(n, dtype=np.float32) * (dst_res / src_res)
    mx, my = np.meshgrid(idx, idx)
    return cv2.remap(np.ascontiguousarray(data, np.float32), mx, my, interp,
                     borderMode=cv2.BORDER_REPLICATE)


def downsample(layer: Layer, dst_res: float, extra_blur_px: float = 0.0) -> Layer:
    """Low-pass then point-sample, so a coarser map is an average, not an alias."""
    factor = dst_res / layer.res
    data = layer.data
    if factor > 1.0:
        data = cv2.GaussianBlur(data, (0, 0), 0.5 * factor)
    n = int(math.floor(layer.extent_m / dst_res)) + 1
    out = resample(data, layer.res, dst_res, n)
    if extra_blur_px > 0:
        out = cv2.GaussianBlur(out, (0, 0), extra_blur_px)
    return Layer(out, dst_res)


def _grid(n: int, res: float):
    xs = np.arange(n, dtype=np.float32) * np.float32(res)
    return np.meshgrid(xs, xs)  # X[row, col] = x(col), Y[row, col] = y(row)


def _sun_vector(az_deg: float, el_deg: float) -> np.ndarray:
    az, el = math.radians(az_deg), math.radians(el_deg)
    return np.array([math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)],
                    dtype=np.float32)


def _shade(dem_t: np.ndarray, res: float, albedo: np.ndarray, sun: np.ndarray) -> np.ndarray:
    """Lambert shading with ambient light. No cast shadows in S0 (see README)."""
    gy, gx = np.gradient(dem_t, res)          # d/drow = dz/dy, d/dcol = dz/dx
    norm = np.sqrt(gx * gx + gy * gy + 1.0)
    lambert = (-gx * sun[0] - gy * sun[1] + sun[2]) / norm
    return np.clip(albedo * (0.33 + 0.75 * np.clip(lambert, 0.0, None)), 0.0, 1.0)


def _curve_mask(X, Y, angle_deg, offset, waves, half_width) -> np.ndarray:
    """Soft mask of a meandering line (wash or road) given in a rotated frame."""
    a = math.radians(angle_deg)
    sr = X * math.cos(a) + Y * math.sin(a)
    cr = -X * math.sin(a) + Y * math.cos(a)
    curve = np.full_like(sr, offset)
    for amp, wavelength, phase in waves:
        curve += amp * np.sin(2.0 * math.pi * sr / wavelength + phase)
    dist = np.abs(cr - curve)
    return np.clip(1.0 - dist / half_width, 0.0, 1.0).astype(np.float32)


class Desert:
    """world_dem/world_tex drive the camera; map_tex/map_dem are what the drone carries."""

    def __init__(self, params: DesertParams):
        self.params = params
        p = params
        rng = np.random.default_rng(p.seed)
        nd = int(round(p.size_m / p.dem_res)) + 1
        nt = int(round(p.size_m / p.tex_res)) + 1

        # Shared, persistent fields (same for world and map).
        n_warp = spectral_noise((nd, nd), 3.5, rng)
        n_amp = spectral_noise((nd, nd), 4.0, rng)
        n_flat = spectral_noise((nd, nd), 4.0, rng)
        n_base = spectral_noise((nd, nd), 4.0, rng)
        n_micro = spectral_noise((nd, nd), 2.0, rng)
        n_rock = spectral_noise((nd, nd), 3.0, rng)
        n_alb = spectral_noise((nd, nd), 3.0, rng)
        n_demerr = spectral_noise((nd, nd), 3.0, rng)

        flatw = np.clip((n_flat - 0.4) / 0.5, 0.0, 1.0)
        rock = np.clip((n_rock - 1.0) / 0.3, 0.0, 1.0) * (flatw > 0.3)

        washes = []
        for _ in range(2):
            washes.append(dict(
                angle_deg=float(rng.uniform(-30, 30)),
                offset=float(rng.uniform(0.3, 0.7) * p.size_m),
                waves=[(float(rng.uniform(20, 50)), float(rng.uniform(150, 300)), float(rng.uniform(0, 6.28))),
                       (float(rng.uniform(5, 15)), float(rng.uniform(40, 80)), float(rng.uniform(0, 6.28)))],
                half_width=3.0))
        road = dict(angle_deg=70.0, offset=float(rng.uniform(0.35, 0.65) * p.size_m),
                    waves=[(15.0, 600.0, float(rng.uniform(0, 6.28)))], half_width=3.0)

        n_shrub = int(p.shrub_density_per_m2 * p.size_m ** 2)
        shrub_xy = rng.uniform(0, p.size_m, size=(n_shrub, 2))
        shrub_r = rng.uniform(0.6, 1.5, size=n_shrub)
        fi = np.clip((shrub_xy / p.dem_res).round().astype(int), 0, nd - 1)
        on_flat = flatw[fi[:, 1], fi[:, 0]] > 0.3
        shrub_xy, shrub_r = shrub_xy[on_flat], shrub_r[on_flat]
        keep_in_map = rng.random(len(shrub_r)) < p.map_shrub_keep
        n_new = int(p.world_new_shrub_frac * len(shrub_r))
        new_xy = rng.uniform(0, p.size_m, size=(n_new, 2))
        new_r = rng.uniform(0.6, 1.5, size=n_new)
        fi = np.clip((new_xy / p.dem_res).round().astype(int), 0, nd - 1)
        ok = flatw[fi[:, 1], fi[:, 0]] > 0.3
        new_xy, new_r = new_xy[ok], new_r[ok]
        tracks = rng.uniform(0, p.size_m, size=(p.n_tracks, 4))
        ripple_phase_world = float(rng.uniform(0, 6.28))
        ripple_phase_map = float(rng.uniform(0, 6.28))

        # Terrain at DEM resolution.
        X, Y = _grid(nd, p.dem_res)
        th = math.radians(p.wind_deg)
        s = X * math.cos(th) + Y * math.sin(th)
        c = -X * math.sin(th) + Y * math.cos(th)
        sinuous = (0.18 * np.sin(2 * math.pi * c / 260.0)
                   + 0.07 * np.sin(2 * math.pi * c / 95.0 + 1.3) + 0.35 * n_warp)
        amp = p.dune_height_m * np.clip(0.65 + 0.35 * n_amp, 0.2, 1.3)
        wash_d = np.maximum(*[_curve_mask(X, Y, **w) for w in washes])
        base = p.base_relief_m * n_base + 0.25 * n_micro - 1.0 * wash_d + 1.0 * rock

        def dunes(shift_m: float) -> np.ndarray:
            phase = (s - shift_m) / p.dune_wavelength_m + sinuous
            frac = phase - np.floor(phase)
            prof = np.where(frac < 0.78, frac / 0.78, (1.0 - frac) / 0.22).astype(np.float32)
            h = amp * prof * (1.0 - flatw)
            return cv2.GaussianBlur(h, (0, 0), 2.0 / p.dem_res)

        world_dem = (base + dunes(p.migration_m)).astype(np.float32)
        map_era_dem = (base + dunes(0.0)).astype(np.float32)
        onboard_dem = (cv2.GaussianBlur(map_era_dem, (0, 0), p.map_dem_blur_m / p.dem_res)
                       + p.map_dem_noise_m * n_demerr + p.map_dem_bias_m).astype(np.float32)
        del X, Y, s, c, sinuous, wash_d

        # Texture at fine resolution.
        Xt, Yt = _grid(nt, p.tex_res)
        st = Xt * math.cos(th) + Yt * math.sin(th)
        up = lambda a: resample(a, p.dem_res, p.tex_res, nt)
        flatw_t, alb_t, rock_t = up(flatw), up(n_alb), up(rock.astype(np.float32))
        wash_t = np.maximum(*[_curve_mask(Xt, Yt, **w) for w in washes])
        road_t = _curve_mask(Xt, Yt, **road)
        del Xt, Yt

        def albedo(ripple_phase, shrubs, track_list):
            sand = 0.62 + 0.04 * alb_t
            flat = 0.50 + 0.06 * alb_t
            a = sand * (1 - flatw_t) + flat * flatw_t
            a += 0.025 * np.sin(2 * math.pi * st / 0.9 + ripple_phase) * (1 - flatw_t)
            a = a * (1 - rock_t) + 0.30 * rock_t
            a = a * (1 - wash_t) + 0.72 * wash_t
            a = a * (1 - road_t) + 0.78 * road_t
            mask = np.zeros((nt, nt), np.uint8)
            for (x, y), r in shrubs:
                cv2.circle(mask, (int(round(x / p.tex_res)), int(round(y / p.tex_res))),
                           max(1, int(round(r / p.tex_res))), 255, -1, cv2.LINE_AA)
            alpha = mask.astype(np.float32) / 255.0
            a = a * (1 - alpha) + 0.22 * alpha
            if track_list is not None:
                tmask = np.zeros((nt, nt), np.uint8)
                thick = max(1, int(round(1.2 / p.tex_res)))
                for x1, y1, x2, y2 in track_list:
                    cv2.line(tmask, (int(x1 / p.tex_res), int(y1 / p.tex_res)),
                             (int(x2 / p.tex_res), int(y2 / p.tex_res)), 255, thick, cv2.LINE_AA)
                a *= 1.0 - 0.15 * (tmask.astype(np.float32) / 255.0)
            return a.astype(np.float32)

        world_shrubs = list(zip(shrub_xy, shrub_r)) + list(zip(new_xy, new_r))
        map_shrubs = [sr for sr, k in zip(zip(shrub_xy, shrub_r), keep_in_map) if k]

        world_alb = albedo(ripple_phase_world, world_shrubs, tracks)
        world_tex = _shade(up(world_dem), p.tex_res, world_alb,
                           _sun_vector(p.world_sun_az_deg, p.world_sun_el_deg))
        del world_alb
        map_alb = albedo(ripple_phase_map, map_shrubs, None)
        map_fine = _shade(up(map_era_dem), p.tex_res, map_alb,
                          _sun_vector(p.map_sun_az_deg, p.map_sun_el_deg))
        del map_alb
        map_fine = (0.04 + 0.92 * np.power(map_fine, 1.1)).astype(np.float32)

        self.world_dem = Layer(world_dem, p.dem_res)
        self.world_tex = Layer(world_tex, p.tex_res)
        self.map_dem = Layer(onboard_dem, p.dem_res)
        self.map_tex = downsample(Layer(map_fine, p.tex_res), p.map_res, extra_blur_px=0.6)
        self.dem_error = onboard_dem - world_dem
        self.counts = dict(shrubs_world=len(world_shrubs), shrubs_map=len(map_shrubs),
                           tracks_world=int(p.n_tracks))

    def anticheat_correlation(self) -> float:
        """Correlation of the onboard map with the world texture at map resolution."""
        w = downsample(self.world_tex, self.params.map_res, extra_blur_px=0.6).data
        m = self.map_tex.data
        n = min(w.shape[0], m.shape[0])
        a = w[:n, :n] - w[:n, :n].mean()
        b = m[:n, :n] - m[:n, :n].mean()
        return float((a * b).sum() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))

    def summary(self) -> dict:
        err = self.dem_error
        return dict(params=asdict(self.params), counts=self.counts,
                    world_dem_range_m=[float(self.world_dem.data.min()), float(self.world_dem.data.max())],
                    onboard_dem_error_m=dict(mean=float(err.mean()), std=float(err.std()),
                                             max_abs=float(np.abs(err).max())),
                    anticheat_correlation=self.anticheat_correlation())
