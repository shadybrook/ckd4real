"""Terrain height for a fix, looked up where the image MATCHED instead of around the drifting prior.

navfix.py flattens the image with onboard DEM heights at the ground points seen from the PRIOR position,
which can be 20-35 m off. On a slope those heights are wrong, and the fix is pushed sideways by
(height error) x tan(view angle): up to 11 m at idaho_conifer. But the match itself says where on the map
the patch lies, so the right heights are known afterwards.

A patch point x_j was flattened along the ray from the assumed camera c to (x_j, h_j), h_j = DEM(x_j). The match
moves the patch by s, so that ray really hits the ground at x_j + s, at height DEM(x_j + s). The camera then
stands at
    p_j = x_j + s - (x_j - c) * (z - DEM(x_j + s)) / (z - DEM(x_j))
and the fix is the mean of p_j over the patch. Uses onboard quantities only: prior, baro height z, onboard
DEM, the matcher's shift. With flat ground it returns the fix unchanged.
"""

import numpy as np


def relevel(fix_xy, c_est, centre_xy, half_m, dem, grid=5):
    """fix_xy: the matcher's fix. centre_xy: assumed ground point at the patch centre. half_m: half patch width.
    grid: points per side averaged over the patch (1 = centre only). Returns (x, y, height above matched ground)."""
    c, z = np.asarray(c_est[:2], float), float(c_est[2])
    s = np.asarray(fix_xy, float) - c
    k = np.linspace(-1, 1, 2 * grid + 1)[1::2] * half_m if grid > 1 else np.zeros(1)
    gx, gy = np.meshgrid(centre_xy[0] + k, centre_xy[1] + k)
    x = np.stack([gx.ravel(), gy.ravel()], 1)
    before = dem.sample(x[:, 0], x[:, 1]).astype(float)
    after = dem.sample(x[:, 0] + s[0], x[:, 1] + s[1]).astype(float)
    p = x + s - (x - c) * ((z - after) / (z - before))[:, None]
    fix = p.mean(0)
    return float(fix[0]), float(fix[1]), float(z - after.mean())
