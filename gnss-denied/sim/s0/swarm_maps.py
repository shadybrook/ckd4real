"""What the random flights say about MAP error: is the certified bound a bound? (development set, results/swarm/wave1)

Per site, the accepted fixes' offset from where a PERFECT match would put them in the world frame. A common offset is the map being
shifted; the spread around it is matching. Only the size of the match error is logged per fix, so the offset vector is taken from
fix minus truth (attitude and height errors average out over 4 flights with different errors).
Usage: python swarm_maps.py [--wave wave1]
"""
import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def sites(wave):
    for p in sorted((ROOT / "results" / "swarm" / wave).glob("r*.json")):
        r = json.loads(p.read_text())
        if not r.get("flights"):
            continue
        z, X = np.load(p.with_suffix(".npz")), []
        for f in r["flights"]:
            g = lambda q: z[f"{f['k']}/{q}"]
            ok = (g("v2_reason") == "") & (g("v2_ncc_best") >= .2) & (g("v2_ncc_margin") >= .15) & (g("v2_raw_std") >= 4)
            X.append(np.stack([g("v2_est_x") - g("true_x"), g("v2_est_y") - g("true_y"), g("match_err_m")], 1)[ok])
        yield r, np.concatenate(X)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--wave", default="wave1"); a = ap.parse_args()
    S = [(r, X) for r, X in sites(a.wave) if len(X) >= 20]
    cert = [(r, X) for r, X in S if r["map_status"] == "certified"]
    med = np.array([np.median(X[:, 2]) for _, X in cert]); bound = np.array([r["map_bound_m"] for r, _ in cert])
    print(f"sites with >= 20 accepted fixes: {len(S)}, certified {len(cert)}")
    print(f"typical match error per certified site: median {np.median(med):.2f}, 90 % {np.percentile(med, 90):.1f}, max {med.max():.1f} m")
    bad = med > bound
    print(f"certified bound EXCEEDED by the typical error at {bad.sum()} of {len(cert)} sites ({100 * bad.mean():.0f} %)")
    print("site   typical err  bound  ratio | offset E, N (m)  spread | fixes > 10 m")
    for i in np.argsort(-med / bound)[:16]:
        r, X = cert[i]; o = np.median(X[:, :2], 0)
        print(f"{r['site']}  {med[i]:8.1f}  {bound[i]:6.1f}  {med[i] / bound[i]:.2f} | ({o[0]:+.1f}, {o[1]:+.1f})  {np.hypot(*X[:, :2].std(0)):.1f} | {(X[:, 2] > 10).sum()}/{len(X)}")
    print("\nsites with fixes > 10 m wrong: is it one constant shift?")
    shift = real = 0
    for r, X in S:
        w = X[:, 2] > 10
        if w.any():
            o = np.median(X[:, :2], 0); away = np.hypot(*(X[w, :2] - o).T)
            s = int((away < 8).sum()); shift += s; real += int(w.sum()) - s
            print(f"{r['site']} {r['map_status'][:9]:9s} bound {r['map_bound_m']:4.1f}: {w.sum():4d}/{len(X):4d} wrong, site shift {np.hypot(*o):4.1f} m; within 8 m of that shift: {s}, elsewhere: {int(w.sum()) - s}"
                  + (f"  (max {X[w, 2].max():.0f} m)" if w.sum() - s else ""))
    n = sum(len(X) for _, X in S)
    print(f"TOTAL: {n} fixes; explained by a shifted map {shift} ({100 * shift / n:.2f} %), genuinely wrong place {real} ({100 * real / n:.3f} %)")


if __name__ == "__main__":
    main()
