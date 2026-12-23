"""Decide on a SEQUENCE of patches instead of one: 200-400 m of ground tied together by odometry.

One 80 m patch of farmland looks like many others; a strip of 3-5 patches does not. Input: the score surfaces
of seq_surfaces.py (offset space, o = drone position minus VIO position). Causal: only frames up to now.

1. Evidence. Each surface becomes -log(share of its own window that scores at least as high). For a wrong
   position this is an Exp(1) variable whatever the terrain, so no per-site scale is needed; it is capped by
   the window size, so no single patch can dominate. Both matchers are averaged (they see the same pixels).
2. Sum over the strip, each frame weighted by the NEW ground it adds (spacing / 80 m), so overlapping
   patches do not count twice. VIO scale and heading error (a, b) turn and stretch the strip about the
   present position: the best of a small grid of (a, b) is taken, with a Gaussian penalty.
3. Candidate = best present offset within +-60 m of the present prior, the same search area as a single frame.
4. Two independent halves must each put their own peak there: h = the half's evidence at the candidate minus
   its best evidence >= 6 m away, per sqrt(independent patch). A strip whose old half is good and whose new
   half is empty would otherwise coast on odometry and be metres off now. The whole strip must also beat every
   other place under ANY drift of the grid, not only the winner's: over crop rows, "one row further with a
   slightly different VIO heading" is a real rival. score = min(h_old, h_new, margin).
5. Only patches whose map tiles held still in both archive years vote (frontend.StableGround): moved ground
   is wrong the same way in every patch, and a sequence only makes it more certain (kelso_dunes).
"""
import math
from dataclasses import dataclass

import numpy as np

from seq_surfaces import CELL_M

EXCL = 5                                    # cells: 6 m runner-up exclusion, as in both matchers


@dataclass(frozen=True)
class SeqConfig:
    length_m: float = 400.0
    search_m: float = 60.0
    patch_m: float = 80.0                   # weight 1 = this much new ground
    scale_max: float = 0.02                 # drift grid: VIO scale error
    turn_max: float = 0.035                 # and heading error (rad)
    drift_step_m: float = 3.6               # spacing of the grid at the far end of the strip
    scale_sigma: float = 0.0                # > 0: Gaussian penalty on the drift (0 = flat within the grid)
    turn_sigma: float = 0.0
    min_patches: float = 1.0                # independent patches needed in each half


def rank_evidence(a):
    """-log(share of finite cells scoring at least as high). 1 on average; unknown cells get 1 (no opinion)."""
    v = a.ravel(); ok = np.isfinite(v); out = np.ones(v.shape, np.float32); w = v[ok]
    if len(w) == 0:
        return out.reshape(a.shape)
    order = np.argsort(-w, kind="stable")
    r = np.empty(len(w), np.float32); r[order] = np.arange(1, len(w) + 1, dtype=np.float32)
    out[ok] = -np.log(r / len(w))
    return out.reshape(a.shape)


def drift_grid(cfg):
    d = cfg.drift_step_m / cfg.length_m
    A, B = (np.arange(-int(m / d + 1e-9), int(m / d + 1e-9) + 1) * d for m in (cfg.scale_max, cfg.turn_max))
    pen = lambda x, s: 0.5 * (x / s) ** 2 if s > 0 else 0.0
    return [(a, b, pen(a, cfg.scale_sigma) + pen(b, cfg.turn_sigma)) for a in A for b in B]


@dataclass
class Look:
    """One frame's evidence. ev: array over the offset lattice, org: lattice index (x, y) of ev[0, 0]."""
    frame: int
    path: float
    odo: np.ndarray
    prior: np.ndarray                       # prior position minus odo: centre of the search
    patch: np.ndarray                       # ground point under the patch centre, assuming the prior
    half_m: float
    ev: np.ndarray
    org: tuple


def beats(M, k, r=2):
    """Evidence at cell k (best within r cells) minus the best at least EXCL cells away."""
    y, x = k
    v = M[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1].max()
    Q = M.copy(); Q[max(0, y - EXCL):y + EXCL + 1, max(0, x - EXCL):x + EXCL + 1] = -np.inf
    return float(v - Q.max())


def subcell(M, k):
    out = []
    for ax in (1, 0):
        i, n = k[ax], M.shape[ax]
        if not 0 < i < n - 1:
            out.append(0.0); continue
        lo = M[k[0], i - 1] if ax else M[i - 1, k[1]]; hi = M[k[0], i + 1] if ax else M[i + 1, k[1]]
        d = lo - 2 * M[k] + hi
        out.append(0.0 if d >= -1e-9 else float(np.clip(0.5 * (lo - hi) / d, -0.5, 0.5)))
    return np.array(out)


