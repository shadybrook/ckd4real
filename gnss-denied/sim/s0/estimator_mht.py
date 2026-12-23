"""Multi-hypothesis navigation filter: every match may be right or wrong, and the protection level covers both.

Why: estimator.run_filter keeps ONE story. It decides per match (gate, conflict memory, doubt) and, once a
wrong match is in, is certain of it. Here a small bank of Kalman filters keeps every story that is still
plausible, each with a probability, and the protection level (PL) reaches over all of them until less than
`risk` probability is left outside. It also uses the matches the hard gates throw away: a weak match is
evidence too, worth as much as weak matches have been worth on natural dev flights.

State per hypothesis (same as estimator.py with attitude=True):
    [x, y, VIO heading error, VIO scale error, roll, pitch, heading, height error]
Each match z splits every hypothesis in two:
    RIGHT   Kalman update; weight x P(right) N(z; H s, S)
    WRONG   no update;     weight x P(wrong) [ P(same false place as before) N(z; s + offset, .) + P(new) / A ]
A = the matcher's search window. A wrong match that repeats is therefore explained by ONE wrong run at a cost
that does not grow with every frame: agreeing with itself is not proof.

Where P(right) comes from:
  - weak match (margin below the frozen gate): a table, right rate against the runner-up margin, measured on
    natural dev flights for good, poor and barren ground. Which kind of ground this is gets inferred in
    flight, per hypothesis, from how its matches turn out.
  - confident match: P(wrong) = lam / (lam + r). lam = confident wrong matches per 80 m of new ground. None
    was seen in about 1300 such patches on certified dev maps, so 95 % confidence says lam < 0.0023. r = how many
    patches gave a confident right match lately. Where most ground matches, a match is credible; after barren
    ground the same match is less so. This replaces `doubt` by its Bayesian form.
How long a wrong run lasts: matches on overlapping ground repeat (correlation length corr_m). Beyond that a
wrong run is either short (needs overlapping ground) or, with prior share `long_share`, persistent: a moved dune
field or a crop pattern that is wrong everywhere. The second kind is never refuted by length alone, so the
rule does not depend on how long a wrong match is assumed to last.

Protection level: max over the kept hypotheses of |offset from the best| + k sigma, + map bound. k = 6 for a
certain hypothesis (as in estimator.py) and shrinks with its probability, 0 at `risk`.
"""

from dataclasses import dataclass, asdict
import math

import numpy as np

from estimator import FIX_FIELDS, J

# Natural dev flights: P(right) of a weak match by margin over the runner-up. Rows: barren, poor (the worst
# certified dev site, kelso_dunes, rounded down), good (chandler, central_valley, ozarks, rounded down).
MARGINS = np.array([0.0025, 0.0075, 0.015, 0.025, 0.035, 0.05, 0.07, 0.09, 0.125])
P_RIGHT = np.array([[0.03, 0.04, 0.08, 0.15, 0.25, 0.35, 0.50, 0.60, 0.70],
                    [0.13, 0.20, 0.32, 0.42, 0.60, 0.70, 0.83, 0.86, 0.94],
                    [0.16, 0.35, 0.65, 0.90, 0.97, 0.985, 0.99, 0.99, 0.99]])
# The same when the previous match, on overlapping ground, was right.
P_RIGHT_AGAIN = np.array([0.33, 0.50, 0.76, 0.90, 0.97, 0.985, 0.99, 0.99, 0.99])


