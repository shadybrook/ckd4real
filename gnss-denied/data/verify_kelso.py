"""Check the Kelso download: grid, mask, PNG == GeoTIFF pixels, DEM sanity, year-to-year registration."""
import json, struct, sys
from pathlib import Path
import cv2, numpy as np

D = Path(__file__).resolve().parent / "kelso"
M = json.loads((D / "manifest.json").read_text())
N = M["size_px"]
fails = []

def check(c, msg):
    print(("  ok: " if c else "  FAIL: ") + msg)
    if not c: fails.append(msg)

def read_tiff(path):
    """Uncompressed, little-endian, chunky TIFF -> (H, W, bands) array."""
    b = path.read_bytes(); off = struct.unpack("<I", b[4:8])[0]; n = struct.unpack("<H", b[off:off+2])[0]
    tags = {}
    size = {3: 2, 4: 4, 12: 8}
    fmt = {3: "H", 4: "I", 12: "d"}
    for i in range(n):
        e = b[off+2+12*i: off+14+12*i]; tag, typ, cnt = struct.unpack("<HHI", e[:8])
        if typ not in fmt: continue
        sz = size[typ]*cnt
        raw = e[8:8+sz] if sz <= 4 else b[struct.unpack("<I", e[8:12])[0]:][:sz]
        tags[tag] = struct.unpack("<" + fmt[typ]*cnt, raw)
    assert tags[259][0] == 1, "compressed TIFF"
    assert tags.get(284, (1,))[0] == 1, "planar TIFF"
    w, h, bps, spp = tags[256][0], tags[257][0], tags[258], tags[277][0]
    sfmt = tags.get(339, (1,)*spp)
    dt = {(8, 1): np.uint8, (16, 1): np.uint16, (32, 3): np.float32, (16, 2): np.int16}
    dtypes = [dt[(bps[k], sfmt[k])] for k in range(spp)]
    rec = np.dtype([(f"b{k}", dtypes[k]) for k in range(spp)])
    data = b"".join(b[o:o+c] for o, c in zip(tags[273], tags[279]))
    arr = np.frombuffer(data, rec, count=w*h).reshape(h, w)
    return arr, tags

for name, win in M["windows"].items():
    print(f"== {name} {win['bbox_utm']}")
    imgs = {}
    for year in ("2024", "2020", "2018"):
        im = cv2.imread(str(D / f"{name}_naip_{year}.png"), cv2.IMREAD_UNCHANGED)
        check(im is not None and im.shape == (N, N, 4), f"{year} PNG is {N}x{N} RGBA")
        check(bool((im[..., 3] == 255).all()), f"{year} mask: every pixel has data")
        imgs[year] = im[..., :3][..., ::-1]  # BGR -> RGB
    tif, tags = read_tiff(D / f"{name}_naip_2024_check.tif")
    g = win["files"]["naip_2024_geotiff"]["grid"]
    check(abs(g["pixel_size"][0] - 0.6) < 1e-9 and abs(g["pixel_size"][1] - 0.6) < 1e-9, "GeoTIFF pixel size 0.6 m")
    check(abs(g["top_left"][0] - win["top_left_utm"][0]) < 1e-6 and abs(g["top_left"][1] - win["top_left_utm"][1]) < 1e-6,
          f"GeoTIFF top-left {g['top_left']} equals the requested corner")
    rgb_tif = np.stack([tif["b0"], tif["b1"], tif["b2"]], -1)
    check(np.array_equal(rgb_tif, imgs["2024"]), "2024 PNG pixels are identical to the georeferenced GeoTIFF")
    dem, dtags = read_tiff(D / f"{name}_dem.tif")
    z = dem["b0"].astype(np.float64)
    dg = win["files"]["dem"]["grid"]
    check(abs(dg["top_left"][0] - win["top_left_utm"][0]) < 1e-6 and abs(dg["top_left"][1] - win["top_left_utm"][1]) < 1e-6,
          "DEM on the same grid")
    check(np.isfinite(z).all() and 500 < z.min() and z.max() < 1500,
          f"DEM finite, {z.min():.1f}..{z.max():.1f} m (Kelso floor ~750 m, crest ~200 m higher)")
    np.save(D / f"{name}_dem_m.npy", z.astype(np.float32))
    gray = {y: cv2.cvtColor(np.ascontiguousarray(im), cv2.COLOR_RGB2GRAY).astype(np.float32) for y, im in imgs.items()}
    win_h = cv2.createHanningWindow((N, N), cv2.CV_32F)
    for y in ("2020", "2018"):
        a, bb = gray["2024"], gray[y]
        (dx, dy), resp = cv2.phaseCorrelate(a, bb, win_h)
        c = float(np.corrcoef(a.ravel(), bb.ravel())[0, 1])
        print(f"  info: 2024 vs {y}: correlation {c:.3f}, registration shift ({dx*0.6:+.2f}, {dy*0.6:+.2f}) m, response {resp:.3f}")
        check(abs(dx) * 0.6 < 6 and abs(dy) * 0.6 < 6, f"2024 vs {y} co-registered within 6 m (NAIP accuracy spec)")
        win["files"][f"naip_{y}"]["vs_2024"] = dict(correlation=c, shift_m=[dx*0.6, dy*0.6], response=resp)
    small = [cv2.resize(imgs[y], (555, 555), interpolation=cv2.INTER_AREA) for y in ("2024", "2020", "2018")]
    zz = cv2.resize(((z - z.min()) / (np.ptp(z) + 1e-9) * 255).astype(np.uint8), (555, 555))
    small.append(cv2.cvtColor(cv2.applyColorMap(zz, cv2.COLORMAP_TURBO), cv2.COLOR_BGR2RGB))
    mont = np.concatenate(small, 1)
    for k, lab in enumerate(["NAIP 2024 (world)", "NAIP 2020 (map)", "NAIP 2018 (map)", "3DEP DEM"]):
        cv2.putText(mont, lab, (10 + 555*k, 30), 0, 0.9, (255, 0, 0), 2)
    cv2.imwrite(str(D / f"{name}_overview.jpg"), mont[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])

(D / "manifest.json").write_text(json.dumps(M, indent=2))
print("ALL KELSO CHECKS PASSED" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
