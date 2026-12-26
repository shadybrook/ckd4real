"""Trees and small houses for the film, only where the photo shows them (dark and green in the near infrared; small, bright, not green). For looks: the simulation itself flies over the flat photo on real heights, without them.
Usage: python plants.py OUT/india"""
import sys
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE.parent / "sim" / "s0")]
import json                                                                      # noqa: E402
import india                                                                     # noqa: E402
import india_height as H_                                                        # noqa: E402

D = Path(sys.argv[1]); india.SITES.update(H_.SETS["dev"]); NAME = json.loads((D / "scene.json").read_text())["name"].split("_"); G_ = "veraval" if NAME[0] in ("VER-1", "VER-2", "VER-3", "VER-4") else "ver2"; S_ = india.SITES[G_]; B, DAY = S_["blocks"][NAME[0]], S_["dates"][NAME[2]]
F = sorted((india.TILES / G_).glob(f"{DAY}_*.tif")); M = np.zeros((1536, 1536, 4), np.float32)
for p in F:
    e, n = (int(v) for v in p.stem.split("_")[3:5]); i, j = (e - B[0]) // 384, (n - B[1]) // 384
    if 0 <= i < 4 and 0 <= j < 4:
        M[(3 - j) * 384:(4 - j) * 384, i * 384:(i + 1) * 384] = cv2.imread(str(p), -1)
rgb = cv2.imread(str(D / "world.png"))[..., ::-1]; dem = np.load(D / "dem.npy"); r, nir = M[..., 0], M[..., 3]; nd = (nir - M[..., 2]) / (nir + M[..., 2] + 1); nd0 = (nir - r) / (nir + r + 1); grey = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
nd = np.maximum(nd, nd0); g = cv2.GaussianBlur(grey, (0, 0), 1.2); v = cv2.GaussianBlur(nd, (0, 0), 1.2); rough = np.sqrt(np.maximum(cv2.GaussianBlur(grey ** 2, (0, 0), 3) - cv2.GaussianBlur(grey, (0, 0), 3) ** 2, 0))
print("green index 10/50/90 %", np.percentile(v, [10, 50, 90]).round(2), "grey", np.percentile(g, [10, 50, 90]).round(), "roughness", np.percentile(rough, [10, 50, 90]).round(1))
hp = cv2.GaussianBlur(grey, (0, 0), .9) - cv2.GaussianBlur(grey, (0, 0), 3.2); hp = np.sqrt(cv2.GaussianBlur(hp ** 2, (0, 0), 4.5)); cand = (v > np.percentile(v, 55)) & (g < np.percentile(g, 30)); wood = cand & (hp > np.percentile(hp[cand], 62)); print('texture among dark green 25/50/62/90 %', np.percentile(hp[cand], [25, 50, 62, 90]).round(1)); wood = cv2.morphologyEx(wood.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); rng = np.random.default_rng(8); T = []
near = np.zeros(wood.shape, bool); order = np.argwhere(wood); rng.shuffle(order)
for y, x in order:
    s = rng.uniform(1.9, 3.6); q = int(np.ceil(s * 1.15)); a, b = max(0, y - q), max(0, x - q)
    if near[a:y + q + 1, b:x + q + 1].any():
        continue
    near[y, x] = True; c = rgb[max(0, y - 1):y + 2, max(0, x - 1):x + 2].reshape(-1, 3).mean(0) / 255 * rng.uniform(.9, 1.25) * [1.0, 1.06, .92]; T.append([x + rng.uniform(0, 1), 1536 - y - rng.uniform(0, 1), dem[y, x] - .3, s * rng.uniform(1.8, 2.7), *np.clip(c, .05, .8), s])
np.array(T, np.float32).tofile(D / "trees.bin")
lit = (g > np.percentile(g, 98.6)) & (v < np.percentile(v, 40)); lit = cv2.morphologyEx(lit.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(lit); H = []
for i in range(1, n):
    if 25 < st[i, 4] < 420:
        (x, y), (w, h), a = cv2.minAreaRect(np.argwhere(lab == i)[:, ::-1].astype(np.float32))
        if min(w, h) > 3.5 and st[i, 4] > .6 * w * h:
            c = rgb[lab == i].mean(0) / 255; H.append([x, 1536 - y, float(dem[int(y), int(x)]), w + 1, h + 1, -np.radians(a), rng.uniform(3, 4.5), *c])
np.array(H, np.float32).tofile(D / "houses.bin"); print(len(T), "trees", len(H), "houses")
soft = cv2.bilateralFilter(cv2.fastNlMeansDenoisingColored(rgb[..., ::-1].copy(), None, 5, 9, 5, 15), 5, 14, 2); cv2.imwrite(str(D / 'ground.png'), soft)                 # the photo's grain taken off, for the film only
np.load(D / "dem.npy").astype(np.float32).tofile(D / "dem.bin")
if (D / "map.png").exists():
    cv2.imwrite(str(D / "map_soft.png"), cv2.bilateralFilter(cv2.fastNlMeansDenoisingColored(cv2.imread(str(D / "map.png")), None, 5, 9, 5, 15), 5, 14, 2))
p = rgb.copy(); p[wood > 0] = [255, 0, 0]; p[lit > 0] = [0, 255, 255]; cv2.imwrite(str(D.parent / "plants.jpg"), np.hstack([rgb, p])[500:1300:1, :, ::-1])
