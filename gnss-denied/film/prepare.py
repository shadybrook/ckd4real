"""Files the film scenes need beside the logs: heights as raw floats, a made-up forest floor, the German map round the flight, the recorded photos. Usage: python prepare.py DATA"""
import json
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np

D = Path(sys.argv[1]); L = Path("/home/user/ltc"); r = np.random.default_rng(7)
np.load(D / "city" / "dem.npy").astype(np.float32).tofile(D / "city" / "dem.bin")

def soft(a, s):                                                                  # blur that goes round the edges, so that the picture can be laid side by side
    q = int(3 * s) + 2; return cv2.GaussianBlur(np.pad(a, q, mode="wrap"), (0, 0), s)[q:-q, q:-q]


n = 2048; g = np.zeros((n, n), np.float32)                                       # forest floor: soil, moss, fallen leaves; for looks only
for s, a in ((90, .30), (30, .25), (9, .22), (2.2, .20)):
    q = soft(r.normal(0, 1, (n, n)).astype(np.float32), s); g += a * q / q.std()
moss = soft(r.normal(0, 1, (n, n)).astype(np.float32), 60); moss = np.clip(.5 + moss / moss.std() * .45, 0, 1)[..., None]
f = (np.array([52, 74, 96], np.float32) * (1 - moss) + np.array([44, 88, 78], np.float32) * moss) * (1 + .22 * g[..., None])
for _ in range(26000):
    x, y = r.integers(0, n, 2); c = np.array([[48, 92, 142], [40, 74, 112], [62, 116, 150], [44, 96, 92]][r.integers(4)]) * r.uniform(.7, 1.2); cv2.ellipse(f, (int(x), int(y)), (int(r.integers(1, 4)), 1), float(r.uniform(0, 180)), 0, 360, c.tolist(), -1, cv2.LINE_AA)
cv2.imwrite(str(D / "wood" / "floor.jpg"), np.clip(f, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 92])

R = json.loads((D / "real" / "scene.json").read_text()); P = np.array(R["true"]); run, end = R["longest"]; a, z = max(0, end - run - 25), min(len(P) - 1, end + 15)
T = {tuple(map(int, p.stem.split("_"))): p for p in (L / "rlp" / "2021").glob("*.png")}; one = cv2.imread(str(next(iter(T.values())))); px = one.shape[0]; res = 1000 / px
o = np.array(R["origin"]) - (.25, .25) if abs(R["origin"][0] % 1000 - .25) < 1e-6 else np.array(R["origin"]); E = P[a:z + 1, :2] + o; e0, n0 = np.floor((E.min(0) - 900) / 1000).astype(int); e1, n1 = np.ceil((E.max(0) + 900) / 1000).astype(int)
M = np.zeros(((n1 - n0) * px, (e1 - e0) * px, 3), np.uint8); miss = 0
for i in range(e0, e1):
    for j in range(n0, n1):
        if (i, j) in T:
            M[(n1 - 1 - j) * px:(n1 - j) * px, (i - e0) * px:(i - e0 + 1) * px] = cv2.imread(str(T[i, j]))
        else:
            miss += 1
k = min(1, 8000 / max(M.shape)); M = cv2.resize(M, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); cv2.imwrite(str(D / "real" / "map.jpg"), M, [cv2.IMWRITE_JPEG_QUALITY, 90])
s = json.loads((L / "replay_203000" / "flight" / "flight.json").read_text()); K = np.load(L / "replay_203000" / "flight" / "frames.npz")["k"]
q = np.load(L / "replay_203000" / "map" / "layers.npz"); dem, dr = q["dem"], float(q["dem_res"]); rows = np.clip(((dem.shape[0] - 1) - P[a:z + 1, 1] / dr).astype(int), 0, dem.shape[0] - 1); high = P[a:z + 1, 2] - dem[rows, np.clip((P[a:z + 1, 0] / dr).astype(int), 0, dem.shape[1] - 1)]
print("height over ground %.0f to %.0f m" % (high.min(), high.max()))
(D / "real" / "map.json").write_text(json.dumps(dict(e0=float(e0 * 1000 - o[0]), n1=float(n1 * 1000 - o[1]), w=float((e1 - e0) * 1000), h=float((n1 - n0) * 1000), first=a, last=z, fx=float(K[a][0]), width=float(np.median(high) * 698 / K[a][0]), high=dict(zip(map(str, range(a, z + 1)), np.round(high.astype(float), 1).tolist())))))
for i in range(a, z + 1):
    shutil.copy(L / "replay_203000" / "flight" / "img" / f"{i:06d}.png", D / "real" / "cam" / f"{i:06d}.png")
print("map", M.shape, "tiles missing", miss, "frames", a, z, "k", K[a], "origin", R["origin"], "z", P[a, 2], "e range", E.min(0), E.max(0), "metres a picture", np.median(np.linalg.norm(np.diff(P[a:z + 1, :2], axis=0), axis=1)).round(1))