@dataclass(frozen=True)
class MHTConfig:
    risk: float = 1e-3                  # probability allowed outside the protection level (all hypotheses)
    lam: float = 0.002                  # confident wrong matches per independent patch (95 % bound, dev)
    long_share: float = 0.2             # share of confident wrong runs that persist over new ground
    long_share_weak: float = 0.05       # same for weak ones (dev: 3 % still there after 160 m on poor ground)
    moving_site: float = 0.15           # P(parts of this ground moved since the map was made): dunes, 1-2 of 10 dev
    moved_rate: float = 0.2             # at such a site: chance per patch of flying onto a moved part,
    moved_length_m: float = 300.0       # and how far that part reaches
    shift_slope: float = 0.08           # the shift changes smoothly (a patch averages 80 m): slope, m per m,
    slope_corr_m: float = 60.0          # over this distance,
    shift_corr_m: float = 150.0         # with the shift itself staying within about 8 m per axis
    run_drift: float = 0.03             # a wrong run's offset wanders by this share of the gap in it
    run_average: float = 4.0            # matches averaged into its offset
    long_keep: float = 0.9              # chance per patch that a persistent wrong run goes on (800 m: a field)
    corr_m: float = 40.0                # correlation length of match outcomes (half a patch)
    patch_m: float = 80.0
    window_m: float = 120.0             # side of the matcher's search window
    rate_memory_m: float = 1000.0       # how far back "lately" reaches for r
    strong_margin: float = 0.15         # the frozen gates (gates.py): a match passing them is "confident"
    strong_ncc: float = 0.2
    noise_floor_dn: float = 4.0
    use_weak: bool = True
    weak_margin_min: float = 0.02       # below this a weak match is right in fewer than half the cases on poor ground
    quality_switch: float = 0.02        # chance per patch that the kind of ground changes
    pl_k: float = 6.0
    map_bias_bound_m: float = 6.0
    sigma_fix_m: float = 1.0
    sigma_fix_max_m: float = 5.0
    adapt_window: int = 20
    odo_step_sigma_m: float = 0.05
    odo_rel_sigma: float = 0.01
    theta0_sigma_deg: float = 2.0
    theta_rw_deg_per_sqrt_s: float = 0.11
    scale0_sigma: float = 0.03
    scale_rw_per_sqrt_s: float = 0.001
    tilt_sigma_deg: float = 0.5
    yaw_sigma_deg: float = 2.0
    height_sigma_m: float = 2.0
    attitude_tau_s: float = 180.0
    tilt_white_deg: float = 0.5
    yaw_white_deg: float = 2.0
    max_hyp: int = 32
    slots: int = 6                      # wrong runs each hypothesis remembers
    prune: float = 1e-7

    def as_dict(self):
        return asdict(self)


class Bank:
    """Arrays over hypotheses. s states, P covariances, w log weights. Memory per hypothesis:
    off/cnt/seen/strong/long: mean offset, matches, travel distance when last seen, confident?, P(persistent) of
    each wrong run.
    last: slot of the previous match (-1 = it was right, -2 = none yet), last_s: distance then, firm: confident?
    hit/miss: patches with / without a confident right match lately. q: P(kind of ground). nis/n: fix noise."""

    FIELDS = ("s", "P", "w", "off", "seen", "strong", "long", "last", "last_s", "hit", "miss", "q", "rvar", "rn", "cnt", "moved", "firm")

    def __init__(self, s, P, cfg):
        """s, P: 8 states. Four more are added: map shift and its slope, zero unless the ground moved."""
        m = cfg.slots
        s, P = np.concatenate([s, np.zeros(4)]), np.pad(P, ((0, 4), (0, 4)))
        self.s, self.P, self.w = s[None].copy(), P[None].copy(), np.zeros(1)
        self.moved = np.zeros(1, int)
        self.off, self.seen, self.cnt = np.full((1, m, 2), 1e6), np.full((1, m), -1e9), np.zeros((1, m))
        self.strong, self.long = np.zeros((1, m), bool), np.zeros((1, m))
        self.last, self.last_s = np.full(1, -2), np.full(1, -1e9)
        self.hit, self.miss, self.firm = np.full(1, 0.5), np.full(1, 0.5), np.zeros(1, bool)
        self.q = np.full((1, 3), 1 / 3)
        self.rvar, self.rn = np.full(1, cfg.sigma_fix_m ** 2), np.zeros(1)
        if cfg.moving_site > 0:                                          # ground: 0 never moved, 1 still here, 2 moved here
            for f in self.FIELDS:
                setattr(self, f, np.concatenate([getattr(self, f)] * 3))
            here = 1 / (1 + cfg.patch_m / cfg.moved_length_m / cfg.moved_rate)
            self.w = np.log([1 - cfg.moving_site, cfg.moving_site * (1 - here), cfg.moving_site * here])
            self.moved = np.arange(3)
            self.P[2, [8, 9], [8, 9]] = cfg.shift_slope ** 2 * cfg.slope_corr_m * cfg.shift_corr_m
            self.P[2, [10, 11], [10, 11]] = cfg.shift_slope ** 2

    def take(self, idx):
        b = object.__new__(Bank)
        for f in self.FIELDS:
            setattr(b, f, getattr(self, f)[idx])
        return b

    @staticmethod
    def join(a, b):
        c = object.__new__(Bank)
        for f in Bank.FIELDS:
            setattr(c, f, np.concatenate([getattr(a, f), getattr(b, f)]))
        return c


