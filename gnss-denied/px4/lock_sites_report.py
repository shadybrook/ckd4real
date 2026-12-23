"""Judge for marks D1 to D3 of results/anchors/PASS_MARKS.md. Written before the flights were finished. Usage: python lock_sites_report.py [--workers 4]"""
import argparse
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import replay
import drift_study

ROOT = Path(__file__).resolve().parents[1]
DIR, NAMES = ROOT / "results" / "closed_loop" / "random_sites_lock", (ROOT / "results" / "anchors" / "sites_d.txt").read_text().split()


def job(name):
    p = DIR / f"{name}_vio05.json"
    if not p.exists():
        return dict(name=name, state="not flown")
    m, rows, z = replay.rows(p); t = z["t"].astype(float); gap = float(np.diff(t).max())
    if gap > 2.5 or str(m["outcome"]).startswith("error"):
        return dict(name=name, state=f"NOT VALID: gap {gap:.1f} s, {m['outcome']}")
    assert m["lock"]
    if m["map_info"]["status"] != "certified":
        rows = [dict(r, v2_reason="map_uncertified") for r in rows]
    e = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"]); h, sv, al = z["pl"] < 15, z["phase"] == 6, z["reason"] == "anchor_alarm"
    pl = {n: np.array([o["pl"] for o in drift_study.navigate(m, rows, z, replay.config(m, **over))]) for n, over in (("same", {}), ("without", dict(anchor_gate=0.0)))}
    wrong = np.hypot(z["fix_x"] - z["true_x"], z["fix_y"] - z["true_y"])
    near = [round(float(np.nanmedian(wrong[max(0, i - 120):i][z["used"][max(0, i - 120):i].astype(bool)])), 1) for i in np.flatnonzero(al) if z["used"][max(0, i - 120):i].any()]
    mean = lambda x, q: 100 * float(x[q].mean()) if q.any() else np.nan
    return dict(name=name, state="ok", outcome=m["outcome"], h=(t[-1] - t[0]) / 3600, alarms=int(al.sum()), phases=[int(q) for q in z["phase"][al]], near=near, haz=int((h & (e > 15)).sum()), mis=int((e > z["pl"]).sum()),
                hover=mean(h, z["phase"] == 5), survey=mean(h, sv), same=mean(pl["same"] < 15, sv), without=mean(pl["without"] < 15, sv), worst=float(e.max()), replay=100 * float(((pl["same"] < 15) == h).mean()))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=4); a = ap.parse_args()
    with Pool(a.workers) as pool:
        R = pool.map(job, NAMES, chunksize=1)
    ok = [r for r in R if r["state"] == "ok"]
    for r in R:
        print(r["name"], r["state"] if r["state"] != "ok" else f"alarms {r['alarms']} (phase {r['phases']}, matches before it off by {r['near']} m); healthy hover {r['hover']:.0f} %, survey {r['survey']:.0f} % (without anchors {r['without']:.0f} %); "
              f"worst error {r['worst']:.1f} m, hazardous {r['haz']}, misleading {r['mis']}; replay agrees {r['replay']:.1f} %; {r['outcome']}")
    if ok:
        sv, wo = np.nanmean([r["survey"] for r in ok]), np.nanmean([r["without"] for r in ok]); al, hz, n = sum(r["alarms"] > 0 for r in ok), sum(r["haz"] for r in ok), len(ok) == len(NAMES)
        say = lambda c: ("met" if c else "MISSED") if n else "(not all flown) so far " + ("met" if c else "missed")
        print(f"{len(ok)} of {len(NAMES)} flights valid, {sum(r['h'] for r in ok):.1f} h\nD1 flights with an alarm: {al} -> {say(al <= 1)}\nD2 healthy in the survey {sv:.1f} %, without anchors {wo:.1f} % -> {say(sv >= wo - 3)}\nD3 hazardous {hz} -> {say(hz == 0)}; misleading {sum(r['mis'] for r in ok)}")


if __name__ == "__main__":
    main()
