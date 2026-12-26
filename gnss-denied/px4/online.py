"""The champion filter, one frame at a time. Same arithmetic, same order as estimator.run_filter, which wants a whole flight.

step() is run_filter's loop body, statement by statement; Conflict, Skeptic, confirmed and stage1 are the originals. test_online.py
proves the output is bit-identical on logged flights, natural and with stuck wrong matches. If estimator.py changes, that test fails.
predict_xy() is new: where the filter expects to be, used as the matcher's search centre. It changes nothing in the filter.
"""
import math
from dataclasses import replace

import numpy as np

from estimator import FIX_FIELDS, J, Anchors, Conflict, Drift, Skeptic, confirmed, found_fix, hear_found, hear_strip, strip_fix
from gates import stage1
from lost import STRIP_M, Bridge, Loss
import nav_system
from nav_system import FILTER, GATES

NAME = nav_system.NAME                                                          # flight.py writes it into every log
# systems before 2026-12-23 have no map_bound(): the certificate as it is
MAP_BOUND = getattr(nav_system, "map_bound", lambda m: float(m["map_bias_bound_m"]))


class OnlineFilter:
    def __init__(self, init_xy, init_sigma_m, map_info):
        self.cfg = cfg = replace(FILTER, map_bias_bound_m=MAP_BOUND(map_info))       # as nav_system.navigate
        self.certified = map_info["status"] == "certified"
        assert cfg.attitude and cfg.conflict and cfg.skeptic > 0
        s = np.array([init_xy[0], init_xy[1], 0.0, 0.0])
        P = np.diag([init_sigma_m ** 2, init_sigma_m ** 2, math.radians(cfg.theta0_sigma_deg) ** 2, cfg.scale0_sigma ** 2])
        self.b_var = np.array([math.radians(cfg.tilt_sigma_deg), math.radians(cfg.tilt_sigma_deg), math.radians(cfg.yaw_sigma_deg), cfg.height_sigma_m]) ** 2
        self.white = np.diag([math.radians(cfg.tilt_white_deg) ** 2] * 2 + [math.radians(cfg.yaw_white_deg) ** 2, 0.0])
        self.s, self.P = np.concatenate([s, np.zeros(4)]), np.diag(np.concatenate([np.diag(P), self.b_var]))
        self.H = np.zeros((2, 8)); self.H[0, 0] = self.H[1, 1] = 1.0
        self.q_th, self.q_k = math.radians(cfg.theta_rw_deg_per_sqrt_s) ** 2, cfg.scale_rw_per_sqrt_s ** 2
        self.history, self.heard, self.innov, self.sigma_fix = [], [], [], cfg.sigma_fix_m
        self.rival, self.doubt, self.prev = Conflict(cfg), Skeptic(cfg), None
        self.anchors = Anchors(cfg) if cfg.anchor_gate > 0 else None
        self.drift = Drift(cfg, 8) if Drift.wanted(cfg) else None
        self.bridge, self.loss, self.clean, self.pl = Bridge(), None, math.inf, None           # odometry lost (lost.py), as in run_filter

    def predict_xy(self, odo_x, odo_y, t=None, lost=False):
        """lost: this step of the odometry is not valid; t: the time of the frame, needed then."""
        if self.prev is None:
            return self.s[0:2].copy()
        off = self.bridge.ahead(t, odo_x, odo_y, lost)[1]
        d = np.array([odo_x + off[0] - self.prev["odo_x"], odo_y + off[1] - self.prev["odo_y"]])
        return self.s[0:2] + d - (J @ d) * self.s[2] - d * self.s[3]

    def step(self, f):
        cfg, s, P, H, rival, doubt = self.cfg, self.s, self.P, self.H, self.rival, self.doubt
        if not self.certified:
            f = dict(f, v2_reason="map_uncertified")
        f = self.bridge.step(f)
        t, prev, dim, lost = f["t"], self.prev, 8, bool(f.get("odo_lost"))
        if prev is not None:
            d = np.array([f["odo_x"] - prev["odo_x"], f["odo_y"] - prev["odo_y"]])
            dt = t - prev["t"]
            F = np.eye(dim)
            F[0:2, 2] = -(J @ d)
            F[0:2, 3] = -d
            s = s.copy()
            s[0:2] = s[0:2] + d - (J @ d) * s[2] - d * s[3]
            sig = cfg.odo_step_sigma_m + cfg.odo_rel_sigma * float(np.hypot(*d))
            Q = np.diag([sig ** 2, sig ** 2, self.q_th * dt, self.q_k * dt])
            a = math.exp(-dt / cfg.attitude_tau_s)
            F[4:, 4:] *= a
            s[4:] = a * s[4:]
            Q = np.diag(np.concatenate([np.diag(Q), (1 - a * a) * self.b_var]))
            P = F @ P @ F.T + Q
            if lost:                                      # as in run_filter
                self.loss = self.loss or Loss(cfg, self.pl < cfg.healthy_pl_m, math.sqrt(float(np.linalg.eigvalsh(P[0:2, 0:2]).max())))
                P[0:2, 0:2] += np.eye(2) * self.loss.step(dt, rival)
                self.clean = 0.0
                doubt.run, doubt.n, doubt.last = [], 0, None
                if self.anchors:
                    self.anchors.t, self.anchors.s, self.anchors.P = [], None, None
            elif self.clean < math.inf:
                if self.loss:
                    self.loss, self.history, self.heard = None, [], []
                self.clean += float(np.hypot(*d))
            if self.anchors:
                self.anchors.predict(d, F, Q, a)
            if self.drift:
                self.drift.predict(F, dt, f.get("odo_locked", False))
        self.prev = f
        ok, reason = stage1(f, GATES)
        used = False
        doubt.fly(t, f["odo_x"], f["odo_y"])
        if lost:
            if ok and self.loss:
                sens = np.array([float(f[c]) for c in FIX_FIELDS]).reshape(2, 4)
                nu, var = np.array([f["v2_est_x"], f["v2_est_y"]]) - s[0:2] - sens @ s[4:], self.sigma_fix ** 2 + float(np.linalg.eigvalsh(sens @ self.white @ sens.T).max())
                gain = self.loss.weigh((t, f["v2_est_x"], f["v2_est_y"], f["odo_x"], f["odo_y"]), nu, var, rival, self.history)
                s[0:2] = s[0:2] + gain * nu
                if gain > 0:
                    doubt.hit = True
            ok, reason = False, "odometry_lost"
        if ok:
            z = np.array([f["v2_est_x"], f["v2_est_y"]])
            keep_s = max(cfg.support_window_s, cfg.confirm_window_s if cfg.confirm_step_m > 0 else 0.0)
            self.history = [h for h in self.history if t - h[0] <= keep_s]
            support = sum(1 for (ht, hx, hy, hox, hoy) in self.history
                          if t - ht <= cfg.support_window_s and math.hypot((z[0] - hx) - (f["odo_x"] - hox), (z[1] - hy) - (f["odo_y"] - hoy))
                          < cfg.support_consistency_m)
            confirm_ok = cfg.confirm_step_m <= 0 or confirmed(z, (f["odo_x"], f["odo_y"]), self.history, cfg)
            self.history.append((t, z[0], z[1], f["odo_x"], f["odo_y"]))
            self.heard.append(self.history[-1])
            confirm_ok = doubt.match(self.history[-1]) and confirm_ok
            R = np.eye(2) * self.sigma_fix ** 2
            sens = np.array([float(f[c]) for c in FIX_FIELDS]).reshape(2, 4)
            H[:, 4:] = sens
            nu = z - H @ s
            geo = sens @ self.white @ sens.T
            R = R + geo
            HPH = H @ P @ H.T
            S = HPH + R
            d2 = float(nu @ np.linalg.solve(S, nu))
            sigma_now = math.sqrt(float(np.linalg.eigvalsh(P[0:2, 0:2]).max()))
            acquiring = sigma_now > cfg.acquire_sigma_m
            unhealthy = cfg.pl_k * sigma_now + cfg.map_bias_bound_m >= cfg.healthy_pl_m
            match = (t, z[0], z[1], f["odo_x"], f["odo_y"])
            if d2 >= cfg.chi2_gate or rival.suspicious(match) or (cfg.remember and unhealthy and rival.contradicts(match)):
                reason = "innovation_gate" if d2 >= cfg.chi2_gate else "suspect"
                if rival.reject(match, float(np.hypot(*nu))):
                    rival.take_over()
                    s[0:2] = s[0:2] + nu
                    P[0:2, :] = 0.0; P[:, 0:2] = 0.0
                    P[0, 0] = P[1, 1] = cfg.acquire_sigma_m ** 2
                    if self.drift:
                        self.drift.restart(H[:, 4:])
            elif acquiring and support < 1:
                reason = "acquiring_no_support"
            elif unhealthy and not confirm_ok:
                reason = "unconfirmed"
                if cfg.remember:
                    rival.remember(match)
            else:
                if cfg.adapt_window > 0:
                    self.innov.append((np.outer(nu, nu), HPH + geo))
                    self.innov = self.innov[-cfg.adapt_window:]
                    if len(self.innov) >= 5:
                        r_hat = np.mean([a_ - b_ for a_, b_ in self.innov], axis=0)
                        var = max(float(np.trace(r_hat)) / 2.0, cfg.sigma_fix_m ** 2)
                        self.sigma_fix = min(math.sqrt(var), cfg.sigma_fix_max_m)
                K = P @ H.T @ np.linalg.inv(S)
                s = s + K @ nu
                P = (np.eye(dim) - K @ H) @ P
                P = 0.5 * (P + P.T)
                if self.drift:
                    self.drift.used(K, H)
                used, reason = True, None
                rival.accept(match)
        elif cfg.strips and self.clean >= STRIP_M and strip_fix(f):
            s, P, used, reason, self.heard = hear_strip(cfg, f, s, P, H, self.white, rival, self.heard, self.sigma_fix)
        elif cfg.way_back and self.clean >= STRIP_M and found_fix(f):
            (s, P), reason, self.history, self.heard = hear_found(cfg, f, s, P, H, rival, doubt), "found", [], []
            if self.drift:
                self.drift.restart(H[:, 4:])
        if self.anchors:
            i = self.anchors.check(t, s, P, self.drift)
            if i is not None:
                if self.drift:
                    self.drift.back_to(self.anchors.t[i])
                (s, P), reason, used = self.anchors.back_to(i), "anchor_alarm", False
                self.history, self.heard = [], []
                rival.disown(t)
            elif used and cfg.pl_k * math.sqrt(float(np.linalg.eigvalsh(P[0:2, 0:2]).max())) + cfg.map_bias_bound_m < cfg.healthy_pl_m:
                self.anchors.keep(t, s, P)
            if self.drift:
                self.drift.follow(self.anchors)
        self.s, self.P = s, P
        sigma = math.sqrt(float(np.linalg.eigvalsh(P[0:2, 0:2]).max()))
        pl = cfg.pl_k * sigma + cfg.map_bias_bound_m
        if rival.reach > 0:
            pl = max(pl, rival.reach + cfg.pl_k * self.sigma_fix + cfg.map_bias_bound_m)
        if self.anchors and cfg.anchor_pl_k > 0:
            pl = max(pl, self.anchors.reach(s) + cfg.map_bias_bound_m)
        if self.anchors and cfg.anchor_doubt > 0:
            pl = max(pl, self.anchors.doubt(s))
        if self.drift:
            pl += sum(self.drift.reach())
        if lost:
            pl = max(pl, cfg.healthy_pl_m)                # no trust without odometry
        self.pl = pl
        return dict(est_x=float(s[0]), est_y=float(s[1]), sigma=sigma, pl=pl, bias=s[4:].tolist(), used=used, reason=reason,
                    theta_deg=math.degrees(s[2]), scale=float(s[3]), sigma_fix=self.sigma_fix,
                    **(dict(anchor_stat=self.anchors.stat, anchor_age=self.anchors.age) if self.anchors else {}),
                    **(dict(drift=self.drift.reach()) if self.drift else {}))
