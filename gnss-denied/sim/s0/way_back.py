"""Finding the way back, third try (owner's word of 2026-12-26; results/recovery/THIRD.md). What a wide strip must show before it is believed.

The first two tries (recover.py) asked for the same lead over the runner-up whatever the size of the search. A wide search meets more places that really look alike, and it was led 1.1 km off on a turned map.
Here a strip is weighed against one more answer: "none of these places". Under a wrong place a picture's evidence is Exp(1) (seq_match.py); under the right place it is a top rank with probability HIT. The sum over the
strip of log((1 - HIT) + HIT * f_right / f_wrong) minus log(number of places) is the log odds of the best place against none of them, so what is asked for grows with the area by itself."""
import math

import numpy as np

from seq_match import EXCL, SequenceMatcher
from seq_surfaces import CELL_M


def rank_evidence(a):
    """seq_match.rank_evidence as its own words say: -log(share of places that score AT LEAST as high). That one ranks equal scores by their order in the array, so over empty map, where all places score the same, it gives the first
    corner of the window full evidence in every picture, and the corner flies along with the drone. This, and not lookalike ground, led the first two tries 1.1 km off on the turned German map (found 2026-12-26). Unknown: 1, no opinion."""
    v = a.ravel(); ok = np.isfinite(v); out = np.ones(v.shape, np.float32); w = v[ok]
    if len(w):
        out[ok] = -np.log((len(w) - np.searchsorted(np.sort(w), w, side="left")) / len(w))
    return out.reshape(a.shape)


def known(a):
    """Share of the window's places that can be told apart: finite and not one of a crowd with the same score (empty map)."""
    v = a[np.isfinite(a)]
    if not len(v):
        return 0.0
    n = np.unique(v, return_counts=True)[1]; return float(n[n < 0.01 * a.size].sum() / a.size)


def places(R):
    """How many places a search of radius R tells apart: one per 6 m, the exclusion of both matchers."""
    return max(1.0, (2.0 * R / (EXCL * CELL_M)) ** 2)


class Strip(SequenceMatcher):
    """decide() as in seq_match, and beside its three leads what the winner shows by itself: evidence per independent patch in each half."""

    def decide(self):
        d = super().decide()
        if d is None:
            return None
        looks, w = d["looks"], d["weights"]; now, p = looks[-1], np.array([q.path for q in looks]); E = []
        for q in looks:
            at = np.round((self._at(q, now, d["offset"], d["scale"], d["turn"])) / CELL_M).astype(int) - np.array(q.org); y, x = at[1], at[0]; box = q.ev[max(0, y - 2):max(0, y + 3), max(0, x - 2):max(0, x + 3)]
            E.append(float(box.max()) if box.size else 0.0)
        E = np.array(E); old = p < p[-1] - 0.5 * self.cfg.length_m
        return dict(d, ev=E, ev_old=float(w[old] @ E[old] / w[old].sum()), ev_new=float(w[~old] @ E[~old] / w[~old].sum()), old=old)
