"""Finding the way back when lost: the wide strip (R1 of results/recovery/PASS_MARKS.md).

The matcher looks within 60 m of the filter's position. When the filter's own three sigma are larger than that, the true place may be outside, and no single match
can bring it back. Then every second picture is compared with the map over three sigma, and the evidence of 400 m of ground is added up for every candidate position
(seq_match.SequenceMatcher as it is, only its search radius follows the doubt). All candidates stay alive until one beats every other place. The winner is a strip fix:
estimator.hear_strip lets it move the position after a second one agrees, and never lets it make the filter trusted.

A place a few hundred metres away can lie much higher or lower, and the picture's scale with it. So each candidate place is compared at its own terrain height
(LEVEL steps of 3 % in height above ground). Lengths are in matcher metres, metres / k (ext/replay_flight.py: k = 1 at 100 m)."""
import math
from dataclasses import replace

import numpy as np

import attitude
from matcher_struct import edge_channels
from matcher_v2 import lcn
from navfix import ortho_patch
from seq_fuse import SCORE_MIN, SEQ
from seq_match import Look, SequenceMatcher, rank_evidence
from seq_surfaces import CELL_M, LCN_M, ncc_surface, to_offsets
from world import Layer

WINDOW_M, MAX_M, DECIDE_M, LEVEL, UNIT = 60.0, 300.0, 40.0, 0.03, 0.6


def reach(sigma, k):
    """How far to look, matcher metres; 0 = not lost, the matcher's own window is enough."""
    r = 3.0 * sigma / k
    return min(r, MAX_M) if r > WINDOW_M else 0.0


def map_features(grey):
    return lcn(grey, LCN_M / UNIT)[..., None], edge_channels(grey, UNIT)


