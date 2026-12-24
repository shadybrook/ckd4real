"""Accept/reject decisions for matcher v2, applied to logged per-frame features.

Stage 1, per frame (distinctiveness):
    raw patch std  >= noise_floor_dn    there is signal above sensor noise
    ncc_best       >= ncc_best_min      the patch looks like the map somewhere
    ncc_margin     >= ncc_margin_min    and clearly more like one place than any other
    agree_m        <= agree_max_m       phase/ECC and NCC point to the same place
Stage 2, across frames (odometry consistency):
    A stage-1 candidate is accepted only if at least min_support earlier
    candidates from the last window_s seconds agree with it once the odometry
    (VIO) displacement between them is removed:
        |(fix_k - fix_j) - (odo_k - odo_j)| < consistency_m
    A lone wrong fix has no support. A constant map bias (a mis-registered
    map) cancels in the difference, so this gate cannot see it, and should not.
Stage 2 is causal: frame k uses frames before k only, so it can run in flight.
"""

from dataclasses import dataclass, asdict
import math


@dataclass(frozen=True)
class GateConfig:
    noise_floor_dn: float = 4.0
    ncc_best_min: float = 0.3
    ncc_margin_min: float = 0.05
    agree_max_m: float = 2.0
    consistency_m: float = 6.0
    window_s: float = 10.0
    min_support: int = 1
    second_margin_min: float = 0.0     # > 0: a weak peak or a small margin counts all the same if phase correlation agrees within second_agree_m and the margin is at least this
    second_agree_m: float = 2.0        # (results/second_opinion/PASS_MARKS.md)

    def as_dict(self):
        return asdict(self)


def stage1(f: dict, cfg: GateConfig):
    """f: logged v2 features for one frame (or a reason it never matched). Returns (pass, reason)."""
    if f.get("v2_reason"):
        return False, f["v2_reason"]
    if f["v2_raw_std"] < cfg.noise_floor_dn:
        return False, "below_noise_floor"
    if cfg.second_margin_min > 0 and f["v2_agree_m"] is not None and f["v2_agree_m"] <= cfg.second_agree_m and f["v2_ncc_margin"] >= cfg.second_margin_min:
        return True, None
    if f["v2_ncc_best"] < cfg.ncc_best_min:
        return False, "weak_peak"
    if f["v2_ncc_margin"] < cfg.ncc_margin_min:
        return False, "not_distinct"
    if f["v2_agree_m"] > cfg.agree_max_m:
        return False, "methods_disagree"
    return True, None


def apply_gates(frames: list, cfg: GateConfig) -> list:
    """frames: time-ordered dicts with t, v2_est_x/y, odo_x/y and stage-1 features.
    Returns one decision dict per frame: accepted, reason, support."""
    history = []   # stage-1 candidates: (t, fix_x, fix_y, odo_x, odo_y)
    out = []
    for f in frames:
        ok, reason = stage1(f, cfg)
        if not ok:
            out.append(dict(accepted=False, reason=reason, support=0))
            continue
        t, fx, fy, ox, oy = f["t"], f["v2_est_x"], f["v2_est_y"], f["odo_x"], f["odo_y"]
        history = [h for h in history if t - h[0] <= cfg.window_s]
        support = sum(1 for (_, hx, hy, hox, hoy) in history
                      if math.hypot((fx - hx) - (ox - hox), (fy - hy) - (oy - hoy)) < cfg.consistency_m)
        history.append((t, fx, fy, ox, oy))
        if support >= cfg.min_support:
            out.append(dict(accepted=True, reason=None, support=support))
        else:
            out.append(dict(accepted=False, reason="no_odometry_support", support=support))
    return out