def _sigma(P):
    a, b, c = P[:, 0, 0], P[:, 1, 1], P[:, 0, 1]
    return np.sqrt(np.maximum(0.5 * (a + b) + np.sqrt(0.25 * (a - b) ** 2 + c * c), 0.0))


def _evidence(nu, S, new_ground, ref):
    """Log density of a match with innovation nu and covariance S (arrays), counting only new ground.

    Successive patches overlap by some 94 %, so when a story predicted the last match, how sharply it predicts the
    next one is the same evidence again: it counts by the share of new ground. Otherwise two stories that both
    explain a long run would be ranked by whose noise estimate is a little smaller. A jump counts in full, and so
    does vagueness: a story that hardly knew where the match would land earns little when it does.
    ref: the log density of a story that tracks (twice the fix noise); sharper than that is not vague."""
    det = S[..., 0, 0] * S[..., 1, 1] - S[..., 0, 1] ** 2
    d2 = (S[..., 1, 1] * nu[..., 0] ** 2 - 2 * S[..., 0, 1] * nu[..., 0] * nu[..., 1] + S[..., 0, 0] * nu[..., 1] ** 2) / det
    norm = -0.5 * np.log(det) - math.log(2 * math.pi)
    sharper = np.maximum(norm - ref, 0.0)
    return np.minimum(norm, ref) + new_ground * (sharper - 0.5 * np.minimum(d2, 9.0)) - 0.5 * np.maximum(d2 - 9.0, 0.0)


