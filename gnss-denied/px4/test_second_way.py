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
import tempfile                                                                  # noqa: E402
from pathlib import Path                                                         # noqa: E402

rng = np.random.default_rng(1); one = rng.uniform(0, 1, (200, 200)).astype(np.float32); keep = frontend.SITES_DIR
with tempfile.TemporaryDirectory() as d:
    frontend.SITES_DIR = Path(d); (Path(d) / "x").mkdir(); (Path(d) / "x" / "certificate.json").write_text(json.dumps(dict(status="certified", map_bias_bound_m=4.0, pairs=[])))
    for tex, want in ((np.tile(one, (4, 4)), False), (rng.uniform(0, 1, (800, 800)).astype(np.float32), True)):
        g = chain.second_way(SimpleNamespace(name="x", map_tex=SimpleNamespace(data=tex, res=0.6))); assert type(g) is repeats.Ground and g.stable(240.0, 240.0, 40.0) is want, want
frontend.SITES_DIR = keep; print("a map without older photos: open where it does not repeat, shut where the same street comes again every 120 m")
