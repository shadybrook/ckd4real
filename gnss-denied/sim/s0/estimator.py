"""Causal navigation filter: VIO odometry + map fixes, with innovation gating and a protection level.

Why: the odometry-consistency gate (gates.py stage 2) only asks "does this fix agree with an
earlier fix?". A wrong match that repeats (stuck on the wrong place) agrees with itself, so the
S0 batch showed every such burst getting through. A filter asks "does this fix agree with where
the vehicle IS, given everything so far?". A stuck wrong match is far from the propagated state
on every frame, so it is rejected for as long as it lasts.

State s = [x, y, theta, k] (ENU metres, VIO heading error in rad, VIO scale error).
VIO reports increments d = (1 + k) R(theta) d_true + noise (typical VIO: yaw and scale drift).
To first order d_true = d - k d - theta J d, with J = [[0, -1], [1, 0]], so the model is linear:
    p_k = p_{k-1} + d - [J d, d] [theta, k]^T
theta and k are random walks. Map fixes measure p with sigma_fix per axis.

Gating, per stage-1 candidate (gates.stage1, unchanged thresholds):
    nu = z - p,  S = H P H^T + R,  accept if nu^T S^-1 nu < chi2_gate (2 dof, 99.9 %: 13.82)
While acquiring (position sigma > acquire_sigma_m) a fix must ALSO have odometry support from an
earlier stage-1 candidate (the stage-2 rule), because a wide gate alone would let the first
wrong fix in.
Protection level: pl = pl_k * sqrt(largest eigenvalue of the position covariance) + map_bias_bound_m.
With pl_k = 6 a Gaussian 2D error exceeds the first term with probability exp(-18) ~ 1.5e-8. The
second term is the map's own georeferencing error, which no fix and no gate can see (the 2018 Kelso
map is 3.5 m off): 6 m, NAIP's horizontal accuracy spec (also used in verify_kelso.py). Whether real
errors respect the PL is what the batch measures (misleading information = error > pl).

Every number below is set from the S0 models and the s0_v2 calibration run, before any batch run:
  sigma_fix 1.5 m   (v2 on `drift`: median radial error 1.4 m -> about 1.2 m per axis, rounded up)
  odometry 0.05 m per step + 1 % of the step (run_s0 ODO_STEP_SIGMA_M, ODO_SCALE_ERR)
  theta random walk 0.2 deg/sqrt(s) (run_s0's drift is 0.5 deg/min, about 1.5 deg over one loop)
"""

from dataclasses import dataclass, asdict
import math

import numpy as np

from gates import GateConfig, stage1

J = np.array([[0.0, -1.0], [1.0, 0.0]])
FIX_FIELDS = [f"fix_d{a}_d{b}" for a in "xy" for b in ("roll", "pitch", "yaw", "height")]   # attitude.FIELDS


@dataclass(frozen=True)
class FilterConfig:
    sigma_fix_m: float = 1.5
    odo_step_sigma_m: float = 0.05
    odo_rel_sigma: float = 0.01
    theta0_sigma_deg: float = 2.0
    theta_rw_deg_per_sqrt_s: float = 0.2
    scale0_sigma: float = 0.03
    scale_rw_per_sqrt_s: float = 0.001
    chi2_gate: float = 13.82
    acquire_sigma_m: float = 5.0
    support_window_s: float = 10.0
    support_consistency_m: float = 6.0
    pl_k: float = 6.0
    map_bias_bound_m: float = 6.0
    adapt_window: int = 0              # > 0: learn the fix noise from the last N used innovations
    sigma_fix_max_m: float = 5.0       # cap on the learned fix sigma (keeps the gate from opening wide)
    confirm_step_m: float = 0.0        # > 0: independent-ground confirmation, see confirmed()
    confirm_steps: int = 2             # agreeing earlier fixes needed at >= 1, 2, ... steps away
    confirm_window_s: float = 40.0
    healthy_pl_m: float = 15.0         # S1 alert limit: above it the system is "not healthy"
    attitude: bool = False             # estimate persistent attitude and height error, see run_filter
    tilt_sigma_deg: float = 0.5        # persistent roll/pitch error (S0 attitude spec)
    yaw_sigma_deg: float = 2.0         # persistent heading error (S0 attitude spec)
    height_sigma_m: float = 2.0        # persistent height error: baro bias + onboard DEM bias
    attitude_tau_s: float = 60.0       # how long an attitude error persists (first-order Gauss-Markov)
    tilt_white_deg: float = 0.5        # plus the same size again, fresh every frame
    yaw_white_deg: float = 2.0

    def as_dict(self):
        return asdict(self)


