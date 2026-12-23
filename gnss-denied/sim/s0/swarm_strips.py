"""Wave 2: does matching on strips (seq_*.py) help on random sites it has never seen? One shard of a many-machine campaign.

Re-flies the wave-1 flights of every certified random development site (same seeds, so the same flights; checked against the stored ones), then
scores the champion on them twice: as they are, and with the strip fixes added. The strip method, its threshold and spacing are exactly those
fixed on the 12 dev sites; nothing is fitted here. Results: results/swarm/<wave>/<site>.json, and the strip flights as .npz.
Usage: python swarm_strips.py --shard 0 --of 8 [--loops 4] [--workers 4] [--limit N]
"""
import argparse
import json
import os
import shutil
import time
from multiprocessing import Pool

import swarm                                                    # first: redirects the site folders before anything copies the path
from swarm import KEEP, MAX_RELIEF_M, ROOT, WORK, attitude, certify_maps, cv2, eg, frontend, fs, gauntlet, load, nav_system, np, run_struct, stage1

import seq_fuse                                                                 # noqa: E402
import seq_ground                                                               # noqa: E402
import seq_surfaces                                                             # noqa: E402

for m in (seq_surfaces, seq_fuse):
    m.SRC, m.PATCHES = WORK / "fused", WORK / "patches"
seq_ground.SITES_DIR = WORK / "sites"
WAVE1 = ROOT / "results" / "swarm" / "wave1"
SURF, GROUND, DEC, STRIP = (WORK / q for q in ("seq_surf", "seq_ground", "seq_dec", "seq_out"))


def prepare(a):
    """Matchers, fusion and strip surfaces for one flight (surfaces every 2nd frame, as on dev)."""
    site, k, seed = a
    cv2.setNumThreads(1)
    loop = f"loop{k:03d}"
    run_struct.job((site, str(WORK / "patches" / site / f"{loop}.npz"), str(WORK / "struct"), 1))
    frontend.job((str(WORK / "raw"), str(WORK / "struct"), str(WORK / "fused"), site, loop))
    seq_surfaces.job((site, loop, str(SURF), 2, seed, (0.0, 0.0)))


def summary(rows, site, k):
    n = eg.score_loop(nav_system, rows, site); e = n.pop("errs_available"); rng = np.random.default_rng([eg.INJ_SEED, k])
    n["injected_hmi"] = {q: eg.score_loop(nav_system, eg.inject(rows, span, rng), site)["hmi"] for q, span in eg.INJECT.items()}
    n.update(err_p95=float(np.percentile(e, 95)) if e else None, err_max=max(e) if e else None, fixes=int(sum(stage1(f, frontend.V2)[0] for f in rows)))
    return n


def finish(a):
    site, k, seed = a
    cv2.setNumThreads(1)
    loop = f"loop{k:03d}"
    seq_fuse.decide_loop((site, loop, str(SURF), str(DEC), seq_fuse.SEQ, str(GROUND), seq_fuse.RULE, 1.0))
    seq_fuse.fuse_loop((site, loop, str(DEC), str(STRIP), seq_fuse.SCORE_MIN, seq_fuse.EVERY_M, seed, 1.0))
    base, strip = seq_fuse.exam_rows(site, loop, seed), load(STRIP / site / loop / "frames.csv")
    new = [f for f, b in zip(strip, base) if f.get("fix_source") == "seq"]
    err = [float(np.hypot(f["v2_est_x"] - f["true_x"], f["v2_est_y"] - f["true_y"])) for f in new]
    w1 = np.load(WAVE1 / f"{site}.npz")
    same = all(np.array_equal(np.array([np.nan if f[q] is None else f[q] for f in base], np.float32), w1[f"{k}/{q}"], equal_nan=True) for q in ("v2_est_x", "v2_est_y", "odo_x", "true_x"))
    cols = {q: np.array([np.nan if f.get(q) in (None, "") else float(f[q]) for f in strip], np.float32) for q in KEEP if q != "match_err_m"}
    cols.update(v2_reason=np.array([f["v2_reason"] for f in strip]), strip=np.array([f.get("fix_source") == "seq" for f in strip]))
    return dict(k=k, same_as_wave1=bool(same), base=summary(base, site, k), strips=summary(strip, site, k), strip_errors_m=[round(x, 2) for x in err]), cols


