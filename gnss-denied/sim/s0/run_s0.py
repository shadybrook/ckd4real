"""S0: fly one survey loop open-loop, render the down-camera, take a map fix per frame, score vs truth.

Scenarios
  gps          prior = truth + 2 m GPS-like noise          (easy appearance)
  drift        prior = truth + smooth offset up to ~32 m     (easy appearance)
  drift_hard   same drift, map made in a different season:  low sun from the west,
               dunes moved 12 m, half the shrubs gone
  kelso_*      real NAIP imagery over Kelso Dunes, CA: world = 2024 photo, map = 2020
               (same season) or 2018 (late summer); 3DEP terrain. Window "mixed" has
               a road, wash and dune edge; window "dunes" is dune field only.

Usage: python run_s0.py [--scenarios gps drift drift_hard] [--rate 2] [--out ../../results/s0]
"""

import argparse
import csv
import hashlib
import json
import math
import time
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from frames import Camera, perturb_attitude, tilt_deg
from navfix import map_fix_both
from render import render_frame
from trajectory import Loop, LoopParams
from real import KelsoSite
from world import Desert, DesertParams

HERE = Path(__file__).resolve().parent
EASY = DesertParams()
HARD = replace(EASY, map_sun_az_deg=250.0, map_sun_el_deg=35.0, migration_m=12.0, map_shrub_keep=0.5)
SCENARIOS = {
    "gps": dict(desert="easy", prior="gps"),
    "drift": dict(desert="easy", prior="drift"),
    "drift_hard": dict(desert="hard", prior="drift"),
    "kelso_mixed_2020_gps": dict(desert="kelso:mixed:2020", prior="gps"),
    "kelso_mixed_2020": dict(desert="kelso:mixed:2020", prior="drift"),
    "kelso_mixed_2018": dict(desert="kelso:mixed:2018", prior="drift"),
    "kelso_dunes_2020": dict(desert="kelso:dunes:2020", prior="drift"),
    "kelso_dunes_2018": dict(desert="kelso:dunes:2018", prior="drift"),
}
AGL_OVER_HIGHEST_M = 100.0   # real sites: fly this far above the highest terrain in the window
REAL_RAY_STEP_M = 1.0        # 3DEP posts are 10 m apart, so a 1 m march cannot skip a ridge


def build_site(kind: str):
    if kind == "easy":
        return Desert(EASY)
    if kind == "hard":
        return Desert(HARD)
    _, window, year = kind.split(":")
    return KelsoSite(window=window, map_year=year)


def loop_for(site) -> Loop:
    if isinstance(site, KelsoSite):
        return Loop(LoopParams(altitude_m=float(site.world_dem.data.max()) + AGL_OVER_HIGHEST_M))
    return Loop(LoopParams())
BARO_BIAS_M, BARO_SIGMA_M = 1.5, 0.3
ROLL_PITCH_SIGMA_DEG, YAW_SIGMA_DEG = 0.5, 2.0
# Simulated VIO for the consistency gate: relative motion is good, absolute position drifts.
ODO_SCALE_ERR, ODO_YAW_DRIFT_RAD_PER_S, ODO_STEP_SIGMA_M = 0.01, math.radians(0.5) / 60.0, 0.05


def prior_offset(kind: str, t: float, rng) -> np.ndarray:
    if kind == "gps":
        return rng.normal(0.0, 2.0, 2)
    off = np.array([22 * math.sin(2 * math.pi * t / 70 + 0.4) + 10 * math.sin(2 * math.pi * t / 23),
                    18 * math.cos(2 * math.pi * t / 55) + 9 * math.sin(2 * math.pi * t / 31 + 1)])
    return off + rng.normal(0.0, 1.0, 2)