class SequenceMatcher:
    def __init__(self, cfg=SeqConfig(), stable=None):
        """stable(x, y, half_m) -> bool: did the ground under this patch hold still? None = always."""
        self.cfg, self.stable, self.looks, self.grid = cfg, stable, [], drift_grid(cfg)
        self.h = int(round(cfg.search_m / CELL_M))

    def add(self, look):
        self.looks = [q for q in self.looks if look.path - q.path < self.cfg.length_m] + [look]

    def _maps(self, looks, w, c, a, b):
        """Weighted evidence of each look on the present search grid, for drift (a, b)."""
        n, now = 2 * self.h + 1, looks[-1]
        for q, wq in zip(looks, w):
            d = q.odo - now.odo
            x = c[0] - self.h + int(round((a * d[0] - b * d[1]) / CELL_M)) - q.org[0]
            y = c[1] - self.h + int(round((b * d[0] + a * d[1]) / CELL_M)) - q.org[1]
            x0, y0, x1, y1 = max(0, -x), max(0, -y), min(n, q.ev.shape[1] - x), min(n, q.ev.shape[0] - y)
            if x1 > x0 and y1 > y0:
                yield q, (slice(y0, y1), slice(x0, x1)), wq * (q.ev[y + y0:y + y1, x + x0:x + x1] - 1.0)

    def _best(self, looks, w):
        n = 2 * self.h + 1
        c = np.round(looks[-1].prior / CELL_M).astype(int)
        best, env, peaks = None, np.full((n, n), -np.inf, np.float32), []
        for a, b, pen in self.grid:
            acc = np.full((n, n), -pen, np.float32)
            for _, s, e in self._maps(looks, w, c, a, b):
                acc[s] += e
            q = np.unravel_index(int(acc.argmax()), acc.shape); v = float(acc[q]); env = np.maximum(env, acc)
            peaks.append((v, q[1] + subcell(acc, q)[0], q[0] + subcell(acc, q)[1]))
            if best is None or v > best[0]:
                best = (v, a, b, q)
        v, a, b, k = best
        # Position: mean over all drifts that put the peak at the same place (within the exclusion), weighted by
        # exp(evidence). Drifts that fit equally well can put the PRESENT position metres apart; spread says so.
        P = np.array(peaks); near = np.hypot(P[:, 1] - k[1], P[:, 2] - k[0]) <= EXCL + 1.5
        w8 = np.exp(P[near, 0] - v); w8 /= w8.sum(); xy = P[near, 1:]
        mean = w8 @ xy; self.spread_m = float(np.sqrt(w8 @ ((xy - mean) ** 2).sum(1))) * CELL_M
        o = (mean + c - self.h) * CELL_M
        return k, c, a, b, env, o

    def _weights(self, looks):
        p = np.array([q.path for q in looks])
        gap = np.diff(np.concatenate([[p[0] - (np.median(np.diff(p)) if len(p) > 1 else 0.0)], p]))
        return p, np.minimum(gap, self.cfg.patch_m) / self.cfg.patch_m

    def decide(self):
        """None, or dict(offset, score, ...) for the present frame (the last look added)."""
        cfg, looks = self.cfg, self.looks
        if not looks or looks[-1].path - looks[0].path < 0.5 * cfg.length_m:
            return None
        p, w = self._weights(looks)
        k, c, a, b, env, o = self._best(looks, w)
        if self.stable is not None:
            now = looks[-1]
            keep = [self.stable(*(q.patch + self._at(q, now, o, a, b) - q.prior), q.half_m) for q in looks]
            if not all(keep):
                if not keep[-1]:                                    # present patch must be on stable ground too
                    return None
                looks = [q for q, s in zip(looks, keep) if s]; w = w[np.array(keep)]; p = p[np.array(keep)]
                k, c, a, b, env, o2 = self._best(looks, w)
                if np.hypot(*(o2 - o)) > 3.0:
                    return None
                o = o2
        old = p < p[-1] - 0.5 * cfg.length_m
        n, H, W = 2 * self.h + 1, [], []
        for part in (old, ~old):
            wt = float(w[part].sum()); W.append(wt)
            if wt < cfg.min_patches:
                return None
            M = np.zeros((n, n), np.float32)
            ids = {id(q) for q, s in zip(looks, part) if s}
            for q, s, e in self._maps(looks, w, c, a, b):
                if id(q) in ids:
                    M[s] += e
            H.append(beats(M, k) / math.sqrt(wt))
        margin = beats(env, k) / math.sqrt(sum(W))
        return dict(offset=o, score=min(*H, margin), h_old=H[0], h_new=H[1], patches=sum(W), scale=a, turn=b,
                    margin=margin, spread=self.spread_m, looks=looks, weights=w)

    @staticmethod
    def _at(q, now, o, a, b):
        """Offset the candidate implies at an earlier look."""
        d = q.odo - now.odo
        return o + np.array([a * d[0] - b * d[1], b * d[0] + a * d[1]])
