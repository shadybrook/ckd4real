"""Judge the confirming-loop sets from the raw per-frame logs, not from the summaries. Usage: python confirm_report.py SET [SET ...]

Set beforehand (research/LOG.md, item 7): the vertical start becomes healthy, a wrong match captures no flight (no hazardous output: error > 15 m while the
protection level is < 15 m), all S1 flights pass (s1_mark.py). Written down only AFTER six attack flights were seen: no wrong match used, never more than 15 m
from the commanded point, healthy during the whole hover. central_valley stayed "not healthy" in its first attack flight: few matches there, and the loop gives
up after three laps by design. That is safe, but it is not a pass; it is counted as "not healthy".
"""
import json
import sys
from pathlib import Path

import numpy as np

from flight import ALERT_M, PHASES

OUT = Path(__file__).resolve().parents[1] / "results" / "closed_loop"


def one(p):
    m, z = json.loads(p.read_text()), np.load(p.with_suffix(".npz"))
    f = {k: z[k] for k in z.files if z[k].ndim == 1}
    pre = "" if "pl" in f else "f_"
    g = lambda k: f[pre + k]
    e, pl, ph, at, us = np.hypot(g("est_x") - g("true_x"), g("est_y") - g("true_y")), g("pl"), g("phase"), g("attacked").astype(bool), g("used").astype(bool)
    hold = ph == PHASES.index("hold")
    off = max([v["max_dist"] for k, v in m.items() if isinstance(v, dict) and "max_dist" in v] or [np.nan])
    return dict(name=p.stem, flown=m["outcome"] == "flown", hmi=int(((e > ALERT_M) & (pl < ALERT_M)).sum()), mi=int((e > pl).sum()), frames=len(e), wrong=int(at.sum()), wrong_used=int((at & us).sum()),
                healthy=float((pl[hold] < ALERT_M).mean()) if hold.any() else np.nan, off=off, loop=m.get("confirm_loop"), alarms=int((g("reason") == "anchor_alarm").sum()))


def main():
    for s in sys.argv[1:]:
        R = [one(p) for p in sorted((OUT / s).glob("*.json"))]
        print(f"\n{s}: {len(R)} flights\n| Flight | Flown | Hazardous / misleading | Wrong matches used | Healthy in the hover | Max from commanded | Loop |\n|---|---|---|---|---|---|---|")
        for r in R:
            lp = r["loop"] or {}
            print(f"| {r['name']} | {'yes' if r['flown'] else 'NO'} | {r['hmi']} / {r['mi']} | {r['wrong_used']} of {r['wrong']} | {r['healthy']:.0%} | {r['off']:.1f} m | "
                  + (f"{lp['seconds']:.0f} s, {lp['legs']} legs, {'healthy' if lp['healthy'] else 'NOT healthy'}" if lp.get("needed") else "not needed") + " |")
        print(f"sum: flown {sum(r['flown'] for r in R)} of {len(R)}; hazardous {sum(r['hmi'] for r in R)}, misleading {sum(r['mi'] for r in R)} in {sum(r['frames'] for r in R)} outputs; "
              f"wrong matches used {sum(r['wrong_used'] for r in R)} of {sum(r['wrong'] for r in R)}; fully healthy hover {sum(r['healthy'] > 0.999 for r in R)}; worst distance {max(r['off'] for r in R):.1f} m; anchor alarms {sum(r['alarms'] for r in R)}")


if __name__ == "__main__":
    main()