def split(b, z, sens, white, margin, strong, dist, cfg):
    """One match: every hypothesis becomes RIGHT and WRONG. Returns the joined bank (unnormalised)."""
    n = len(b.w)
    rows = np.arange(n)
    a = np.exp(-(dist - b.last_s) / cfg.corr_m)                         # still the same ground as the last match?
    was_right, was_wrong = b.last == -1, b.last >= 0
    gap = np.minimum(dist - b.seen, 1e5)                                # per remembered wrong run
    a_run = np.exp(-gap / cfg.corr_m)
    lng = b.long * cfg.long_keep ** (gap / cfg.patch_m)                 # P(that run is persistent and still on)
    # --- P(right) before looking at where the match lies, and P(it comes from remembered wrong run c) ---
    if strong:
        lam_eff = cfg.lam / (cfg.lam + b.hit / (b.hit + b.miss))
        fresh = np.where(was_right & b.firm, 1 - a, 1.0)                # ground that just matched right is not wrong
        ok = 1.0 - lam_eff * fresh
        see = np.where(b.strong, fresh[:, None], 0.5 * (1 - ok)[:, None])   # P(match there | run c persists)
        p_short = np.where(b.strong, (1 - lng) * a_run * fresh[:, None], 0.0)
    else:
        p_q = np.array([np.interp(margin, MARGINS, r) for r in P_RIGHT])
        base, again = b.q @ p_q, float(np.interp(margin, MARGINS, P_RIGHT_AGAIN))
        ok = np.where(was_right, base + a * np.maximum(again - base, 0.0), np.where(was_wrong, base * (1 - 0.6 * a), base))
        see = 0.5 * np.where(b.strong, 1.0, (1 - ok)[:, None])
        p_short = (1 - lng) * a_run * 0.7 * (1 - ok)[:, None]
    p_long = lng * see
    now = np.zeros((n, cfg.slots), bool)
    now[rows[was_wrong], b.last[was_wrong]] = True                      # the run in progress goes on, or it ends;
    p_run = p_long + p_short                                            # only then may an older one come back
    going = np.where(now, p_run, 0.0).sum(1, keepdims=True)
    older = np.where(now, 0.0, p_run)
    scale = np.where(now, 1.0, np.minimum(1 - going, 0.99 * (1 - going) / np.maximum(older.sum(1, keepdims=True), 1e-12)))
    p_long, p_short, p_run = p_long * scale, p_short * scale, p_run * scale
    confident = np.where(b.strong, p_run, 0.0).sum(1)                   # a confident wrong run goes on first
    p_right = ok * (1 - confident)
    p_new = np.maximum(1 - p_right - p_run.sum(1), 1e-3 * (1 - ok) + 1e-9)

    # --- RIGHT ---
    dim = b.s.shape[1]
    H = np.zeros((2, dim)); H[0, 0] = H[1, 1] = 1.0; H[:, 4:8] = sens
    if not strong:
        H[0, 8] = H[1, 9] = 1.0                                         # weak matches follow the moved ground
    nu = z - b.s @ H.T
    PH = b.P @ H.T
    HPH = H @ PH
    geo = sens @ white @ sens.T
    rfix = np.clip(np.where(b.rn >= 5, b.rvar, cfg.sigma_fix_m ** 2), cfg.sigma_fix_m ** 2, cfg.sigma_fix_max_m ** 2)
    S = HPH + geo + rfix[:, None, None] * np.eye(2)
    r = b.take(slice(None))
    det = S[:, 0, 0] * S[:, 1, 1] - S[:, 0, 1] ** 2
    ref = -0.5 * math.log(np.linalg.det(2 * (geo + cfg.sigma_fix_m ** 2 * np.eye(2)))) - math.log(2 * math.pi)
    r.w = b.w + np.log(np.maximum(p_right, 1e-12)) + _evidence(nu, S, np.where(was_right & (b.firm == strong), 1 - a, 1.0), ref)
    Si = np.empty_like(S)
    Si[:, 0, 0], Si[:, 1, 1] = S[:, 1, 1] / det, S[:, 0, 0] / det
    Si[:, 0, 1] = Si[:, 1, 0] = -S[:, 0, 1] / det
    K = PH @ Si
    step = (K @ nu[:, :, None])[:, :, 0]
    r.s = b.s + step
    r.off = b.off - step[:, None, :2]                                   # the remembered places stay where they are
    P = b.P - K @ np.swapaxes(PH, 1, 2)
    r.P = 0.5 * (P + np.swapaxes(P, 1, 2))
    r.last, r.last_s, r.firm = np.full(n, -1), np.full(n, dist), np.full(n, strong)
    r.rn = b.rn + 1
    g = np.maximum(1.0 / r.rn, 1.0 / cfg.adapt_window)
    sq = 0.5 * ((nu ** 2).sum(1) - HPH[:, 0, 0] - HPH[:, 1, 1] - geo[0, 0] - geo[1, 1])
    r.rvar = b.rvar + g * (np.clip(sq, -25.0, 60.0) - b.rvar)
    # A persistent run that should have shown on this new ground, and did not, is less likely persistent.
    miss = np.clip(see * (1 - a)[:, None], 0.0, 0.99)
    unseen = b.long * (1 - miss) / (1 - b.long * miss)
    r.long = unseen

    # --- WRONG ---
    w = b.take(slice(None))
    d_off = z - b.s[:, None, :2] - b.off
    noise = geo + rfix[:, None, None] * np.eye(2)
    n1 = 0.5 * (noise[:, 0, 0] + noise[:, 1, 1])[:, None]
    v_off = n1 / np.maximum(b.cnt, 1) + (cfg.run_drift * gap) ** 2       # variance of the remembered offset by now
    var = n1 + v_off
    S_run = noise[:, None] * (1 + 1 / np.maximum(b.cnt, 1))[:, :, None, None] + ((cfg.run_drift * gap) ** 2)[:, :, None, None] * np.eye(2)
    n_off = np.exp(_evidence(d_off, S_run, 1 - a_run, ref))
    terms = np.concatenate([p_run * n_off, (p_new / cfg.window_m ** 2)[:, None]], axis=1)
    w.w = b.w + np.log(terms.sum(1))
    pick = terms.argmax(1)
    new = pick == cfg.slots
    victim = (b.seen + 1e4 * b.strong + 2e3 * b.long).argmin(1)         # forget old, weak, short runs first
    c = np.where(new, victim, pick)
    w.off, w.seen, w.strong, w.cnt = b.off.copy(), b.seen.copy(), b.strong.copy(), b.cnt.copy()
    share = cfg.long_share if strong else cfg.long_share_weak
    lg = p_long[rows, c] / np.maximum(p_long[rows, c] + p_short[rows, c], 1e-300)
    lg = np.where(strong & ~b.strong[rows, c], np.maximum(lg, share), lg)
    w.long = unseen.copy()
    w.long[rows, c] = np.where(new, share, lg)
    w.strong[rows, c] = np.where(new, strong, b.strong[rows, c] | strong)
    gain = np.maximum(v_off[rows, c] / var[rows, c], 1 / cfg.run_average)
    cnt = np.where(new, 1.0, 1 / gain)
    w.off[rows, c] += np.where(new[:, None], z - b.s[:, :2] - w.off[rows, c], d_off[rows, c] * gain[:, None])
    w.cnt[rows, c], w.seen[rows, c] = cnt, dist
    w.last, w.last_s, w.firm = c, np.full(n, dist), np.full(n, strong)
    if not strong:                                                       # what does this say about the ground?
        r.q = b.q * p_q; r.q = r.q / r.q.sum(1, keepdims=True)
        w.q = b.q * (1 - p_q); w.q = w.q / w.q.sum(1, keepdims=True)
        u = np.where(b.last >= -1, a, 0.0)[:, None]                      # overlapping ground says little new
        r.q, w.q = u * b.q + (1 - u) * r.q, u * b.q + (1 - u) * w.q
    return Bank.join(r, w)


