"""Regression: the renderer's DEM height-range cache must follow the DEM, not a reused object id.

Run: python test_render_cache.py
"""
import gc

import numpy as np

from render import _dem_range
from world import Layer


def main():
    seen = []
    for k, top in enumerate([100.0, 3000.0, 50.0, 800.0] * 5):
        dem = Layer(np.full((8, 8), top, np.float32), 1.0)
        lo, hi = _dem_range(dem)
        assert abs(hi - (top + 0.5)) < 1e-6, f"layer {k}: got range top {hi}, expected {top + 0.5}"
        seen.append(id(dem))
        del dem
        gc.collect()
    print(f"  ok: 20 layers created and freed in turn ({len(set(seen))} distinct ids): each got its own range")
    print("RENDER CACHE CHECK PASSED")


if __name__ == "__main__":
    main()
