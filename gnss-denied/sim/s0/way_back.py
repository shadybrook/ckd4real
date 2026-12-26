"""Finding the way back, third try (owner's word of 2026-12-26; results/recovery/THIRD.md). What a wide strip must show before it is believed.

The first two tries (recover.py) asked for the same lead over the runner-up whatever the size of the search. A wide search meets more places that really look alike, and it was led 1.1 km off on a turned map.
Here a strip is weighed against one more answer: "none of these places". Under a wrong place a picture's evidence is Exp(1) (seq_match.py); under the right place it is a top rank with probability HIT. The sum over the
strip of log((1 - HIT) + HIT * f_right / f_wrong) minus log(number of places) is the log odds of the best place against none of them, so what is asked for grows with the area by itself."""
import math

import numpy as np

from seq_match import EXCL, SequenceMatcher, beats                                # noqa: F401
from seq_surfaces import CELL_M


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