def confirmed(z, odo, history, cfg):
    """Does this fix agree with earlier ones over INDEPENDENT ground?

    Consecutive patches overlap, so a burst of agreeing fixes is one piece of evidence repeated. A
    patch is at most 80 m wide, so fixes taken >= 80 m apart share no ground. With confirm_step_m = 80
    and confirm_steps = 2, this fix needs agreeing earlier fixes >= 80 m and >= 160 m away: three
    non-overlapping patches. It cannot reject a wrong match that stays self-consistent for longer."""
    far = [math.hypot(odo[0] - hox, odo[1] - hoy) for (_, hx, hy, hox, hoy) in history
           if math.hypot((z[0] - hx) - (odo[0] - hox), (z[1] - hy) - (odo[1] - hoy)) < cfg.support_consistency_m]
    far = sorted(far)
    need, last = cfg.confirm_steps, 0.0
    for dist in far:
        if dist >= last + cfg.confirm_step_m:
            need, last = need - 1, last + cfg.confirm_step_m
            if need == 0:
                return True
    return False


def run_filter(frames, init_xy, init_sigma_m, cfg: FilterConfig = FilterConfig(),
               gate_cfg: GateConfig = GateConfig()):
    """frames: time-ordered dicts (evaluate_v2.load rows). Uses only odo_x/y, t, stage-1 features
    and v2_est_x/y; never truth. Returns one dict per frame: est_x, est_y, pl, sigma, used, reason.

    cfg.attitude adds four states: persistent roll, pitch, heading and height error. A fix then measures
    p + S b, where S (2 x 4, attitude.sensitivity) is how far each error moves a fix at the current
    attitude and height, computed onboard. When the vehicle turns, S turns with it, so a tilt error and
    a position error stop looking alike and b becomes observable. Until then the unknown b stays in the
    position covariance, so the protection level grows with height as it should."""
    s = np.array([init_xy[0], init_xy[1], 0.0, 0.0])
    P = np.diag([init_sigma_m ** 2, init_sigma_m ** 2, math.radians(cfg.theta0_sigma_deg) ** 2,
                 cfg.scale0_sigma ** 2])
    if cfg.attitude:
        b_var = np.array([math.radians(cfg.tilt_sigma_deg), math.radians(cfg.tilt_sigma_deg),
                          math.radians(cfg.yaw_sigma_deg), cfg.height_sigma_m]) ** 2
        white = np.diag([math.radians(cfg.tilt_white_deg) ** 2] * 2 + [math.radians(cfg.yaw_white_deg) ** 2, 0.0])
        s, P = np.concatenate([s, np.zeros(4)]), np.diag(np.concatenate([np.diag(P), b_var]))
    dim = len(s)
    H = np.zeros((2, dim)); H[0, 0] = H[1, 1] = 1.0
    R = np.eye(2) * cfg.sigma_fix_m ** 2
    q_th, q_k = math.radians(cfg.theta_rw_deg_per_sqrt_s) ** 2, cfg.scale_rw_per_sqrt_s ** 2
    history = []        # stage-1 candidates: (t, fx, fy, ox, oy)
    innov = []          # used fixes: (nu nu^T, H P H^T) before the update, for covariance matching
    sigma_fix = cfg.sigma_fix_m
    out, prev = [], None
    for f in frames:
        t = f["t"]
        if prev is not None:
            d = np.array([f["odo_x"] - prev["odo_x"], f["odo_y"] - prev["odo_y"]])
            dt = t - prev["t"]
            F = np.eye(dim)
            F[0:2, 2] = -(J @ d)
            F[0:2, 3] = -d
            s = s.copy()
            s[0:2] = s[0:2] + d - (J @ d) * s[2] - d * s[3]
            sig = cfg.odo_step_sigma_m + cfg.odo_rel_sigma * float(np.hypot(*d))
            Q = np.diag([sig ** 2, sig ** 2, q_th * dt, q_k * dt])
            if cfg.attitude:
                a = math.exp(-dt / cfg.attitude_tau_s)
                F[4:, 4:] *= a
                s[4:] = a * s[4:]
                Q = np.diag(np.concatenate([np.diag(Q), (1 - a * a) * b_var]))
            P = F @ P @ F.T + Q
        prev = f
        ok, reason = stage1(f, gate_cfg)
        used = False
        if ok:
            z = np.array([f["v2_est_x"], f["v2_est_y"]])
            keep_s = max(cfg.support_window_s, cfg.confirm_window_s if cfg.confirm_step_m > 0 else 0.0)
            history = [h for h in history if t - h[0] <= keep_s]
            support = sum(1 for (ht, hx, hy, hox, hoy) in history
                          if t - ht <= cfg.support_window_s and math.hypot((z[0] - hx) - (f["odo_x"] - hox), (z[1] - hy) - (f["odo_y"] - hoy))
                          < cfg.support_consistency_m)
            confirm_ok = cfg.confirm_step_m <= 0 or confirmed(z, (f["odo_x"], f["odo_y"]), history, cfg)
            history.append((t, z[0], z[1], f["odo_x"], f["odo_y"]))
            nu = z - s[0:2]
            R = np.eye(2) * sigma_fix ** 2
            geo = 0.0
            if cfg.attitude:
                sens = np.array([float(f[c]) for c in FIX_FIELDS]).reshape(2, 4)
                H[:, 4:] = sens
                nu = z - H @ s
                geo = sens @ white @ sens.T
                R = R + geo
            HPH = H @ P @ H.T
            S = HPH + R
            d2 = float(nu @ np.linalg.solve(S, nu))
            sigma_now = math.sqrt(float(np.linalg.eigvalsh(P[0:2, 0:2]).max()))
            acquiring = sigma_now > cfg.acquire_sigma_m
            unhealthy = cfg.pl_k * sigma_now + cfg.map_bias_bound_m >= cfg.healthy_pl_m
            if d2 >= cfg.chi2_gate:
                reason = "innovation_gate"
            elif acquiring and support < 1:
                reason = "acquiring_no_support"
            elif unhealthy and not confirm_ok:
                reason = "unconfirmed"
            else:
                if cfg.adapt_window > 0:
                    # Covariance matching: E[nu nu^T] = H P H^T + R, so R ~ mean(nu nu^T - H P H^T).
                    innov.append((np.outer(nu, nu), HPH + geo))
                    innov = innov[-cfg.adapt_window:]
                    if len(innov) >= 5:
                        r_hat = np.mean([a_ - b_ for a_, b_ in innov], axis=0)
                        var = max(float(np.trace(r_hat)) / 2.0, cfg.sigma_fix_m ** 2)
                        sigma_fix = min(math.sqrt(var), cfg.sigma_fix_max_m)
                K = P @ H.T @ np.linalg.inv(S)
                s = s + K @ nu
                P = (np.eye(dim) - K @ H) @ P
                P = 0.5 * (P + P.T)
                used, reason = True, None
        sigma = math.sqrt(float(np.linalg.eigvalsh(P[0:2, 0:2]).max()))
        pl = cfg.pl_k * sigma + cfg.map_bias_bound_m
        out.append(dict(est_x=float(s[0]), est_y=float(s[1]), sigma=sigma, pl=pl, bias=s[4:].tolist(),
                        used=used, reason=reason, theta_deg=math.degrees(s[2]), scale=float(s[3]),
                        sigma_fix=sigma_fix))
    return out