def run(name, desert, loop, cam, rate_hz, out_dir: Path, seed=11, step_m=None, fix_kwargs=None):
    """fix_kwargs: extra navfix.map_fix_both arguments (e.g. patch_sizes_m). When given, the patch
    size used is logged as v2_patch_m; when not, output is byte-identical to earlier runs."""
    cfg = SCENARIOS[name]
    rng = np.random.default_rng(seed)
    odo_rng = np.random.default_rng(seed + 1000)   # separate stream: v1 results stay reproducible
    odo, prev_p = None, None
    rows, t_frames = [], []
    sample_saved = False
    times = np.arange(0.0, loop.period_s, 1.0 / rate_hz)
    for i, t in enumerate(times):
        p, _v, r = loop.state(float(t))
        img, rinfo = render_frame(desert.world_tex, desert.world_dem, cam, p, r, rng=rng, step_m=step_m)
        off = prior_offset(cfg["prior"], float(t), rng)
        c_est = np.array([p[0] + off[0], p[1] + off[1], p[2] + BARO_BIAS_M + rng.normal(0, BARO_SIGMA_M)])
        r_est = perturb_attitude(r, ROLL_PITCH_SIGMA_DEG, YAW_SIGMA_DEG, rng)
        t0 = time.perf_counter()
        fix, v2 = map_fix_both(img, cam, c_est, r_est, desert.map_tex, desert.map_dem, **(fix_kwargs or {}))
        t_frames.append(time.perf_counter() - t0)
        if odo is None:
            odo = p[:2].copy()
        else:
            ang = ODO_YAW_DRIFT_RAD_PER_S * float(t)
            c_, s_ = math.cos(ang), math.sin(ang)
            d = (p[:2] - prev_p[:2]) * (1.0 + ODO_SCALE_ERR)
            odo = odo + np.array([c_ * d[0] - s_ * d[1], s_ * d[0] + c_ * d[1]]) \
                + odo_rng.normal(0.0, ODO_STEP_SIGMA_M, 2)
        prev_p = p.copy()
        v2_err = None if v2["est_xy"] is None else math.hypot(v2["est_xy"][0] - p[0], v2["est_xy"][1] - p[1])
        agl = p[2] - float(desert.world_dem.sample(np.array([p[0]]), np.array([p[1]]))[0])
        err = None if fix["est_xy"] is None else math.hypot(fix["est_xy"][0] - p[0], fix["est_xy"][1] - p[1])
        rows.append(dict(t=float(t), true_x=p[0], true_y=p[1], prior_x=c_est[0], prior_y=c_est[1],
                         prior_err_m=float(np.hypot(*off)), est_x=None if err is None else fix["est_xy"][0],
                         est_y=None if err is None else fix["est_xy"][1], err_m=err,
                         accepted=fix["accepted"], reason=fix["reason"] or "", correlation=fix["correlation"],
                         tilt_deg=tilt_deg(r), agl_m=agl, render_residual_m=rinfo["max_abs_residual_m"],
                         odo_x=float(odo[0]), odo_y=float(odo[1]), v2_reason=v2["reason"] or "",
                         v2_est_x=None if v2_err is None else v2["est_xy"][0],
                         v2_est_y=None if v2_err is None else v2["est_xy"][1], v2_err_m=v2_err,
                         **{f"v2_{k}": v2.get(k) for k in ("raw_std", "ncc_best", "ncc_second", "ncc_margin",
                                                           "agree_m", "phase_response")}))
        if fix_kwargs:
            rows[-1]["v2_patch_m"] = v2.get("patch_m")
        if not sample_saved and fix["accepted"] and i > 10:
            np.save(out_dir / "sample_frame.npy", img)
            sample_saved = True
    with open(out_dir / "frames.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows, t_frames


def metrics(rows, t_frames):
    acc = [r for r in rows if r["accepted"]]
    e = np.array([r["err_m"] for r in acc]) if acc else np.array([np.nan])
    rejected = {}
    for r in rows:
        if not r["accepted"]:
            rejected[r["reason"]] = rejected.get(r["reason"], 0) + 1
    return dict(
        frames=len(rows), accepted=len(acc), acceptance_rate=len(acc) / len(rows),
        accepted_error_m=dict(median=float(np.median(e)), p95=float(np.percentile(e, 95)), max=float(e.max())),
        false_fix_rate_over_5m=float(np.mean(e > 5.0)) if acc else None,
        false_fix_rate_over_10m=float(np.mean(e > 10.0)) if acc else None,
        prior_error_m=dict(median=float(np.median([r["prior_err_m"] for r in rows])),
                           max=float(max(r["prior_err_m"] for r in rows))),
        rejected_by_reason=rejected,
        fix_time_s=dict(median=float(np.median(t_frames)), max=float(np.max(t_frames))),
        max_tilt_deg=float(max(r["tilt_deg"] for r in rows)),
        min_agl_m=float(min(r["agl_m"] for r in rows)),
        max_render_residual_m=float(max(r["render_residual_m"] for r in rows)),
    )


def plot(name, rows, desert, out_dir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    acc = [r for r in rows if r["accepted"]]
    rej = [r for r in rows if not r["accepted"]]
    fig, ax = plt.subplots(2, 2, figsize=(13, 11))
    m = desert.map_tex
    ext = [0, m.extent_m, 0, m.extent_m]
    ax[0, 0].imshow(m.data, cmap="gray", origin="lower", extent=ext)
    ax[0, 0].plot([r["true_x"] for r in rows], [r["true_y"] for r in rows], "c-", lw=1, label="truth")
    sc = ax[0, 0].scatter([r["est_x"] for r in acc], [r["est_y"] for r in acc],
                          c=[r["err_m"] for r in acc], cmap="RdYlGn_r", vmin=0, vmax=10, s=10, label="accepted fix")
    ax[0, 0].scatter([r["true_x"] for r in rej], [r["true_y"] for r in rej], marker="x", c="k", s=14, label="rejected")
    fig.colorbar(sc, ax=ax[0, 0], label="fix error (m)")
    ax[0, 0].set_title(f"{name}: onboard map, truth and fixes")
    ax[0, 0].legend(loc="lower right", fontsize=8)
    ax[0, 0].set_xlabel("east (m)"); ax[0, 0].set_ylabel("north (m)")

    ax[0, 1].plot([r["t"] for r in rows], [r["prior_err_m"] for r in rows], color="0.6", lw=1, label="prior error")
    ax[0, 1].scatter([r["t"] for r in acc], [r["err_m"] for r in acc], s=8, c="tab:green", label="accepted fix error")
    ax[0, 1].scatter([r["t"] for r in rej if r["err_m"] is not None], [r["err_m"] for r in rej if r["err_m"] is not None],
                     s=8, c="tab:red", marker="x", label="rejected fix error")
    ax[0, 1].set_yscale("symlog", linthresh=1)
    ax[0, 1].set_xlabel("time (s)"); ax[0, 1].set_ylabel("horizontal error (m)")
    ax[0, 1].set_title("error over the loop"); ax[0, 1].legend(fontsize=8)

    if acc:
        e = np.sort([r["err_m"] for r in acc])
        ax[1, 0].plot(e, np.arange(1, len(e) + 1) / len(e))
    ax[1, 0].set_xscale("log"); ax[1, 0].set_xlabel("accepted fix error (m)"); ax[1, 0].set_ylabel("fraction")
    ax[1, 0].set_title("CDF of accepted fix error"); ax[1, 0].grid(True, which="both", alpha=0.3)

    have = [r for r in rows if r["correlation"] is not None and r["err_m"] is not None]
    ax[1, 1].scatter([r["correlation"] for r in have], [r["err_m"] for r in have],
                     c=["tab:green" if r["accepted"] else "tab:red" for r in have], s=8)
    ax[1, 1].axvline(0.35, color="k", ls="--", lw=1, label="accept threshold 0.35")
    ax[1, 1].set_yscale("symlog", linthresh=1)
    ax[1, 1].set_xlabel("correlation (matcher confidence)"); ax[1, 1].set_ylabel("error (m)")
    ax[1, 1].set_title("does confidence predict error?"); ax[1, 1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out_dir / "s0_summary.png", dpi=110)
    plt.close(fig)

    if (out_dir / "sample_frame.npy").exists():
        img = np.load(out_dir / "sample_frame.npy")
        fig, ax = plt.subplots(figsize=(6.4, 4.8))
        ax.imshow(img, cmap="gray", vmin=0, vmax=255)
        ax.set_title(f"{name}: simulated down-camera frame (top = nose)")
        ax.axis("off")
        fig.tight_layout(); fig.savefig(out_dir / "sample_frame.png", dpi=100); plt.close(fig)
        (out_dir / "sample_frame.npy").unlink()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenarios", nargs="+", default=list(SCENARIOS))
    ap.add_argument("--rate", type=float, default=2.0)
    ap.add_argument("--out", default=str(HERE.parent.parent / "results" / "s0"))
    args = ap.parse_args()
    out_root = Path(args.out)
    cam = Camera()
    deserts = {}
    summary = dict(camera=asdict(cam), noise=dict(baro_bias_m=BARO_BIAS_M, baro_sigma_m=BARO_SIGMA_M,
                                                  roll_pitch_sigma_deg=ROLL_PITCH_SIGMA_DEG,
                                                  yaw_sigma_deg=YAW_SIGMA_DEG),
                   source_sha256={f.name: sha256(f) for f in sorted(HERE.glob("*.py"))},
                   matcher_source="visual-slam-gnss-denied corridor_benchmark/localize.py @ b792c23, copied unchanged",
                   scenarios={})
    for name in args.scenarios:
        kind = SCENARIOS[name]["desert"]
        if kind not in deserts:
            t0 = time.perf_counter()
            deserts.clear()  # keep one desert in memory at a time (8 GB machine)
            deserts[kind] = build_site(kind)
            print(f"built {kind} desert in {time.perf_counter() - t0:.1f} s")
        desert = deserts[kind]
        out_dir = out_root / name
        out_dir.mkdir(parents=True, exist_ok=True)
        loop = loop_for(desert)
        step = REAL_RAY_STEP_M if isinstance(desert, KelsoSite) else None
        t0 = time.perf_counter()
        rows, tf = run(name, desert, loop, cam, args.rate, out_dir, step_m=step)
        met = metrics(rows, tf)
        met["desert"] = desert.summary()
        met["loop"] = dict(length_m=loop.length_m, period_s=loop.period_s, params=asdict(loop.p))
        met["wall_time_s"] = time.perf_counter() - t0
        (out_dir / "metrics.json").write_text(json.dumps(met, indent=2))
        plot(name, rows, desert, out_dir)
        summary["scenarios"][name] = {k: met[k] for k in ("frames", "acceptance_rate", "accepted_error_m",
                                                          "false_fix_rate_over_5m", "false_fix_rate_over_10m",
                                                          "prior_error_m", "rejected_by_reason",
                                                          "min_agl_m", "max_tilt_deg")}
        summary["scenarios"][name]["anticheat_correlation"] = met["desert"]["anticheat_correlation"]
        print(f"{name}: {json.dumps(summary['scenarios'][name])}")
    path = out_root / "summary.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    old.setdefault("scenarios", {}).update(summary["scenarios"])
    summary["scenarios"] = old["scenarios"]
    path.write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
