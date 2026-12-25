"""Marks F1 to F9 of results/vio_loss/FLIGHT_MARKS.md, counted from the raw flight files. Shares no code with the flights or loss_flights.py.

python loss_judge.py ../results/vio_loss/flights_try2
"""
import json
import sys
from pathlib import Path

import numpy as np

LIMIT = 15.0


def read(q):
    m, z = json.loads(q.read_text()), np.load(q.with_suffix(".npz")); t = z["t"].astype(float); gone = np.flatnonzero(z["lost"]); a, b = int(gone[0]), int(gone[-1])
    err, good = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"]), z["pl"] < LIMIT; start = next(s for s, e in m["events"] if e == "phase survey") + 20.0; secs = m["vio_loss"]["seconds"]
    modes = [(s - start, int(e.split()[1])) for s, e in m["events"] if e.startswith("mode") and s > start]; left = next((s for s, k in modes if k != 6), None); back = next((s for s, k in modes if k == 6), None)
    r = dict(name=q.stem, told=m["vio_loss"]["told"], secs=secs, hazardous=int((good & (err > LIMIT)).sum()), misleading=int((err > z["pl"]).sum()), while_gone=int(good[a:b + 1].sum()), before=bool(good[a - 1]), again=bool(good[b + 1:].any()),
             left=left, back=back, stopped=m["outcome"] != "flown", outcome=m["outcome"], outputs=len(t), trusted=int(good.sum()))
    h, th = z["track"][:, 3], z["track"][:, 0]; k = int(np.searchsorted(th, start)); r.update(low=float(h[k] - h[k:].min()), high_end=float(abs(h[-1] - h[k])))
    off = np.hypot(z["px4_x"] - z["true_x"], z["px4_y"] - z["true_y"]); r["off_worst"], r["off_end"], r["set"] = float(off[a:].max()), float(off[-1]), m.get("position_set"); run, since = None, None
    for i in range(b + 1, len(t)):                                              # the first 10 s of unbroken trust after the loss
        since = None if not good[i] else t[i] if since is None else since
        if since is not None and t[i] - since >= 10.0:
            run = i; break
    first = np.flatnonzero(good[b + 1:]); r["judged"] = bool(len(first)) and t[-1] - t[b + 1 + first[0]] >= 30.0 and run is not None and t[run] + 15 < t[-1]; r["after"] = float(off[t >= t[run] + 15].max()) if r["judged"] else None
    return r


if __name__ == "__main__":
    R = [read(q) for q in sorted(Path(sys.argv[1]).glob("*.json"))]; told = [r for r in R if r["told"]]; of = lambda s, t=True: [r for r in R if r["secs"] == s and r["told"] == t]; show = lambda k, S: ", ".join("-" if r[k] is None else f"{r[k]:.1f}" for r in S)
    print(f"{len(R)} flights ({len(told)} told), {sum(r['outputs'] for r in R)} outputs, not flown to the end: {[r['name'] + ': ' + r['outcome'] for r in R if r['stopped']]}")
    print("F1 told: hazardous", sum(r["hazardous"] for r in told), "misleading", sum(r["misleading"] for r in told), "of", sum(r["outputs"] for r in told), "outputs,", sum(r["trusted"] for r in told), "trusted")
    print("F2 told: trusted while gone", sum(r["while_gone"] for r in told))
    print("F3 1.5 s: stays in OFFBOARD", sum(r["left"] is None for r in of(1.5)), "of", len(of(1.5)))
    S = of(5.0) + of(15.0); print("F4 5 and 15 s: leaves within 4 s and is back within 5 s after the odometry:", sum(r["left"] is not None and r["left"] <= 4 and r["back"] is not None and r["back"] <= r["secs"] + 5 for r in S), "of", len(S), "| left after", show("left", S), "| back after", show("back", S))
    B = [r for r in told if r["before"]]; print("F5 told: trusted again", sum(r["again"] for r in B), "of", len(B), f"= {100 * sum(r['again'] for r in B) / max(len(B), 1):.0f} %")
    print("F6 told: stopped", sum(r["stopped"] for r in told))
    C = [r for r in of(15.0, False) if r["before"]]; print("F7 control: trusted while gone in", sum(r["while_gone"] > 0 for r in C), "of", len(C), "; hazardous", sum(r["hazardous"] for r in of(15.0, False)), "misleading", sum(r["misleading"] for r in of(15.0, False)))
    print("F8 15 s told: height lost", show("low", of(15.0)), "| end against before", show("high_end", of(15.0)))
    J = [r for r in of(15.0) if r["judged"]]; print("F9 15 s told: PX4 off its true place from 15 s after 10 s of trust on:", show("after", J), f"({len(J)} flights judged) | worst before", show("off_worst", of(15.0)), "| at the end", show("off_end", of(15.0)), "| set:", [r["set"] for r in of(15.0)])
