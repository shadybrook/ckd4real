"""Monte Carlo fleet sizing: launch from Mumbai every 6 h through a month of
real GFS winds, fly every balloon, then measure, hour by hour, how much of
India sits under at least one relay and whether that relay reaches the Mumbai
gateway through the balloon mesh.

  python3 sim/fleet.py jan2025 jul2025      # writes out/fleet_<tag>.json, out/results.md

Coverage radius and balloon-to-balloon range come from geo.py's link budget
(SX1262 at +22 dBm, 2.15 dBi dipoles, SF10, 3 deg elevation mask, 10 dB margin).
"""
from __future__ import annotations

import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from balloon import (PICO, TIER_L, TIER_L_HIGH, VALBAL, VALBAL_FLEET, VALBAL_MONSOON, VALBAL_STEER,  # noqa: E402
                     VALBAL_STEER_PERFECT, fly, fly_fleet)
from geo import MUMBAI, b2b_range, coverage_radius, haversine, india_cells  # noqa: E402
from winds import ForecastField, WindField  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out")
CONFIGS = [PICO, TIER_L, TIER_L_HIGH, VALBAL, VALBAL_STEER_PERFECT, VALBAL_STEER, VALBAL_FLEET, VALBAL_MONSOON]
LAUNCH_EVERY_H = 3
LAUNCH_OFFSET_H = 1.5   # 07:00 IST first slot (light surface winds)
CADENCES = (1, 2, 4, 8)  # launches/day evaluated (subsets of the 3-hourly set)
# Kolkata is only ~65 km from the Bangladesh border, inside the 150 km
# cut-down line, so the east-coast site is Bhubaneswar.
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
SITES = {"mumbai": MUMBAI, "nagpur": (21.10, 79.05), "bhubaneswar": (20.30, 85.82)}


