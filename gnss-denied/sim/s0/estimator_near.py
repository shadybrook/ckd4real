"""EXPERIMENT, copy of estimator.py plus near_m (results/near/PASS_MARKS.md); merged into it only if the marks are met. Causal navigation filter: VIO odometry + map fixes, with innovation gating and a protection level.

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

from lost import STRIP_M, Loss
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
    conflict: bool = False             # remember rejected matches, see Conflict
    conflict_step_m: float = 80.0      # fixes this far apart count as independent ground
    conflict_ratio: float = 3.0        # rejected evidence must outweigh accepted by this to take over
    remember: bool = False             # unconfirmed matches count as evidence too, see Conflict.remember
    unproven_ratio: float = 0.0        # > 0: conflict_ratio as long as NO story was ever accepted. Nothing is trusted yet, so waiting is
                                       # safe; once a story was trusted and is contradicted, conflict_ratio applies, to recover fast
    story_ages: int = 0                # 1, 2: a rival story is refused only while the odometry can tell it from the accepted one, see Conflict.tells_apart (two tries, results/stories/PASS_MARKS.md)
    skeptic: float = 0.0               # extra independent patches needed per barren patch flown, see Skeptic
    skeptic_window_s: float = 120.0
    anchor_gate: float = 0.0           # > 0: compare with copies that stopped listening to fixes, see Anchors
    anchor_every_s: float = 10.0
    anchor_max_s: float = 60.0
    anchor_floor_m: float = 1.5        # fix errors are correlated (the map bends), the filter's covariance does not know: added to the test
    anchor_vio_mps: float = 0.0        # constant VIO velocity error the test allows for; it adds up over a copy's age, the covariance does not know
    anchor_exact: str = ""             # "spread" or "bounded": instead of anchor_vio_mps x age, allow for what that error really does to filter and copy (Drift), see Anchors.check
    anchor_wander: tuple = ()          # (heading, deg, and scale, per square root of a second) VIO's wander the test allows for, where it is more than the filter's own; needs anchor_exact
    anchor_doubt: float = 0.0          # > 0: from this chi-square up to anchor_gate no alarm, but the protection level reaches from the copies in doubt, see Anchors.doubt
    anchor_doubt_wander: bool = True   # False: the doubt does not allow for anchor_wander (stricter), only the alarm does
    anchor_pl_k: float = 0.0           # > 0: the protection level reaches from every copy, see Anchors.reach
    anchor_patches: int = 3            # after an alarm the disowned story needs conflict_ratio times this many patches to come back
    pl_vio_mps: float = 0.0            # > 0: a constant VIO velocity error of this size is carried through the filter into the protection level, see Drift
    pl_vio_age_mps: float = 0.0        # > 0: the simple form instead: this times the time since the last used fix
    near_m: float = 0.0                # > 0: a match the gate finds too weak counts all the same, while the position is trusted, if it lies this close to where the filter expects it. It keeps trust, it never makes it (results/near/PASS_MARKS.md)
    near_margin: float = 0.03          # what such a match still needs over the runner-up,
    near_best: float = 0.1             # and as a peak
    near_sigma_m: float = 1.5          # and how well it is believed: measured on VER-1 to -4, 2.14 m per axis against 1.91 m for matches that pass the gate, so 1.4 m where those count as 1 m (first try: 3 m, assumed)
    near_pairs_s: float = 10.0         # it needs a partner: another such match within this time that agrees within near_agree_m (odometry removed), at least near_step_m of ground away
    near_agree_m: float = 4.0
    near_step_m: float = 20.0
    near_longest_s: float = 60.0       # after this long without a match that passes the gate on its own, weak ones no longer count
    way_back: bool = False              # listen to the way back (found_fix), results/recovery/THIRD.md
    strips: str = ""                   # "S1" or "S2": listen to strips of ground (strip_fix). They move the position but never make it trusted; S2 ignores them while trusted; S3: nor do they prolong trust
    tilt_white_deg: float = 0.5        # plus the same size again, fresh every frame
    yaw_white_deg: float = 2.0

    def as_dict(self):
        return asdict(self)


def strip_fix(f):
    """A strip's fix (seq_fuse.to_channel): position and its sensitivity to roll, pitch, heading and height, or None. It has its own channel, the text
    "strip:" + 10 numbers in the column reason, so it is never mistaken for a single match and a wrong single match never inherits its sensitivity."""
    r = f.get("reason")
    if f["v2_reason"] == "map_uncertified" or not isinstance(r, str) or not r.startswith("strip:"):
        return None
    v = np.array([float(q) for q in r[6:].split()])
    return v[:2], v[2:].reshape(2, 4)


def found_fix(f):
    """The way back (way_back.WayBack): two strips of 400 m that share no ground name the same place. Channel "found:" + 10 numbers, as strip_fix."""
    r = f.get("reason"); return None if not isinstance(r, str) or not r.startswith("found:") else strip_fix(dict(f, reason="strip:" + r[6:]))


def hear_found(cfg, f, s, P, H, rival, doubt):
    """The position is where the strips say, 5 m (1 sigma) wide, so not trusted: that still takes single matches. What was believed while lost is dropped; the strips' ten patches count as the new story's ground, and the ground as one that matches."""
    z, sens = found_fix(f); H[:, 4:] = sens; s, P = s.copy(), P.copy(); s[0:2] = s[0:2] + (z - H @ s); P[0:2, :] = 0.0; P[:, 0:2] = 0.0; P[0, 0] = P[1, 1] = cfg.acquire_sigma_m ** 2
    if rival:
        rival.trusted, rival.suspects, rival.n_t, rival.last_t, rival.n_s, rival.last_s, rival.reach, rival.owed = [], [], 10, None, 0, None, 0.0, 0
    if doubt:
        doubt.barren, doubt.hit = [], True
    return s, P


def hear_strip(cfg, f, s, P, H, white, rival, heard, sigma_fix):
    """Strips help, but do not vouch: no witness for single matches, no "ground that matches" for the Skeptic, and no trust: whatever they do while
    the system is not healthy, it stays not healthy (results/strips/PASS_MARKS.md). Shared by run_filter and px4/online.py. Returns s, P, used, reason, heard."""
    z, sens = strip_fix(f)
    t, odo = f["t"], (f["odo_x"], f["odo_y"])
    match = (t, z[0], z[1], *odo)
    heard = [h for h in heard if t - h[0] <= cfg.confirm_window_s]
    witness = confirmed(z, odo, heard, cfg)
    heard.append(match)
    H[:, 4:] = sens
    nu = z - H @ s
    S = H @ P @ H.T + np.eye(2) * sigma_fix ** 2 + sens @ white @ sens.T
    d2 = float(nu @ np.linalg.solve(S, nu))
    before = float(np.linalg.eigvalsh(P[0:2, 0:2]).max())
    unhealthy = cfg.pl_k * math.sqrt(before) + cfg.map_bias_bound_m >= cfg.healthy_pl_m
    if cfg.strips == "S2" and not unhealthy:
        return s, P, False, "strip_idle", heard
    if d2 >= cfg.chi2_gate or rival.suspicious(match) or (unhealthy and rival.contradicts(match)):
        if rival.reject(match, float(np.hypot(*nu))):
            rival.take_over()
            s = s.copy()
            s[0:2] = s[0:2] + nu
            P[0:2, :] = 0.0; P[:, 0:2] = 0.0
            P[0, 0] = P[1, 1] = cfg.acquire_sigma_m ** 2
        return s, P, False, "innovation_gate" if d2 >= cfg.chi2_gate else "suspect", heard
    if unhealthy and not witness:
        rival.remember(match)
        return s, P, False, "unconfirmed", heard
    K = P @ H.T @ np.linalg.inv(S)
    s = s + K @ nu
    P = (np.eye(len(s)) - K @ H) @ P
    P = 0.5 * (P + P.T)
    if unhealthy:
        need = 1.001 * max(cfg.healthy_pl_m - cfg.map_bias_bound_m, 0.0) / cfg.pl_k
        P[0:2, 0:2] += np.eye(2) * max(need ** 2 - float(np.linalg.eigvalsh(P[0:2, 0:2]).max()), 0.0)
        rival.remember(match)
    elif cfg.strips == "S3":                                      # nor does it prolong trust: the level goes on growing as if the strip had not been
        P[0:2, 0:2] += np.eye(2) * max(before - float(np.linalg.eigvalsh(P[0:2, 0:2]).max()), 0.0)
        rival.remember(match)
    else:
        rival.accept(match)
    return s, P, True, None, heard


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


class Skeptic:
    """How much proof a match needs, given how the ground has treated the matcher lately.

    Where most patches match, a match is probably right. After a stretch where nothing matched, a sudden
    confident match is less credible. So when the system is not healthy, the current run of mutually
    agreeing matches must cover 2 + skeptic x (barren patches in the last skeptic_window_s) independent
    patches, each >= confirm_step_m apart. A barren patch is confirm_step_m of travel without one match."""

    def __init__(self, cfg):
        self.cfg, self.run, self.n, self.last, self.barren, self.mark, self.hit = cfg, [], 0, None, [], None, False

    def fly(self, t, ox, oy):
        if self.mark is None:
            self.mark = (ox, oy)
        if math.hypot(ox - self.mark[0], oy - self.mark[1]) >= self.cfg.confirm_step_m:
            if not self.hit:
                self.barren.append(t)
            self.mark, self.hit = (ox, oy), False

    def match(self, m):
        t, zx, zy, ox, oy = m
        self.hit = True
        self.run = [h for h in self.run if t - h[0] <= self.cfg.confirm_window_s]
        if not any(math.hypot((zx - h[1]) - (ox - h[3]), (zy - h[2]) - (oy - h[4])) < self.cfg.support_consistency_m
                   for h in self.run):
            self.run, self.n, self.last = [], 0, None                 # disagrees with the run: start a new one
        self.run.append(m)
        if self.last is None or math.hypot(ox - self.last[0], oy - self.last[1]) >= self.cfg.confirm_step_m:
            self.n, self.last = self.n + 1, (ox, oy)
        self.barren = [b for b in self.barren if t - b <= self.cfg.skeptic_window_s]
        return self.n >= 2 + self.cfg.skeptic * len(self.barren)


class Conflict:
    """Accepted and rejected matches as two rival stories about where the vehicle is.

    Without this, a wrong match that persists is rejected only until the filter's uncertainty has grown
    enough to let the SAME match in. Rules, none of which depends on how long a wrong match lasts:
      - a match that agrees (odometry removed) with rejected ones, and with no accepted one, is a suspect and
        stays rejected, however wide the gate has become;
      - while the latest evidence is a suspect, the protection level reaches at least to the suspect's
        position: the system may be right, but it may not claim to be. The next accepted fix ends this;
      - the suspect takes over only with conflict_ratio times the independent ground of the accepted story
        (at most 10 patches counted), so a filter that really is wrong can still recover."""

    def __init__(self, cfg):
        self.cfg, self.trusted, self.suspects, self.n_t, self.n_s, self.reach = cfg, [], [], 0, 0, 0.0
        self.last_t = self.last_s = None
        self.proven = False                               # has any story been accepted?
        self.owed, self.gap = 0, 0.0                      # cfg.story_ages: patches the new story still has to reach, metres between the two

    def agrees(self, m, group):
        t, zx, zy, ox, oy = m
        return any(t - h[0] <= self.cfg.confirm_window_s
                   and math.hypot((zx - h[1]) - (ox - h[3]), (zy - h[2]) - (oy - h[4])) < self.cfg.support_consistency_m
                   for h in group)

    def suspicious(self, m):
        return self.agrees(m, self.suspects) and not self.agrees(m, self.trusted) and not (self.cfg.story_ages and self.trusted and self.tells_apart(m)[0] is False)

    def tells_apart(self, m):
        """cfg.story_ages (results/stories/PASS_MARKS.md): (can the odometry tell the rival story from the accepted one?, metres between them). The accepted one is its last confirm_window_s of matches, however old. The test and
        its limit are the memory test's (memory.jump, LIMIT from S1's odometry spec)."""
        from memory import BIN_S, LIMIT, jump
        def table(group):
            b = {}
            for t, zx, zy, ox, oy in group:
                b.setdefault(int(t // BIN_S), []).append((t, ox, oy, zx - ox, zy - oy))
            return np.array([np.mean(v, axis=0) for v in b.values()])
        chi2, metres = jump(table(self.trusted), table([h for h in self.suspects if m[0] - h[0] <= self.cfg.confirm_window_s] + [m]))
        return bool(chi2 > LIMIT), metres

    def _far(self, m, last):
        return last is None or math.hypot(m[3] - last[3], m[4] - last[4]) >= self.cfg.conflict_step_m

    def accept(self, m):
        if self.cfg.story_ages and self.trusted and self.agrees(m, self.suspects) and not self.agrees(m, self.trusted):
            self.gap, self.owed = self.tells_apart(m)[1], self.n_t if self.cfg.story_ages == 1 else 0      # the new story moves the position; the level covers both places until it has the old one's ground
            self.trusted, self.suspects, self.n_t, self.last_t, self.n_s, self.last_s = self.suspects, [], self.n_s, self.last_s, 0, None
        self.trusted = [h for h in self.trusted if m[0] - h[0] <= self.cfg.confirm_window_s] + [m]
        self.reach, self.proven = 0.0, True
        if self._far(m, self.last_t):
            self.n_t, self.last_t = min(self.n_t + 1, 10), m
        if self.owed:
            self.reach, self.owed = (self.gap, self.owed) if self.n_t < self.owed else (0.0, 0)

    def remember(self, m):
        """An unconfirmed match (cfg.remember): too little independent ground to act on, but it happened. A hovering vehicle sees the
        same patch for minutes; forgetting that let a wrong match arriving later face no opposition (closed loop, 10 of 10 captured)."""
        self.trusted = [h for h in self.trusted if m[0] - h[0] <= self.cfg.confirm_window_s] + [m]
        if self._far(m, self.last_t):
            self.n_t, self.last_t = min(self.n_t + 1, 10), m

    def contradicts(self, m):
        """Recent evidence exists and this match agrees with none of it."""
        return any(m[0] - h[0] <= self.cfg.confirm_window_s for h in self.trusted) and not self.agrees(m, self.trusted) and not (self.cfg.story_ages == 2 and self.tells_apart(m)[0] is False)

    def reject(self, m, distance):
        """Returns True when the suspect story has earned a takeover."""
        if self.agrees(m, self.trusted):
            return False                                  # an outlier of the accepted story, not a rival
        if not self.agrees(m, self.suspects):
            self.n_s, self.last_s = 0, None               # a new rival starts from nothing
        self.suspects = [h for h in self.suspects if m[0] - h[0] <= self.cfg.confirm_window_s] + [m]
        self.reach = distance
        if self._far(m, self.last_s):
            self.n_s, self.last_s = self.n_s + 1, m
        ratio = self.cfg.unproven_ratio if self.cfg.unproven_ratio > 0 and not self.proven else self.cfg.conflict_ratio
        return self.n_s >= ratio * max(self.n_t, 1)

    def disown(self, t):
        """Anchors raised the alarm: the matches trusted lately become the rival story."""
        self.suspects = [h for h in self.trusted if t - h[0] <= self.cfg.support_window_s]
        self.trusted, self.n_t, self.last_t, self.n_s, self.last_s, self.owed = [], self.cfg.anchor_patches, None, 0, None, 0

    def take_over(self):
        self.trusted, self.suspects = self.suspects, []
        self.n_t, self.last_t, self.n_s, self.last_s, self.reach, self.owed = min(self.n_s, 10), self.last_s, 0, None, 0.0, 0


class Drift:
    """What a constant VIO velocity error does to the estimate, for the protection level.

    The covariance takes VIO's error as fresh noise in every step; a constant error adds up instead. The filter is linear, so its effect on
    the state is known exactly: B (states x 2 directions) goes through the same predictions and updates as the state's own error, with
    pl_vio_mps x dt added per step. Without fixes it grows with time; with fixes it settles where the filter lags behind, or where heading
    and scale have taken the error in (and are wrong as soon as the vehicle moves differently). The estimate itself is not touched."""

    def __init__(self, cfg, dim):
        self.v, self.v_age, self.in_pl = cfg.pl_vio_mps or (cfg.anchor_vio_mps if cfg.anchor_exact else 0.0), cfg.pl_vio_age_mps, cfg.pl_vio_mps > 0
        assert not (cfg.anchor_exact and cfg.pl_vio_mps > 0) or cfg.pl_vio_mps == cfg.anchor_vio_mps, "one VIO spec for both"
        self.B, self.age, self.copies = np.zeros((dim, 2)), 0.0, {}             # copies: the same for every anchor, by its time
        self.q = np.zeros(dim)                                                  # variance per second that VIO wanders more than the filter assumes
        if cfg.anchor_wander:
            th, k = cfg.anchor_wander
            self.q[2] = max(0.0, math.radians(th) ** 2 - math.radians(cfg.theta_rw_deg_per_sqrt_s) ** 2); self.q[3] = max(0.0, k ** 2 - cfg.scale_rw_per_sqrt_s ** 2)
        self.X, self.Xc = np.zeros((dim, dim)), {}                              # covariance from that alone: filter's; per copy: (filter with copy, copy's)

    def predict(self, F, dt, locked):
        """locked: this step was measured by the ground lock, not by VIO."""
        seconds, dt = dt, 0.0 if locked else dt
        self.B = F @ self.B; self.B[0:2] += np.eye(2) * self.v * dt; self.age += dt
        for q, (B, age) in self.copies.items():
            B = F @ B; B[0:2] += np.eye(2) * self.v * dt
            self.copies[q] = B, age + dt
        if self.q.any():
            step = lambda X: F @ X @ F.T + np.diag(self.q * seconds)
            self.X, self.Xc = step(self.X), {q: (step(a), step(b)) for q, (a, b) in self.Xc.items()}

    def used(self, K, H):
        self.B, self.age = self.B - K @ (H @ self.B), 0.0
        if self.q.any():
            self.through(np.eye(len(self.q)) - K @ H)

    def through(self, T):
        """The filter's error became T times itself; the copies' did not."""
        self.X, self.Xc = T @ self.X @ T.T, {q: (T @ a, b) for q, (a, b) in self.Xc.items()}

    def apart(self, q):
        """Between filter and the copy of time q: (M, M v is what a velocity error of v times the spec does; covariance from the wander the filter does not know)."""
        M = self.B[0:2] - self.copies[q][0][0:2]
        if not self.q.any():
            return M, np.zeros((2, 2))
        a, b = self.Xc[q]
        return M, (self.X - a - a.T + b)[0:2, 0:2]

    def restart(self, sens):
        """The position was taken from a fix: what is left of the error comes through the attitude states."""
        self.B, self.age = self.B.copy(), 0.0
        self.B[0:2] = -sens @ self.B[4:] if sens is not None else 0.0
        if self.q.any():
            T = np.eye(len(self.q)); T[0:2] = 0.0
            if sens is not None:
                T[0:2, 4:] = -sens
            self.through(T)

    def follow(self, anchors):
        self.copies = {q: self.copies.get(q, (self.B, self.age)) for q in anchors.t}
        self.Xc = {q: self.Xc.get(q, (self.X, self.X)) for q in anchors.t}

    def back_to(self, q):
        (self.B, self.age), self.copies = self.copies[q], {}
        self.X, self.Xc = self.Xc[q][1], {}

    def reach(self):
        """Metres added to the protection level: (exact form, simple form)."""
        return float(np.linalg.norm(self.B[0:2], 2)) if self.in_pl else 0.0, self.v_age * self.age

    @staticmethod
    def wanted(cfg):
        return cfg.pl_vio_mps > 0 or cfg.pl_vio_age_mps > 0 or (cfg.anchor_exact != "" and cfg.anchor_gate > 0)


def bounded_chi2(d, M, C):
    """Smallest (d - M v)' C^-1 (d - M v) over |v| <= 1 (M already carries the size of the error)."""
    W = np.linalg.inv(C); lam, U = np.linalg.eigh(M.T @ W @ M); g = U.T @ (M.T @ W @ d); lam = np.maximum(lam, 0.0)
    size = lambda mu: math.hypot(*(g / (lam + mu)))
    if lam[0] > 1e-12 and size(0.0) <= 1.0:
        mu = 0.0
    else:
        lo, hi = 1e-12, max(math.hypot(*g), 1e-9)                               # |v(hi)| <= 1
        for _ in range(50):
            mu = 0.5 * (lo + hi); lo, hi = (mu, hi) if size(mu) > 1.0 else (lo, mu)
        mu = hi
    r = d - M @ (U @ (g / (lam + mu)))
    return float(r @ W @ r)


