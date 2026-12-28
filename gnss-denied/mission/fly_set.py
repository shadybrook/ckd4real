"""Flies a list of missions and keeps what is done. Usage: python fly_set.py LIST.json OUTDIR [--workers 3]      LIST: [{"name":, "site":, "plan":, "way":, "seed":, "weather": ...}, ...], further keys go to fly.Mission"""
import argparse
import json
import sys
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "mission"))


def lane(i, jobs, out, folder):
    import fly, geo, frontend, sites                                             # noqa: E401
    geo.SITES = fly.flight.eg.SITES = sites.SITES_DIR = frontend.SITES_DIR = Path(folder) if folder else fly.H.WORK.parent / "swarm_work_private" / "sites"
    for j in jobs:
        j = dict(j); name, site, plan, way, seed = (j.pop(k) for k in ("name", "site", "plan", "way", "seed")); p = Path(out) / name
        if p.with_suffix(".json").exists():
            continue
        try:
            o = fly.one(site, fly.P.read(ROOT / "mission" / "plans" / plan), seed, way, p, instance=i, **j); print(name, o["outcome"][:200], f"far {o.get('far_m', float('nan')):.1f}, landed off {o.get('landing', {}).get('off_m', float('nan')):.1f}", {k: o["all"][k] for k in ("trusted", "hazardous", "misleading")} if "all" in o else "", f"{o['wall_s']:.0f} s", flush=True)
        except Exception as e:
            print(name, "failed:", type(e).__name__, str(e)[:300], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("list"); ap.add_argument("out"); ap.add_argument("--workers", type=int, default=3); ap.add_argument("--sites"); a = ap.parse_args(); J = json.loads(Path(a.list).read_text()); Path(a.out).mkdir(parents=True, exist_ok=True); c = get_context("spawn")
    L = [c.Process(target=lane, args=(i, J[i::a.workers], a.out, a.sites)) for i in range(a.workers)]; [q.start() for q in L]; [q.join() for q in L]
