"""The first mission's plan file: a box of 400 x 200 m in the middle of a site, take-off and landing south of it. Usage: python make_plan.py SITE NAME OUT.json [--sites DIR]"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT / "px4"), str(ROOT / "mission")]
import geo                                                                       # noqa: E402
import plan as P                                                                 # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("site"); ap.add_argument("name"); ap.add_argument("out"); ap.add_argument("--sites", default=str(ROOT / "data" / "swarm_work_private" / "sites")); a = ap.parse_args(); geo.SITES = Path(a.sites); f = geo.SiteFrame(a.site); ll = lambda *q: [round(v, 7) for v in f.to_latlon(*q)]
    p = dict(name=a.name, takeoff=ll(500, 300), takeoff_sigma_m=3.0, landing=ll(500, 300), area=[ll(*q) for q in ((300, 450), (700, 450), (700, 650), (300, 650))], height_m=100.0, speed_mps=4.0, side_overlap=0.3); P.check(p); Path(a.out).write_text(json.dumps(p, indent=1)); print(json.dumps(p))
