"""Which maps the second way is open on (chain.second_way): the exam's as before, maps without older photos by the rule of repeats.py. Usage: python test_second_way.py"""
import json
from types import SimpleNamespace

import chain
import frontend
import numpy as np
import repeats

lock = json.loads((frontend.SITES_DIR.parents[1] / "results" / "gauntlet" / "SCORER_LOCK.json").read_text()); names = list(lock["sites"])
for name in names:
    g, old = chain.second_way(SimpleNamespace(name=name, map_tex=None)), frontend.StableGround(name)
    assert type(g) is frontend.StableGround and g.__dict__ == old.__dict__, name
print(f"{len(names)} exam sites: as before")
assert chain.OPEN_WITHOUT_YEARS is False, "opened: only by the owner's word"; chain.OPEN_WITHOUT_YEARS = True        # below: the rule itself
import tempfile                                                                  # noqa: E402
from pathlib import Path                                                         # noqa: E402

rng = np.random.default_rng(1); one = rng.uniform(0, 1, (200, 200)).astype(np.float32); keep = frontend.SITES_DIR
with tempfile.TemporaryDirectory() as d:
    frontend.SITES_DIR = Path(d); (Path(d) / "x").mkdir(); (Path(d) / "x" / "certificate.json").write_text(json.dumps(dict(status="certified", map_bias_bound_m=4.0, pairs=[])))
    for tex, want in ((np.tile(one, (4, 4)), False), (rng.uniform(0, 1, (800, 800)).astype(np.float32), True)):
        g = chain.second_way(SimpleNamespace(name="x", map_tex=SimpleNamespace(data=tex, res=0.6))); assert type(g) is repeats.Ground and g.stable(240.0, 240.0, 40.0) is want, want
frontend.SITES_DIR = keep; print("a map without older photos: open where it does not repeat, shut where the same street comes again every 120 m")

# The rule must be asked at the matched place itself. Until 2026-12-26 it was asked at the place mirrored north to south, and the test above, which asks at the middle of the map, could not see it.
half = rng.uniform(0, 1, (1600, 1600)).astype(np.float32); half[:800, :800] = np.tile(one, (4, 4)); g = repeats.Ground(SimpleNamespace(data=half, res=0.6)); q = {n: g.stable(x, y, 40.0) for n, x, y in (("south west", 240.0, 240.0), ("north west", 240.0, 720.0), ("south east", 720.0, 240.0), ("north east", 720.0, 720.0))}
assert q == {"south west": False, "north west": True, "south east": True, "north east": True}, q; print("a map that repeats in its south west only: shut there, open in the three other corners")

from frames import Camera                                                        # noqa: E402
from render import render_frame                                                  # noqa: E402
from seq_surfaces import SRC                                                     # noqa: E402
from sites import GauntletSite                                                   # noqa: E402
from trajectory import Loop, LoopParams                                          # noqa: E402

s = GauntletSite("garden_city"); front, seen, n, keep = chain.FrontEnd(s), [], 0, chain.fuse; front.ground = repeats.Ground(s.map_tex); real = front.ground.map.likeness; front.ground.map.likeness = lambda u, v, k: (seen.append((u, v, k)), real(u, v, k))[1]
chain.fuse = lambda f, st, ground, x, y, h: (ground.stable(x, y, h), keep(f, st, ground, x, y, h))[1]           # asked for every match, not only where the first way refuses
lp = Loop(LoopParams(**json.loads((SRC / "garden_city" / "loop000" / "metrics.json").read_text())["loop"]["params"])); like = lambda x, y: float(np.corrcoef(x.ravel(), y.ravel())[0, 1])
for t in (10.0, 30.0, 50.0, 70.0, 90.0):
    p, _, r = lp.state(t)[:3]; img, _ = render_frame(s.world_tex, s.world_dem, Camera(), np.asarray(p, float), r, rng=rng); seen.clear(); f = front.fix(img, np.asarray(p, float), r)
    if f["fix_source"] == "v2":
        u, v, k = seen[0]; b = front.last[0]["patch"].astype(float)[:k, :k]; here, there = (like(m[v:v + k, u:u + k].astype(float), b) for m in (s.map_tex.data, s.map_tex.data[::-1])); print(f"  picture at {t:.0f} s: likeness to the map where the rule asks {here:.2f}, at the mirrored place {there:.2f}"); assert here > there + 0.2; n += 1
assert n >= 2, "too few pictures matched: nothing was tested"; print("the rule is asked where the picture was matched")
chain.OPEN_WITHOUT_YEARS, folder = False, frontend.SITES_DIR
with tempfile.TemporaryDirectory() as d:
    frontend.SITES_DIR = Path(d); (Path(d) / "x").mkdir(); (Path(d) / "x" / "manifest.json").write_text(json.dumps(dict(res_m=0.6, size_px=1600))); (Path(d) / "x" / "certificate.json").write_text(json.dumps(dict(pairs=[], method=dict(tile_px=416, grid=3)))); g = chain.second_way(SimpleNamespace(name="x", map_tex=None)); assert not any(g.stable(x, y, 40.0) for x in range(50, 950, 50) for y in range(50, 950, 50)); frontend.SITES_DIR = folder
print("as it stands: shut everywhere on a map without older photos")
