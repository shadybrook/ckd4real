"""PX4's start without GNSS, four ways. Marks: results/mission/START_TEST.md. Usage: python start_test.py fly [--workers 3]      python start_test.py score"""
import argparse
import json
import sys
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "mission")); OUT, SITE = ROOT / "results" / "mission" / "start", "VER-5_1023_1101_H100a"


def lane(i, jobs):
    import fly, geo, frontend, sites                                             # noqa: E401
    geo.SITES = fly.flight.eg.SITES = sites.SITES_DIR = frontend.SITES_DIR = fly.H.WORK.parent / "swarm_work_private" / "sites"; plan = fly.P.read(ROOT / "mission" / "plans" / "first_VER-5.json")
    for way, seed, door in jobs:
        p = OUT / f"{way}_{seed}{'_door' if door else ''}"
        if not p.with_suffix(".json").exists():
            try:
                o = fly.one(SITE, plan, seed, "B", p, start=way, only="start", instance=i, back_door=door); print(p.name, o["outcome"][:200], o.get("all"), o.get("before_door"), o.get("after_door"), flush=True)
            except Exception as e:
                print(p.name, "failed:", type(e).__name__, str(e)[:300], flush=True)


def score():
    import numpy as np
    print("| Way | Seed | Outcome | First trusted, s after take-off | PX4 off then, 60 s later, largest after that, m | within 3 of its sigmas after, s | Trusted | Hazardous / misleading |\n|" + "---|" * 8)
    for p in sorted(OUT.glob("*.json")):
        m = json.loads(p.read_text()); a = m.get("all")
        if not a or a["first_trusted_s"] is None:
            print(f"| {m['start']} | {m['seed']} | {m['outcome'][:90]} | - | - | - | - | {'-' if not a else str(a['hazardous']) + ' / ' + str(a['misleading'])} |"); continue
        z = np.load(p.with_suffix(".npz")); T = z["track"]; d = np.hypot(T[:, 11] - T[:, 1], T[:, 12] - T[:, 2]); t1 = z["t"][np.flatnonzero(z["pl"] < 15)[0]]; at = lambda t: d[min(np.searchsorted(T[:, 0], t), len(d) - 1)]
        print(f"| {m['start']}{' back door' if 'after_door' in m else ''} | {m['seed']} | {m['outcome']} | {a['first_trusted_s']:.0f} | {at(t1):.1f}, {at(t1 + 60):.1f}, {np.nanmax(d[T[:, 0] >= t1 + 60]) if (T[:, 0] >= t1 + 60).any() else float('nan'):.1f} | {a.get('px4_within_3_sigma_after_s')} | {100 * a['trusted']:.0f} % | {a['hazardous']} / {a['misleading']} |" + (f" door: {m['before_door']:.1f} -> {m['after_door']:.1f} m" if "after_door" in m else ""))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("fly", "score")); ap.add_argument("--workers", type=int, default=3); a = ap.parse_args()
    if a.what == "fly":
        OUT.mkdir(parents=True, exist_ok=True); J = [(w, s, None) for s in (11, 12, 13, 14) for w in "abcd"] + [("d", s, 30.0) for s in (11, 12)]; c = get_context("spawn"); L = [c.Process(target=lane, args=(i, J[i::a.workers])) for i in range(a.workers)]; [q.start() for q in L]; [q.join() for q in L]
    else:
        score()
