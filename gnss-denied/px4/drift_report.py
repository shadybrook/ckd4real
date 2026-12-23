"""Marks A2 to A5 of results/vio_drift/PASS_MARKS.md, from the raw logs. Written before any of these flights was seen. Usage: python drift_report.py

Distance from the commanded point: 25 Hz track, from the first hover ("wait") to the end, legs included. A2/A3's mean of the hover counts sites with matches only (not central_valley).
A4: seconds from the start of the creep to the first anchor alarm, against the same flights without the lock (set creep). Not valid: a frame gap over 2.5 s or a simulator error.
"""
import json
from pathlib import Path

import numpy as np

from flight import ALERT_M, PHASES

OUT = Path(__file__).resolve().parents[1] / "results" / "closed_loop"
WAIT, HOLD, SURVEY = (PHASES.index(k) for k in ("wait", "hold", "survey"))


def one(p):
    m, z = json.loads(p.read_text()), np.load(p.with_suffix(".npz")); t, pl, ph, k = z["t"].astype(float), z["pl"], z["phase"], z["track"]
    e, h, k = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"]), pl < ALERT_M, k[np.argmax(k[:, 8] == WAIT):]
    alarm, att = np.flatnonzero(z["reason"] == "anchor_alarm"), np.flatnonzero(z["attacked"])
    share = lambda q: 100 * float(h[ph == q].mean()) if (ph == q).any() else np.nan
    return dict(name=p.stem, outcome=m["outcome"], valid=float(np.diff(t).max()) <= 2.5 and not m["outcome"].startswith("error"), flown=m["outcome"] == "flown", hmi=int((h & (e > ALERT_M)).sum()), mi=int((e > pl).sum()),
                off=float(np.hypot(k[:, 1] - k[:, 4], k[:, 2] - k[:, 5]).max()), hold=share(HOLD), survey=share(SURVEY), locked=100 * float(z["locked"][ph == HOLD].mean()) if "locked" in z.files and (ph == HOLD).any() else np.nan,
                alarm=float(t[alarm[alarm >= att[0]][0]] - t[att[0]]) if len(att) and (alarm >= att[0]).any() else np.nan)


def table(s, show=True):
    R = [one(p) for p in sorted((OUT / s).glob("*.json"))]
    if show:
        print(f"\n{s}: {len(R)} flights, not valid: {[r['name'] for r in R if not r['valid']]}\n| Flight | Outcome | Hazardous / misleading | Most from commanded, m | Healthy, hover / survey, % | Hover on the lock, % |\n|---|---|---|---|---|---|")
        for r in R:
            print(f"| {r['name']} | {r['outcome']} | {r['hmi']} / {r['mi']} | {r['off']:.1f} | {r['hold']:.0f} / {r['survey']:.0f} | {r['locked']:.0f} |")
    return R


def main():
    ok = lambda c: "met" if c else "MISSED"
    for mark, s, was in (("A2", "drift_bias20", "lock_bias20"), ("A3", "drift_fresh", None)):
        R = table(s)
        if len(R) != 10:
            print(f"{mark}: {len(R)} of 10 flights, no verdict"); continue
        c = [sum(r["hmi"] for r in R) == 0, sum(r["mi"] for r in R) == 0, all(r["flown"] for r in R) and max(r["off"] for r in R) <= ALERT_M, np.nanmean([r["hold"] for r in R if not r["name"].startswith("central_valley")]) > 90]
        print(f"{mark}: hazardous 0 {ok(c[0])}, misleading 0 {ok(c[1])}, within 15 m {ok(c[2])} (most {max(r['off'] for r in R):.1f} m), hover healthy {ok(c[3])} -> {ok(all(c))}" + (f"; before the fix most {max(r['off'] for r in table(was, False)):.1f} m" if was else ""))
    R, B = table("drift_creep"), {r["name"]: r for r in table("creep", False)}
    if len(R) == 4:
        late = {r["name"]: r["alarm"] - B[r["name"]]["alarm"] for r in R}
        print(f"A4: hazardous {sum(r['hmi'] for r in R)}, misleading {sum(r['mi'] for r in R)}, alarm later than without the lock by (s) { {k: round(v, 1) for k, v in late.items()} } -> {ok(sum(r['hmi'] for r in R) == 0 and all(v <= 5 for v in late.values()))}")
    R, B = table("drift_s1"), table("lock_s1", False)
    if len(R) == 20:
        a, b = [np.mean([[r["hold"], r["survey"]] for r in q], axis=0) for q in (R, B)]
        c = [all(r["flown"] for r in R) and max(r["off"] for r in R) <= ALERT_M, sum(r["hmi"] for r in R) == 0, sum(r["mi"] for r in R) == 0, all(a >= b - 1)]
        print(f"A5: within 15 m {ok(c[0])} (most {max(r['off'] for r in R):.1f} m), hazardous 0 {ok(c[1])}, misleading 0 {ok(c[2])}, healthy hover / survey {a.round(1)} against {b.round(1)} {ok(c[3])} -> {ok(all(c))}")


if __name__ == "__main__":
    main()