def surfaces(img, cam, c, r, tex, dem, feats, sizes, R):
    """Both matchers' scores for the drone at c + s, |s| <= R on the map's pixel grid, each place at its own terrain height. None: picture not usable."""
    res = tex.res; n_r = int(math.ceil(R / UNIT)); d = cam.rays_world(r, np.array([[cam.cx]], np.float32), np.array([[cam.cy]], np.float32))[0, 0].astype(float)
    axis = lambda h: np.asarray(c[:2]) + d[:2] * (c[2] - h) / -d[2]
    g, _ = attitude_ground(c, d, dem); s = np.arange(-n_r, n_r + 1) * res; X, Y = np.meshgrid(g[0] + s, g[1] + s)
    agl = np.maximum(c[2] - dem.sample(X, Y), 30.0); q = np.log(agl); lo, hi = float(q.min()), float(q.max()); m = max(1, int(math.ceil((hi - lo) / LEVEL)))
    level = np.clip(((q - lo) / max(hi - lo, 1e-9) * m).astype(int), 0, m - 1); out = [np.full(q.shape, np.nan, np.float32) for _ in range(2)]; half = 0.0
    for j in range(m):
        cells = level == j
        if not cells.any():
            continue
        h = c[2] - math.exp(lo + (j + 0.5) * (hi - lo) / m); a = axis(h); rc, cc = int(round(a[1] / res)), int(round(a[0] / res)); flat = Layer(np.full((2, 2), h, np.float32), res)
        for size in sizes:
            n = 2 * int(round(size / res / 2.0)); p, valid = ortho_patch(img, cam, c, r, flat, rc, cc, n, res)
            if valid.mean() >= 0.999:
                break
        else:
            continue
        half = max(half, n * res / 2)
        for o, qf, f, kind in ((out[0], lcn(p, LCN_M / UNIT), feats[0], "v2"), (out[1], edge_channels(np.clip(np.round(p), 0, 255).astype(np.uint8), UNIT), feats[1], "struct")):
            o[cells] = ncc_surface(qf, f, None, rc - n // 2, cc - n // 2, n_r, kind)[cells]
    return (out, g, half) if half else None


def attitude_ground(c, d, dem):
    h = float(dem.sample(np.array([c[0]]), np.array([c[1]]))[0])
    for _ in range(40):
        q = np.asarray(c[:2]) + d[:2] * (c[2] - h) / -d[2]; h = 0.5 * h + 0.5 * float(dem.sample(np.array([q[0]]), np.array([q[1]]))[0])
    return q, c[2] - h


class WideStrip:
    """One frame at a time: fly() always; while lost, look() with every second picture, then fix()."""

    TAG, RANK = "strip:", staticmethod(rank_evidence)

    def __init__(self, k=1.0, stable=None):
        self.k, self.stable, self.looks, self.sens = k, stable, [], {}
        self.path, self.odo, self.n, self.last, self.wait, self.log = 0.0, None, 0, -math.inf, None, []

    def fly(self, odo, R):
        self.path += 0.0 if self.odo is None else float(np.hypot(*(np.asarray(odo) - self.odo))) / self.k
        self.odo, self.n = np.array(odo, float), self.n + 1
        if R == 0.0:
            self.looks, self.sens, self.wait, self.last = [], {}, None, -math.inf
        return R > 0.0 and self.n % 2 == 1

    def look(self, frame, centre, g, half, ev, org, sens):
        """ev: evidence on the offset lattice (drone minus odometry), centre: where the filter believes to be, g: ground point there, all matcher metres."""
        o = self.odo / self.k
        self.looks = [q for q in self.looks if self.path - q.path < SEQ.length_m] + [Look(frame, self.path, o, np.asarray(centre) - o, np.asarray(g), half, ev, org)]
        self.sens = {q.frame: self.sens.get(q.frame) for q in self.looks}; self.sens[frame] = np.asarray(sens, float).ravel()

    def fix(self, R):
        """None, or (position in metres, sensitivity 2 x 4), once per DECIDE_M of flight and only if one place beats all others."""
        if not self.looks or self.path - self.last < DECIDE_M or self.path - self.looks[0].path < 0.5 * SEQ.length_m:
            return None
        m = SequenceMatcher(replace(SEQ, search_m=R), self.stable); m.looks = self.looks; d = m.decide()
        self.last = self.path
        if d is None:
            return None
        xy = (d["offset"] + self.odo / self.k) * self.k; self.log.append((self.n - 1, *xy, d["score"], R, d["patches"]))
        if d["score"] <= SCORE_MIN:
            return None
        return xy, np.average([self.sens[q.frame] for q in d["looks"]], axis=0, weights=d["weights"]).reshape(2, 4)


def evidence(v2, st, origin, odo, centre, R, shift=(0.0, 0.0), warp=None, rank=rank_evidence):
    """Two score surfaces (0.6 m, matcher metres) to one array of evidence on the offset lattice, only within R of centre."""
    a, org = to_offsets(v2, UNIT, shift, warp, origin, odo); b, _ = to_offsets(st, UNIT, shift, warp, origin, odo)
    c = np.round((np.asarray(centre) - np.asarray(odo)) / CELL_M).astype(int) - org; h = int(R / CELL_M)
    sl = tuple(slice(max(0, c[i] - h), max(0, c[i] + h + 1)) for i in (1, 0)); a, b = a[sl], b[sl]
    if min(a.shape) < 20 or np.isfinite(a).mean() < 0.25:
        return None
    return (rank(a) + rank(b)) / 2, (int(org[0] + sl[1].start), int(org[1] + sl[0].start))


def as_text(xy, sens, tag="strip:"):
    """The strip channel, estimator.strip_fix."""
    return tag + " ".join(repr(float(q)) for q in [*xy, *np.asarray(sens).ravel()])


class Recovery:
    """For ext/replay_flight.replay: pictures, any camera, any height. Changes the row only when a wide strip has won."""

    STRIP = WideStrip

    def __init__(self, front):
        self.front, self.strip = front, self.STRIP(front.k); self.feats = map_features(front.m.map_tex.data * np.float32(255.0))

    def __call__(self, i, img, c, r, odo, sigma, f):
        k, m, S = self.front.k, self.front.m, self.strip; R = reach(sigma, k)
        if S.fly(odo, R):
            q = surfaces(img, self.front.cam, c, r, m.map_tex, m.map_dem, self.feats, self.front.sizes, R)
            if q:
                (a, b), g, half = q; e = evidence(a, b, np.asarray(c[:2]) / k, S.odo / k, np.asarray(c[:2]) / k, R, rank=S.RANK)
                if e:
                    S.look(i, np.asarray(c[:2]) / k, g / k, half / k, e[0], e[1], attitude.sensitivity(r, attitude.ground(np.asarray(c, float), r, m.map_dem)[1])); w = S.fix(R)
                    if w:
                        S.wait = (w[0] - S.odo, w[1], S.path)
        return with_strip(S, f, odo)


def with_strip(S, f, odo):
    """A frame with a usable single match ignores strips: hand the winner to the next frame without one, for at most 40 m."""
    from gates import stage1
    from frontend import V2
    if S.wait is None or S.path - S.wait[2] > DECIDE_M:
        S.wait = None
    elif not stage1(f, V2)[0]:
        f = dict(f, reason=as_text(S.wait[0] + np.asarray(odo), S.wait[1], S.TAG)); S.wait = None
    return f