def run_season(tag: str, site: str = "mumbai"):
    lat0, lon0 = SITES[site]
    wind = WindField(tag)
    forecast = ForecastField(wind, sigma=3.5, seed=sum(map(ord, tag)))
    cells, areas = india_cells(0.5)
    A_tot = areas.sum()
    max_days = max(c.max_days for c in CONFIGS)
    t_first = wind.t0 + LAUNCH_OFFSET_H * 3600
    t_last_launch = wind.t_end - max_days * 86400 - 3600
    launches = np.arange(t_first, t_last_launch, LAUNCH_EVERY_H * 3600)
    eval_t = np.arange(wind.t0 + max_days * 86400, t_last_launch, 3600.0)
    result = dict(tag=tag, site=site, n_launch_slots=len(launches),
                  eval_days=len(eval_t) / 24, configs={})
    for cfg in CONFIGS:
        t0 = time.time()
        steps = {cad: int(24 / LAUNCH_EVERY_H / cad) for cad in CADENCES}
        if cfg.fleet_aware:
            # the fleet changes with cadence, so fly each cadence as its own fleet
            by_cad = {cad: fly_fleet(cfg, wind, [float(x) for x in launches[::st]], lat0, lon0, forecast)
                      for cad, st in steps.items()}
            flights = by_cad[max(CADENCES)]
        else:
            flights = [fly(cfg, wind, float(tl), lat0, lon0, forecast=forecast) for tl in launches]
            by_cad = {cad: flights[::st] for cad, st in steps.items()}
        print(f"[{tag}/{site}] {cfg.name}: {len(flights)} flights in {time.time() - t0:.0f}s", flush=True)
        reasons = {}
        for f in flights:
            reasons[f["reason"]] = reasons.get(f["reason"], 0) + 1
        dur_h = [(f["t_end"] - f["t_launch"]) / 3600 for f in flights]
        # representative float height for radii
        zs = [p[3] for f in flights for p in f["track"] if p[3] > cfg.z_cover_min]
        h_float = float(np.median(zs)) if zs else 10e3
        r_cov = coverage_radius(h_float)
        r_bb = b2b_range(h_float)
        hours_over_india = []
        for f in flights:
            tr = np.array([(p[1], p[2], p[3]) for p in f["track"]]) if f["track"] else np.zeros((0, 3))
            if len(tr):
                d = np.min(haversine(tr[:, 0][:, None], tr[:, 1][:, None],
                                     cells[None, :, 0], cells[None, :, 1]), axis=1)
                hours_over_india.append(int(np.sum((d < 40e3) & (tr[:, 2] > cfg.z_cover_min))))
            else:
                hours_over_india.append(0)
        per_cad = {}
        for cad in CADENCES:
            sel = by_cad[cad]
            cov, gw, aloft = [], [], []
            # index hourly positions by time
            pos = {}
            for f in sel:
                for (t, la, lo, z, _) in f["track"]:
                    if z > cfg.z_cover_min:
                        pos.setdefault(int(t // 3600), []).append((la, lo))
            for te in eval_t:
                P = pos.get(int(te // 3600), [])
                aloft.append(len(P))
                if not P:
                    cov.append(0.0)
                    gw.append(0.0)
                    continue
                P = np.array(P)
                d = haversine(P[:, 0][:, None], P[:, 1][:, None], cells[None, :, 0], cells[None, :, 1])
                under = d < r_cov
                covered = under.any(axis=0)
                cov.append(float(areas[covered].sum() / A_tot))
                # mesh: balloons linked if within r_bb; gateway = Mumbai ground station
                dbb = haversine(P[:, 0][:, None], P[:, 1][:, None], P[None, :, 0], P[None, :, 1])
                adj = dbb < r_bb
                dgw = haversine(P[:, 0], P[:, 1], lat0, lon0)
                reach = dgw < r_cov * 1.6  # gateway uses a Yagi: ~4 dB more, ~1.6x radius
                frontier = reach.copy()
                while frontier.any():
                    new = adj[frontier].any(axis=0) & ~reach
                    reach |= new
                    frontier = new
                cov_gw = under[reach].any(axis=0) if reach.any() else np.zeros(len(cells), bool)
                gw.append(float(areas[cov_gw].sum() / A_tot))
            per_cad[cad] = dict(
                launches_per_day=cad,
                coverage_mean=float(np.mean(cov)), coverage_p10=float(np.percentile(cov, 10)),
                coverage_p90=float(np.percentile(cov, 90)),
                time_any_coverage=float(np.mean(np.array(cov) > 0)),
                gateway_coverage_mean=float(np.mean(gw)),
                aloft_mean=float(np.mean(aloft)))
        result["configs"][cfg.name] = dict(
            h_float_m=h_float, r_cov_km=r_cov / 1e3, r_b2b_km=r_bb / 1e3,
            flight_h_mean=float(np.mean(dur_h)), flight_h_median=float(np.median(dur_h)),
            hours_over_india_mean=float(np.mean(hours_over_india)),
            end_reasons=reasons, cost_inr=cfg.cost_inr, cadence=per_cad,
            ballast_used_mean=float(np.mean([f["ballast_dropped"] for f in flights])),
            valve_min_mean=float(np.mean([f["valve_s"] for f in flights]) / 60))
        # keep a few trajectories for plots/animation (one per day)
        result["configs"][cfg.name]["tracks"] = [
            [[round(p[0]), round(p[1], 3), round(p[2], 3), round(p[3])] for p in f["track"]]
            for i, f in enumerate(flights) if i % 8 == 0]
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, f"fleet_{tag}_{site}.json"), "w") as fh:
        json.dump(result, fh)
    return result


def fleet_needed(per_cad, target):
    """Fit coverage(c) = cmax*(1-exp(-a c)) to the simulated cadences and solve
    for the launch rate that gives `target` mean coverage (None if > cmax)."""
    cs = np.array(sorted(per_cad, key=float), float)
    ys = np.array([per_cad[c]["coverage_mean"] if c in per_cad else per_cad[str(int(c))]["coverage_mean"]
                   for c in cs])
    best = None
    for cmax in np.linspace(max(ys.max(), 1e-3), 1.0, 60):
        for a in np.geomspace(1e-3, 5, 200):
            err = np.sum((cmax * (1 - np.exp(-a * cs)) - ys) ** 2)
            if best is None or err < best[0]:
                best = (err, cmax, a)
    _, cmax, a = best
    if target >= cmax:
        return None, cmax, a
    need = -math.log(1 - target / cmax) / a
    if need > 2 * cs.max():  # do not extrapolate past 2x the largest simulated cadence
        return float("inf"), cmax, a
    return need, cmax, a


def write_md(results):
    L = ["# Fleet simulation results", "",
         "Generated by `sim/fleet.py` from archived GFS winds (Open-Meteo historical-forecast API).",
         "Launch slots every 3 h from 07:00 IST. Coverage = share of India's",
         "area within the link-budget radius of at least one balloon above 6 km (3.5 km for the monsoon mode).",
         "Gateway coverage = the covered area whose relay also reaches a ground station at the launch site",
         "through the balloon mesh.", "",
         "Every flight flies the geofence: cut-down within 150 km of a land border or more than 250 km",
         "out to sea. Steered configs decide on a forecast with synthetic error (3.5 m/s per component)",
         "and fly in the analysis; `-perfect` steers on the analysis itself (the old optimistic case).",
         "`-fleet` and `-monsoon` also spread out from the other floating balloons.", ""]
    for r in results:
        L += [f"## {r['tag']} from {r.get('site', 'mumbai').title()}  ({r['n_launch_slots']} launch slots, {r['eval_days']:.0f} evaluation days)", ""]
        L += ["| config | float km | r_cov km | b2b km | mean flight h | h over India | end reasons |",
              "|---|---|---|---|---|---|---|"]
        for name, c in r["configs"].items():
            L.append(f"| {name} | {c['h_float_m'] / 1e3:.1f} | {c['r_cov_km']:.0f} | {c['r_b2b_km']:.0f} | "
                     f"{c['flight_h_mean']:.0f} | {c['hours_over_india_mean']:.0f} | "
                     + ", ".join(f"{k} {v}" for k, v in sorted(c["end_reasons"].items())) + " |")
        L += ["", "| config | launches/day | aloft (mean) | coverage mean | p10 | p90 | time with any coverage | gateway coverage | ₹/day |",
              "|---|---|---|---|---|---|---|---|---|"]
        for name, c in r["configs"].items():
            for cad, m in c["cadence"].items():
                L.append(f"| {name} | {cad} | {m['aloft_mean']:.1f} | {100 * m['coverage_mean']:.1f}% | "
                         f"{100 * m['coverage_p10']:.1f}% | {100 * m['coverage_p90']:.1f}% | "
                         f"{100 * m['time_any_coverage']:.0f}% | {100 * m['gateway_coverage_mean']:.1f}% | "
                         f"{int(cad) * c['cost_inr']:,} |")
        L += ["", "Launch rate needed for a target mean coverage (saturating fit over 1/2/4/8 per day):", "",
              "| config | fitted ceiling | 10% | 25% | 50% |", "|---|---|---|---|---|"]
        for name, c in r["configs"].items():
            cells = []
            cmax = None
            for tgt in (0.10, 0.25, 0.50):
                need, cmax, _ = fleet_needed(c["cadence"], tgt)
                cells.append("not reachable" if need is None else
                             "> 16/day" if need == float("inf") else
                             f"{need:.1f}/day (₹{need * c['cost_inr'] * 30 / 1e5:.1f} L/month)")
            top = max(m["coverage_mean"] for m in c["cadence"].values())
            ceil = f"{100 * cmax:.0f}%" if cmax < 1.5 * top else f"still rising at 8/day ({100 * top:.0f}%)"
            L.append(f"| {name} | {ceil} | " + " | ".join(cells) + " |")
        L.append("")
    # one-line-per-season summary: best config at each launch rate
    L += ["## Best plan per month and site", "",
          "(Perfect-forecast steering excluded: it is a reference, not a flyable policy.)", "", "| month | site | best at 1/day | best at 4/day | best at 8/day |", "|---|---|---|---|---|"]
    for r in sorted(results, key=lambda r: (r["tag"][3:], MONTHS.index(r["tag"][:3]), r.get("site", ""))):
        row = []
        for cad in ("1", "4", "8"):
            best = max([kv for kv in r["configs"].items() if not kv[0].endswith("-perfect")], key=lambda kv: kv[1]["cadence"][cad]["coverage_mean"])
            m = best[1]["cadence"][cad]
            row.append(f"{best[0]} {100 * m['coverage_mean']:.1f}% (gw {100 * m['gateway_coverage_mean']:.1f}%)")
        L.append(f"| {r['tag']} | {r.get('site', 'mumbai')} | " + " | ".join(row) + " |")
    L.append("")
    with open(os.path.join(OUT, "results.md"), "w") as fh:
        fh.write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    tags = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--all" in sys.argv:  # just re-tabulate every cached out/fleet_*.json
        import glob
        res = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(OUT, "fleet_*.json")))]
        res.sort(key=lambda r: (r["site"] != "mumbai", r["site"], r["tag"][3:], MONTHS.index(r["tag"][:3])))
        write_md(res)
        sys.exit(0)
    tags = tags or ["jan2025", "jul2025"]
    sites = [a.split("=")[1] for a in sys.argv if a.startswith("--sites=")]
    sites = sites[0].split(",") if sites else ["mumbai"]
    res = []
    for site in sites:
        for tg in tags:
            p = os.path.join(OUT, f"fleet_{tg}_{site}.json")
            if os.path.exists(p) and "--rerun" not in sys.argv:
                res.append(json.load(open(p)))
            else:
                res.append(run_season(tg, site))
    write_md([r for r in res])