def change_ground(b, dist, cfg):
    """At a site with moved parts, a hypothesis may have crossed an edge between still and moved ground."""
    b1 = b.take(np.flatnonzero(b.moved > 0))
    if len(b1.w) == 0:
        return b
    go, back = 1 - math.exp(-cfg.moved_rate * dist / cfg.patch_m), 1 - math.exp(-dist / cfg.moved_length_m)
    on = b1.moved == 2
    b.w = b.w + np.log(np.select([b.moved == 1, b.moved == 2], [1 - go, 1 - back], 1.0))
    b1.w = b1.w + np.log(np.where(on, back, go))
    b1.moved = np.where(on, 1, 2)
    b1.s[:, 8:] = 0.0                                                    # the shift starts at zero, or is dropped
    b1.P[:, 8:, :] = 0.0
    b1.P[:, :, 8:] = 0.0
    b1.P[~on, 10, 10] = b1.P[~on, 11, 11] = cfg.shift_slope ** 2
    return reduce_bank(Bank.join(b, b1), cfg)


def reduce_bank(b, cfg):
    """Normalise, merge hypotheses that say the same thing, drop the hopeless ones."""
    lw = b.w - b.w.max()
    lw = lw - math.log(np.exp(lw).sum())
    order = np.argsort(-lw)
    order = order[lw[order] > math.log(cfg.prune)]
    x, sig, wt = b.s[order, :2], _sigma(b.P[order]), np.exp(lw[order])
    dx = x[:, None] - x[None]
    dd = np.sqrt((dx ** 2).sum(2))
    hi, lo = np.maximum(sig[:, None], sig[None]), np.minimum(sig[:, None], sig[None])
    mv = b.moved[order]
    close = (dd < np.maximum(1.0, 0.5 * lo)) & ((hi < 1.6 * lo) | (hi - lo < 0.5)) & (mv[:, None] == mv[None])
    alive, keep, kw = np.ones(len(order), bool), [], []
    for i in range(len(order)):
        if alive[i]:
            grp = close[i] & alive
            keep.append(order[i]); kw.append(wt[grp].sum())
            alive &= ~grp
            if len(keep) == cfg.max_hyp:
                break
    out = b.take(np.array(keep))
    kw = np.array(kw)
    out.w = np.log(kw / kw.sum())
    return out


def protection(b, cfg):
    """Best hypothesis and the radius around it that leaves at most `risk` probability outside."""
    w = np.exp(b.w)
    sig = _sigma(b.P)
    i = int(np.argmax(w))
    k = cfg.pl_k * np.sqrt(np.clip(np.log(np.maximum(w, 1e-300) / cfg.risk) / math.log(1 / cfg.risk), 0.0, 1.0))
    k[i] = cfg.pl_k
    reach = np.hypot(b.s[:, 0] - b.s[i, 0], b.s[:, 1] - b.s[i, 1]) + k * sig
    order = np.argsort(-reach)
    out = np.cumsum(w[order])
    first = int(np.searchsorted(out, cfg.risk, side="right"))
    radius = max(float(reach[order[min(first, len(order) - 1)]]), cfg.pl_k * float(sig[i]))
    return i, radius + cfg.map_bias_bound_m, w, sig