def fly_site(pool, spec, loops, out):
    name, idx, t0 = spec["name"], int(spec["name"][1:]), time.time()
    assert spec["set"] == "wave", "sealed sites are not to be fetched or flown"
    fs.SITES[name] = (spec["lon"], spec["lat"], "random", "wave", "")
    res = dict(site=name, lon=spec["lon"], lat=spec["lat"], system=nav_system.NAME, strips=dict(score_min=seq_fuse.SCORE_MIN, every_m=seq_fuse.EVERY_M, rule=seq_fuse.RULE))
    try:
        man = fs.fetch_site(name, spec["lon"], spec["lat"], "random", "wave", ""); cert = certify_maps.certify(name)
        res.update(map_status=cert["status"], map_bound_m=cert["map_bias_bound_m"], relief_m=man["dem_range_m"][1] - man["dem_range_m"][0])
        ks = [1000 + 100 * idx + j for j in range(loops)]; seed = 1000 + idx                       # as swarm.py
        for d in (GROUND, DEC, STRIP, SURF):
            d.mkdir(parents=True, exist_ok=True)
        ground = pool.apply_async(seq_ground.job, ((name, str(GROUND)),))
        st = pool.map(gauntlet.task, [(name, k, str(WORK / "raw"), 2.0, [80.0, 70.0, 60.0, 50.0], str(WORK / "patches")) for k in ks], chunksize=1)
        bad = [s for s in st if s[2] not in ("ok", "skipped")]
        if bad:
            raise RuntimeError((WORK / "raw" / name / f"loop{bad[0][1]:03d}" / "error.txt").read_text()[-500:])
        pool.map(prepare, [(name, k, seed) for k in ks], chunksize=1)
        res["ground_usable"] = ground.get()[1]
        done = pool.map(finish, [(name, k, seed) for k in ks], chunksize=1)
        res["flights"] = [d[0] for d in done]
        np.savez_compressed(out / f"{name}.npz", **{f"{d[0]['k']}/{q}": v for d in done for q, v in d[1].items()})
    except Exception as exc:
        res["error"] = f"{type(exc).__name__}: {exc}"
    res["wall_s"] = time.time() - t0
    (out / f"{name}.json").write_text(json.dumps(res))
    for sub in ("sites", "patches", "raw", "struct", "fused", "seq_surf", "seq_dec", "seq_out"):
        shutil.rmtree(WORK / sub / name, ignore_errors=True)
    (GROUND / f"{name}.npz").unlink(missing_ok=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, required=True); ap.add_argument("--of", type=int, required=True)
    ap.add_argument("--loops", type=int, default=4); ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--wave", default="wave2_strips"); ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    out = ROOT / "results" / "swarm" / a.wave
    out.mkdir(parents=True, exist_ok=True)
    w1 = {p.stem: json.loads(p.read_text()) for p in WAVE1.glob("r*.json")}
    ok = lambda s: s["set"] == "wave" and w1.get(s["name"], {}).get("flights") and w1[s["name"]]["map_status"] == "certified" and w1[s["name"]]["relief_m"] <= MAX_RELIEF_M
    todo = [s for s in json.loads((ROOT / "data" / "random_sites.json").read_text())["sites"] if ok(s)][a.shard::a.of]
    todo, t0 = [s for s in todo if not (out / f"{s['name']}.json").exists()][:a.limit], time.time()
    for i, s in enumerate(todo):
        with Pool(a.workers, initializer=cv2.setNumThreads, initargs=(1,)) as pool:
            r = fly_site(pool, s, a.loops, out)
        f = r.get("flights", []); av = lambda q: 100 * sum(x[q]["available"] for x in f) / max(1, sum(x[q]["frames"] for x in f))
        print(f"[{i + 1}/{len(todo)}] {s['name']} {r.get('error', 'ok')[-160:]}: same flights {all(x['same_as_wave1'] for x in f)}, available {av('base'):.0f} -> {av('strips'):.0f} %, strip fixes "
              f"{sum(len(x['strip_errors_m']) for x in f)} (> 10 m: {sum(e > 10 for x in f for e in x['strip_errors_m'])}), hazardous {sum(x['strips']['hmi'] for x in f)}, {r['wall_s']:.0f} s (elapsed {(time.time() - t0) / 60:.0f} min)", flush=True)
    print("SHARD FINISHED", flush=True)


if __name__ == "__main__":
    main()
