"""How much of the hard-weather loss comes from the water's own sun (realism.WATER_SUN, 40 to 70 deg high) where the scene's sun stands 10 to 35 deg high? Poses of the hard-weather flights of india_real.py over practice ground,
rendered three ways: as in all our tests, with the scene's sun for the water too, and without any mirror image (the dark water stays). Same noise. The matcher is asked around the true place. Usage: python water_sun.py [--flights 12] [--each 6] [--level hard]"""
import argparse
import json
import math

import india_real as R
import numpy as np

import chain
import frontend
import geo
import realism
import run_s0
import sites

SITES = R.H.WORK.parent / "swarm_work_private" / "sites"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--flights", type=int, default=12); ap.add_argument("--each", type=int, default=6); ap.add_argument("--level", default="hard"); a = ap.parse_args(); geo.SITES = sites.SITES_DIR = frontend.SITES_DIR = SITES; names = sorted(p.name for p in SITES.iterdir() if p.name.endswith("_H100a")); W = {n: [] for n in ("as tested", "scene's sun", "no mirror image")}; keep = realism.glint; rows = []
    for i in range(a.flights):
        n = names[i % len(names)]; k = 950000 + i; q = R.draw(a.level, k); s = R.GauntletSite(n); spec = dict(realism.SPEC, **{x: v for x, v in q.items() if x in R.PICTURE}); p = R.H.height.follow_terrain(R.india.run_random(np.random.default_rng([R.gauntlet.BASE_SEED, k]), 0.0), s.world_dem, 100.0); loop = realism.WeatherLoop(p, spec, k); front = chain.FrontEnd(s); cam = R.Camera()
        realism._now.clear(); realism._now.update(spec=spec, k=k, log=[], loop=loop); el = math.radians(q["sun_elevation_deg"])
        for t in np.linspace(5, loop.period_s - 5, a.each):
            c, _, r = loop.state(t); line = [n, k, round(float(t)), round(q["sun_elevation_deg"])]
            for w in W:
                realism.glint = {"as tested": keep, "scene's sun": lambda d, view, g: keep(dict(d, el=el), view, g), "no mirror image": lambda d, view, g: np.float32(0)}[w]; img, _ = realism.render_frame(s.world_tex, s.world_dem, cam, c, r, rng=np.random.default_rng([k, int(t)]), step_m=run_s0.REAL_RAY_STEP_M); g = front.fix(img, np.asarray(c, float), r)
                ok = g["v2_est_x"] is not None; e = math.hypot(g["v2_est_x"] - c[0], g["v2_est_y"] - c[1]) if ok else math.nan; acc = bool(ok and R.stage1(dict(g, t=0.0), R.nav_system.GATES)[0]); W[w].append((ok and e <= 10, acc, acc and e > 10, g["v2_ncc_best"] or 0.0)); line.append((round(e, 1), acc))
            rows.append(line)
    realism.glint = keep; print(f"{a.level}, {a.flights} flights, {len(rows)} pictures over {len(set(r[0] for r in rows))} maps\n| Water mirrors | Right place (10 m) | Accepted | Accepted and wrong | Likeness, median |\n|---|---|---|---|---|")
    for w, v in W.items():
        v = np.array(v, float); print(f"| {w} | {100 * v[:, 0].mean():.0f} % | {100 * v[:, 1].mean():.0f} % | {int(v[:, 2].sum())} | {np.median(v[:, 3]):.2f} |")


if __name__ == "__main__":
    main()