def run_mht(frames, init_xy, init_sigma_m, cfg: MHTConfig = MHTConfig(), debug=False):
    """frames: time-ordered dicts, onboard fields only. Returns one dict per frame: est_x, est_y, pl, used, ..."""
    b_var = np.array([math.radians(cfg.tilt_sigma_deg), math.radians(cfg.tilt_sigma_deg),
                      math.radians(cfg.yaw_sigma_deg), cfg.height_sigma_m]) ** 2
    white = np.diag([math.radians(cfg.tilt_white_deg) ** 2] * 2 + [math.radians(cfg.yaw_white_deg) ** 2, 0.0])
    s = np.array([init_xy[0], init_xy[1]] + [0.0] * 6)
    P = np.diag(np.concatenate([[init_sigma_m ** 2] * 2, [math.radians(cfg.theta0_sigma_deg) ** 2,
                                                         cfg.scale0_sigma ** 2], b_var]))
    q_th, q_k = math.radians(cfg.theta_rw_deg_per_sqrt_s) ** 2, cfg.scale_rw_per_sqrt_s ** 2
    b, out, prev, dist, ground = Bank(s, P, cfg), [], None, 0.0, 0.0
    for f in frames:
        t, step = f["t"], 0.0
        if prev is not None:
            d = np.array([f["odo_x"] - prev["odo_x"], f["odo_y"] - prev["odo_y"]])
            dt, step = t - prev["t"], float(np.hypot(*d))
            dist += step
            F = np.eye(12)
            F[0:2, 2], F[0:2, 3] = -(J @ d), -d
            al = math.exp(-dt / cfg.attitude_tau_s)
            F[4:8, 4:8] *= al
            F[[8, 9], [8, 9]] = math.exp(-step / cfg.shift_corr_m)
            F[8, 10] = F[9, 11] = step
            F[[10, 11], [10, 11]] = ag = math.exp(-step / cfg.slope_corr_m)
            b.s = b.s @ F.T
            b.s[:, :2] += d
            sg = cfg.odo_step_sigma_m + cfg.odo_rel_sigma * step
            b.P = F @ b.P @ F.T + np.diag(np.concatenate([[sg ** 2, sg ** 2, q_th * dt, q_k * dt],
                                                          (1 - al * al) * b_var, np.zeros(4)]))
            on = np.flatnonzero(b.moved == 2)
            b.P[on, 10, 10] += (1 - ag * ag) * cfg.shift_slope ** 2
            b.P[on, 11, 11] += (1 - ag * ag) * cfg.shift_slope ** 2
            fade = math.exp(-step / cfg.rate_memory_m)
            b.hit, b.miss = b.hit * fade, b.miss * fade
            sw = 1 - (1 - cfg.quality_switch) ** (step / cfg.patch_m)
            b.q = (1 - sw) * b.q + sw / 3
        prev = f
        if cfg.moving_site > 0 and dist - ground >= 0.5 * cfg.patch_m:
            b, ground = change_ground(b, dist - ground, cfg), dist
        used, strong, have = False, False, False
        if not f.get("v2_reason") and f["v2_est_x"] is not None:
            m = f["v2_ncc_margin"]
            strong = m >= cfg.strong_margin and f["v2_ncc_best"] >= cfg.strong_ncc and f["v2_raw_std"] >= cfg.noise_floor_dn
            have = strong or (cfg.use_weak and m >= cfg.weak_margin_min)
        if have:
            z = np.array([f["v2_est_x"], f["v2_est_y"]])
            sens = np.array([float(f[c]) for c in FIX_FIELDS]).reshape(2, 4)
            n = len(b.w)
            b = split(b, z, sens, white, m, strong, dist, cfg)
            share = step / cfg.patch_m
            right = np.arange(2 * n) < n
            if strong:
                b.hit = b.hit + share * right
            b.miss = b.miss + share * ~(right & strong)
            b = reduce_bank(b, cfg)
            used = bool(b.last[int(np.argmax(b.w))] == -1)
        else:
            b.miss = b.miss + step / cfg.patch_m
        i, pl, w, sig = protection(b, cfg)
        o = dict(est_x=float(b.s[i, 0]), est_y=float(b.s[i, 1]), pl=pl, used=used, sigma=float(sig[i]),
                 n_hyp=len(w), p_best=float(w[i]))
        if debug:
            o["bank"] = [(float(a), *map(float, x[:2]), float(c), int(l)) for a, x, c, l in zip(w, b.s, sig, 100 * b.moved + b.last)]
        out.append(o)
    return out
