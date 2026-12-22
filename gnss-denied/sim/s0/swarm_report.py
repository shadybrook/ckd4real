"""Combine a flight campaign's shards: per flight, per site, with honest confidence bounds.

Flights from one site are not independent, so the bound that counts is per SITE (rule of three when nothing failed,
Clopper-Pearson otherwise). Usage: python swarm_report.py [--wave wave1]   (reads results/swarm/<wave>/*.json)
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def upper95(k, n):
    """One-sided 95 % upper bound on a rate after k events in n independent trials (bisection on the binomial tail)."""
    if n == 0:
        return float("nan")
    lo, hi = k / n, 1.0
    for _ in range(60):
        p = (lo + hi) / 2
        tail = sum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(max(p, 1e-300))
                            + (n - i) * math.log(max(1 - p, 1e-300))) for i in range(k + 1))
        lo, hi = (p, hi) if tail > 0.05 else (lo, p)
    return hi


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--wave", default="wave1"); a = ap.parse_args()
    R = [json.loads(p.read_text()) for p in sorted((ROOT / "results" / "swarm" / a.wave).glob("r*.json"))]
    flown, skip, err = [r for r in R if r.get("flights")], [r for r in R if r.get("skipped")], [r for r in R if r.get("error")]
    F = [f for r in flown for f in r["flights"]]
    hours = sum(f["seconds"] for f in F) / 3600
    print(f"sites {len(R)}: flown {len(flown)}, skipped for relief {len(skip)}, errors {len(err)}; flights {len(F)}, {hours:.1f} h, systems {sorted({r['system'] for r in flown})}")
    for name, key in (("HAZARDOUS (error > 15 m while healthy)", "hmi"), ("misleading (error > PL)", "mi")):
        ks, kf = sum(any(f[key] for f in r["flights"]) for r in flown), sum(f[key] > 0 for f in F)
        print(f"{name}: outputs {sum(f[key] for f in F)}, flights {kf} (<= {100 * upper95(kf, len(F)):.2f} % if flights were independent), "
              f"sites {ks} of {len(flown)} (<= {100 * upper95(ks, len(flown)):.1f} %)")
        for r in flown:
            if any(f[key] for f in r["flights"]):
                print(f"    {r['site']} ({r['lat']:.2f}, {r['lon']:.2f}) map {r['map_status'][:9]} {r['map_bound_m']:.1f} m, relief {r['relief_m']:.0f} m: {[f[key] for f in r['flights']]}, max error {max(f['err_max'] or 0 for f in r['flights']):.1f} m")
    av = np.array([np.mean([f["available"] / f["frames"] for f in r["flights"]]) for r in flown])
    print(f"availability per site: mean {100 * av.mean():.1f} %, median {100 * np.median(av):.1f} %; sites at 0 %: {100 * np.mean(av < .005):.0f} %, over 50 %: {100 * np.mean(av > .5):.0f} %, over 90 %: {100 * np.mean(av > .9):.0f} %")
    cert = np.array([r["map_status"] == "certified" for r in flown]); print(f"maps certified: {100 * cert.mean():.0f} %; availability on those {100 * av[cert].mean():.1f} %")
    e = [f["err_p95"] for f in F if f["err_p95"] is not None]
    print(f"95 % error per flight: median {np.median(e):.1f} m, worst flight {np.max(e):.1f} m")
    fx, wr, runs = sum(f["fixes"] for f in F), sum(f["wrong_fixes"] for f in F), [n / 2 for f in F for n in f["wrong_runs"]]
    print(f"NATURAL WRONG MATCHES: {wr} of {fx} accepted fixes ({100 * wr / max(fx, 1):.3f} %), {len(runs)} runs in {hours:.1f} h = {len(runs) / hours:.2f} per hour; "
          f"run length median {np.median(runs) if runs else 0:.1f} s, longest {max(runs, default=0):.1f} s; sites with any: {sum(any(f['wrong_fixes'] for f in r['flights']) for r in flown)}")
    for k in ("single", "stuck_10s", "stuck_30s", "stuck_60s"):
        print(f"injected {k}: {sum(f['injected_hmi'][k] for f in F)} hazardous outputs, flights fooled {sum(f['injected_hmi'][k] > 0 for f in F)} of {len(F)}")
    for r in err[:8]:
        print("error", r["site"], r["error"][-140:].replace("\n", " "))


if __name__ == "__main__":
    main()
