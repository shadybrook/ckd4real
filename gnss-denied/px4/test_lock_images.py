"""Ground lock on rendered images of one site: known movements, attitude and height errors must come out. Usage: python test_lock_images.py"""
import numpy as np

import chain
from frames import rot_z
from ground_lock import GroundLock, turn
from sites import GauntletSite

site, rng = GauntletSite("amboy"), np.random.default_rng(5)
cam, alt = chain.Camera(site, rng), float(site.world_dem.data.max()) + 100.0
c0, r0 = np.array([500.0, 480.0, alt]), rot_z(0.7) @ turn([0.03, -0.02, 0]); img0 = cam.shoot(c0, r0); H = alt - float(site.map_dem.sample(c0[:1], c0[1:2])[0])
for move, tilt_deg, dh in (((0, 0), (0, 0, 0), 0), ((3, -2), (0, 0, 0), 0), ((0, 0), (0.6, 0, 0), 0), ((0, 0), (0, -0.6, 0), 0), ((0, 0), (0, 0, 2), 0), ((-4, 3), (0.5, 0.4, -1.5), 0.8)):
    lock = GroundLock(); lock.step(0.0, img0, r0, H, np.zeros(2))
    img, e = cam.shoot(c0 + [*move, 0], r0), np.radians(tilt_deg)
    for i in range(1, 6):
        _, ok, why = lock.step(0.5 * i, img, turn(e) @ r0, H + dh, np.array(move, float) + [0.3, -0.4] if i == 1 else np.zeros(2))
    err = np.hypot(*(lock.d - move)); alone = H * np.hypot(*e[:2])
    print(f"moved {move} m, attitude wrong by {tilt_deg} deg, height by {dh} m: {'locked' if ok else why}, error {err:.2f} m (a tilt taken as movement: {alone:.2f} m), {lock.small} small patches, rotation found {np.degrees(-lock.w).round(2)}")
    assert ok and err < 0.35, "wrong"
noise = np.clip(rng.normal(115, 5, img0.shape), 0, 255).astype(np.uint8)
lock = GroundLock(); lock.step(0, noise, r0, H, np.zeros(2))
assert not any(lock.step(0.5 * i, np.clip(rng.normal(115, 5, img0.shape), 0, 255).astype(np.uint8), r0, H, np.zeros(2))[1] for i in range(1, 6)), "locked on noise"
print("GROUND LOCK CHECKS PASSED")