class Anchors:
    """Copies of the filter that stopped listening to fixes 10, 20, ... s ago and flew on by odometry alone.

    One frame at a time, a wrong match that creeps away looks right: each step is small, and position, heading and scale give way. Against
    a copy from before the creep the steps add up. If the main filter and a copy are further apart than both covariances allow (chi-square
    > anchor_gate), the fixes since that copy are disowned: back to the copy, unhealthy, and the disowned story is a rival (Conflict)."""

    def __init__(self, cfg):
        self.cfg, self.t, self.s, self.P, self.stat, self.age = cfg, [], None, None, 0.0, 0.0
        self.unsure = []                                                        # times of the copies in doubt

    def predict(self, d, F, Q, decay):
        if self.t:
            S = self.s
            S[:, 0:2] += d - np.outer(S[:, 2], J @ d) - np.outer(S[:, 3], d)
            S[:, 4:] *= decay
            self.P = F @ self.P @ F.T + Q

    def check(self, t, s, P, drift=None):
        """The copy that disagrees too much, or None. Older copies are dropped, and with them creeps slower than they can show.

        A constant VIO velocity error v moves filter and copy apart by M v, M = B(filter) - B(copy) from Drift, heading and scale errors it caused included.
        anchor_exact "spread": M M' in the covariance, v being as likely as a normal error of that size; "bounded": the smallest chi-square over all |v| <= anchor_vio_mps."""
        self.stat, self.unsure = 0.0, []
        if not self.t:
            return None
        keep = [i for i, q in enumerate(self.t) if t - q <= self.cfg.anchor_max_s]
        self.t, self.s, self.P = [self.t[i] for i in keep], self.s[keep], self.P[keep]
        if not keep:
            return None
        D = s[0:2] - self.s[:, 0:2]
        C = self.P[:, 0:2, 0:2] - P[0:2, 0:2]
        exact, strict = self.cfg.anchor_exact, None
        chi2 = lambda C: (C[:, 1, 1] * D[:, 0] ** 2 - 2 * C[:, 0, 1] * D[:, 0] * D[:, 1] + C[:, 0, 0] * D[:, 1] ** 2) / (C[:, 0, 0] * C[:, 1, 1] - C[:, 0, 1] ** 2)
        extra = self.cfg.anchor_floor_m ** 2 + (0.0 if exact else self.cfg.anchor_vio_mps * (t - np.array(self.t))) ** 2 * np.ones(len(self.t))
        C = 0.5 * (C + C.transpose(0, 2, 1)) + np.eye(2) * extra[:, None, None]
        if exact:
            M, W = map(np.array, zip(*[drift.apart(q) for q in self.t]))
            if exact == "spread":
                C = C + M @ M.transpose(0, 2, 1)
            if not self.cfg.anchor_doubt_wander:
                strict = chi2(C)
            C = C + 0.5 * (W + W.transpose(0, 2, 1))
        q = chi2(C)
        if exact == "bounded" and q.max() > self.cfg.anchor_gate:
            q = np.array([bounded_chi2(D[k], M[k], C[k]) for k in range(len(q))])
        if self.cfg.anchor_doubt > 0:
            self.unsure = [self.t[k] for k in np.flatnonzero((q if strict is None else strict) > self.cfg.anchor_doubt)]
        i = int(np.argmax(q)); self.stat, self.age = float(q[i]), t - self.t[i]
        return i if q[i] > self.cfg.anchor_gate else None

    def keep(self, t, s, P):
        """Called while healthy, after a used fix."""
        if not self.t or t - self.t[-1] >= self.cfg.anchor_every_s:
            self.t = self.t + [t]
            self.s = s[None].copy() if self.s is None or not len(self.s) else np.concatenate([self.s, s[None]])
            self.P = P[None].copy() if self.P is None or not len(self.P) else np.concatenate([self.P, P[None]])

    def reach(self, s):
        """Solution separation, as in aviation integrity monitoring: if the fixes went wrong after copy i, that copy is still right within its
        own uncertainty, so the truth is no further from the main filter than the distance to the copy plus anchor_pl_k of the copy's sigmas."""
        if not self.t:
            return 0.0
        D = np.hypot(*(s[0:2] - self.s[:, 0:2]).T)
        return float((D + self.cfg.anchor_pl_k * np.sqrt(np.linalg.eigvalsh(self.P[:, 0:2, 0:2])[:, -1])).max())

    def doubt(self, s):
        """Too far from a copy to be sure, not far enough for an alarm: the truth may be at the copy, so the level reaches there and pl_k of the copy's sigmas further."""
        k = [self.t.index(q) for q in self.unsure if q in self.t]
        if not k:
            return 0.0
        D = np.hypot(*(s[0:2] - self.s[k, 0:2]).T)
        return float((D + self.cfg.pl_k * np.sqrt(np.linalg.eigvalsh(self.P[k][:, 0:2, 0:2])[:, -1])).max()) + self.cfg.map_bias_bound_m

    def back_to(self, i):
        """State of copy i, at least wide enough to be unhealthy."""
        s, P, need = self.s[i].copy(), self.P[i].copy(), (self.cfg.healthy_pl_m - self.cfg.map_bias_bound_m) / self.cfg.pl_k
        P[0:2, 0:2] += np.eye(2) * max(need, 1.0) ** 2
        self.t, self.s, self.P = [], None, None
        return s, P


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
    heard = []          # the same and the strips, witnesses for strips only
    innov = []          # used fixes: (nu nu^T, H P H^T) before the update, for covariance matching
    sigma_fix = cfg.sigma_fix_m
    rival = Conflict(cfg) if cfg.conflict else None
    doubt = Skeptic(cfg) if cfg.skeptic > 0 else None
    anchors = Anchors(cfg) if cfg.anchor_gate > 0 else None
    drift = Drift(cfg, dim) if Drift.wanted(cfg) else None
    out, prev = [], None
    nears, strong = [], -math.inf                         # near_m: the weak matches close by, time of the last match that passed the gate
    loss, clean = None, math.inf                          # odometry lost (lost.py): what is known during it, metres flown with odometry since
    for f in frames:
        t, lost = f["t"], bool(f.get("odo_lost"))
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
            if lost:                                      # the step is a guess (lost.bridge): widen as if no match came, let matches steer, trust nothing
                loss = loss or Loss(cfg, out[-1]["pl"] < cfg.healthy_pl_m, math.sqrt(float(np.linalg.eigvalsh(P[0:2, 0:2]).max())))
                P[0:2, 0:2] += np.eye(2) * loss.step(dt, rival)
                clean = 0.0
                if doubt:
                    doubt.run, doubt.n, doubt.last = [], 0, None
                if anchors:
                    anchors.t, anchors.s, anchors.P = [], None, None
            elif clean < math.inf:
                if loss:
                    loss, history, heard = None, [], []   # confirmation starts anew, suspects stay
                clean += float(np.hypot(*d))
            if anchors:
                anchors.predict(d, F, Q, a if cfg.attitude else 1.0)
            if drift:
                drift.predict(F, dt, f.get("odo_locked", False))
        prev = f
        ok, reason = stage1(f, gate_cfg)
        used = False
        if ok:
            strong = t
        elif cfg.near_m > 0 and not lost and reason in ("weak_peak", "not_distinct") and out and out[-1]["pl"] < cfg.healthy_pl_m and t - strong <= cfg.near_longest_s and f["v2_ncc_best"] >= cfg.near_best and f["v2_ncc_margin"] >= cfg.near_margin:
            z, sens = np.array([f["v2_est_x"], f["v2_est_y"]]), np.array([float(f[c]) for c in FIX_FIELDS]).reshape(2, 4); H[:, 4:] = sens; nu = z - H @ s
            if float(np.hypot(*nu)) < cfg.near_m:
                nears = [h for h in nears if t - h[0] <= cfg.near_pairs_s]; pair = any(math.hypot(f["odo_x"] - h[3], f["odo_y"] - h[4]) >= cfg.near_step_m and math.hypot((z[0] - h[1]) - (f["odo_x"] - h[3]), (z[1] - h[2]) - (f["odo_y"] - h[4])) < cfg.near_agree_m for h in nears); nears.append((t, z[0], z[1], f["odo_x"], f["odo_y"]))
                S = H @ P @ H.T + np.eye(2) * max(cfg.near_sigma_m, sigma_fix) ** 2 + sens @ white @ sens.T
                if pair and float(nu @ np.linalg.solve(S, nu)) < cfg.chi2_gate:
                    K = P @ H.T @ np.linalg.inv(S); s = s + K @ nu; P = (np.eye(dim) - K @ H) @ P; P = 0.5 * (P + P.T); used, reason = True, "near"
                    if drift:
                        drift.used(K, H)
        if doubt:
            doubt.fly(t, f["odo_x"], f["odo_y"])
        if lost:
            if ok and loss:
                nu, var = np.array([f["v2_est_x"], f["v2_est_y"]]) - s[0:2], sigma_fix ** 2
                if cfg.attitude:
                    sens = np.array([float(f[c]) for c in FIX_FIELDS]).reshape(2, 4)
                    nu, var = nu - sens @ s[4:], var + float(np.linalg.eigvalsh(sens @ white @ sens.T).max())
                gain = loss.weigh((t, f["v2_est_x"], f["v2_est_y"], f["odo_x"], f["odo_y"]), nu, var, rival, history)
                s[0:2] = s[0:2] + gain * nu
                if doubt and gain > 0:
                    doubt.hit = True
            ok, reason = False, "odometry_lost"
        if ok:
            z = np.array([f["v2_est_x"], f["v2_est_y"]])
            keep_s = max(cfg.support_window_s, cfg.confirm_window_s if cfg.confirm_step_m > 0 else 0.0)
            history = [h for h in history if t - h[0] <= keep_s]
            support = sum(1 for (ht, hx, hy, hox, hoy) in history
                          if t - ht <= cfg.support_window_s and math.hypot((z[0] - hx) - (f["odo_x"] - hox), (z[1] - hy) - (f["odo_y"] - hoy))
                          < cfg.support_consistency_m)
            confirm_ok = cfg.confirm_step_m <= 0 or confirmed(z, (f["odo_x"], f["odo_y"]), history, cfg)
            history.append((t, z[0], z[1], f["odo_x"], f["odo_y"]))
            heard.append(history[-1])
            if doubt:
                confirm_ok = doubt.match(history[-1]) and confirm_ok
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
            match = (t, z[0], z[1], f["odo_x"], f["odo_y"])
            if d2 >= cfg.chi2_gate or (rival and (rival.suspicious(match) or (cfg.remember and unhealthy and rival.contradicts(match)))):
                reason = "innovation_gate" if d2 >= cfg.chi2_gate else "suspect"
                if rival and rival.reject(match, float(np.hypot(*nu))):
                    rival.take_over()                     # start again from the rival story, unhealthy until confirmed
                    s[0:2] = s[0:2] + nu
                    P[0:2, :] = 0.0; P[:, 0:2] = 0.0
                    P[0, 0] = P[1, 1] = cfg.acquire_sigma_m ** 2
                    if drift:
                        drift.restart(H[:, 4:] if cfg.attitude else None)
            elif acquiring and support < 1:
                reason = "acquiring_no_support"
            elif unhealthy and not confirm_ok:
                reason = "unconfirmed"
                if rival and cfg.remember:
                    rival.remember(match)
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
                if drift:
                    drift.used(K, H)
                used, reason = True, None
                if rival:
                    rival.accept(match)
        elif cfg.strips and clean >= STRIP_M and strip_fix(f):
            s, P, used, reason, heard = hear_strip(cfg, f, s, P, H, white, rival, heard, sigma_fix)
        elif cfg.way_back and clean >= STRIP_M and found_fix(f):
            (s, P), reason, history, heard = hear_found(cfg, f, s, P, H, rival, doubt), "found", [], []
            if drift:
                drift.restart(H[:, 4:])
        if anchors:
            i = anchors.check(t, s, P, drift)
            if i is not None:
                if drift:
                    drift.back_to(anchors.t[i])
                (s, P), reason, used = anchors.back_to(i), "anchor_alarm", False
                history, heard = [], []
                if rival:
                    rival.disown(t)
            elif used and reason != "near" and cfg.pl_k * math.sqrt(float(np.linalg.eigvalsh(P[0:2, 0:2]).max())) + cfg.map_bias_bound_m < cfg.healthy_pl_m:
                anchors.keep(t, s, P)
            if drift:
                drift.follow(anchors)
        sigma = math.sqrt(float(np.linalg.eigvalsh(P[0:2, 0:2]).max()))
        pl = cfg.pl_k * sigma + cfg.map_bias_bound_m
        if rival and rival.reach > 0:
            pl = max(pl, rival.reach + cfg.pl_k * sigma_fix + cfg.map_bias_bound_m)
        if anchors and cfg.anchor_pl_k > 0:
            pl = max(pl, anchors.reach(s) + cfg.map_bias_bound_m)
        if anchors and cfg.anchor_doubt > 0:
            pl = max(pl, anchors.doubt(s))
        if drift:
            pl += sum(drift.reach())
        if lost:
            pl = max(pl, cfg.healthy_pl_m)                # no trust without odometry
        out.append(dict(est_x=float(s[0]), est_y=float(s[1]), sigma=sigma, pl=pl, bias=s[4:].tolist(),
                        used=used, reason=reason, theta_deg=math.degrees(s[2]), scale=float(s[3]),
                        sigma_fix=sigma_fix, **(dict(anchor_stat=anchors.stat, anchor_age=anchors.age) if anchors else {}),
                        **(dict(drift=drift.reach()) if drift else {})))
    return out
