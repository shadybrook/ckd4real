"""Flights over wide moving water with the false speed measured on the pictures, without and with the warning told as odo_lost. Marks: results/weather/PASS_MARKS.md, "wide water".
Filter: px4/online.py of branch gnss-denied at 10d6d6d, frame by frame, unpacked into the ignored work folder, no file of it changed. Usage: python weather_wide.py control | both"""
import json
import subprocess
import sys
from multiprocessing import Pool

import numpy as np

from weather_ground_cost import OUT, REV, ROOT, ready

DIR, WINDOW_M = ROOT / "data" / "swarm_work" / "filter_odo_lost_online", 60.0


def fly(rows, lost, info, true, system):
    """One flight. Hazardous, misleading, trusted outputs, frames, frames told as lost, matches left out as too far, largest error while trusted."""
    online, eg = system; f = online.OnlineFilter((rows[0]["prior_x"], rows[0]["prior_y"]), eg.INIT_SIGMA_M, info); O = []; far = 0
    for r, w, T in zip(rows, lost, true):
        p = f.predict_xy(r["odo_x"], r["odo_y"], r["t"], bool(w)); r = dict(r, **({"odo_lost": True} if w else {}))
        if np.hypot(*(p - T)) > WINDOW_M:
            far += not r["v2_reason"]; r["v2_reason"] = "too_far"
        o = f.step(r); O.append((np.hypot(o["est_x"] - T[0], o["est_y"] - T[1]), o["pl"]))
    e, pl = np.array(O).T; a = pl < eg.ALERT_M; return [int((a & (e > eg.ALERT_M)).sum()), int((e > pl).sum()), int(a.sum()), len(rows), int(sum(lost)), int(far), float(np.where(a, e, 0).max())]


def job(a):
    name, k, share, c, infos, D, both = a; sys.path.insert(0, str(DIR / "gnss-denied" / "px4")); import online, evaluate_gauntlet as eg
    assert str(DIR) in online.__file__; t = c["t"].astype(float); true = np.stack([c["true_x"], c["true_y"]], 1).astype(float); odo = np.stack([c["odo_x"], c["odo_y"]], 1).astype(float); num = [q for q in c if q in eg.VISIBLE or q.startswith(("fix_", "v2_", "prior_"))]; R = []
    base = [{q: (str(c[q][i]) if c[q].dtype.kind in "US" else None if np.isnan(c[q][i]) else float(c[q][i])) for q in num} | dict(t=float(t[i])) for i in range(len(t))]
    for speed, fit, shift, cause in D:
        o = odo + np.concatenate([np.zeros((1, 2)), np.cumsum(shift, 0)]); rows = [dict(r, odo_x=float(x), odo_y=float(y)) for r, (x, y) in zip(base, o)]; lost = np.array([((cause <= x + 1e-6) & (cause > x - 10)).any() for x in t])
        for bound, info in infos.items():
            for told in (False, True)[:1 + both]:
                R.append(dict(name=name, k=k, share=share, speed=speed, fit=fit, bound=bound, told=told, out=fly(rows, lost if told else np.zeros(len(t), bool), info, true, (online, eg))))
    return R


def jobs(both):
    import weather_ground_alarm as wa, weather_inertial as wi, weather_new as wn, weather_fly as wf
    chk = json.loads((OUT / "veraval_map_check.json").read_text())
    for p in sorted((wn.WORK / "water").glob("*.npz")):
        name, k = p.stem.rsplit("_", 1); k = int(k); z = np.load(p); z = {m: z[m] for m in wa.STEP}
        for share in (0.3, 0.5, 0.7):
            c = np.load(wn.WORK / f"matches{100 * share:.0f}" / f"{p.stem}.npz"); c = {q: c[q] for q in c.files}; t = c["t"].astype(float); n = len(t) - 1; inc = lambda a, b: np.diff(np.stack([c[a], c[b]], 1).astype(float), axis=0); own = (inc("odo_x", "odo_y") - inc("true_x", "true_y")) / 0.5; none = np.zeros((0,)); D = []
            for j, s in enumerate(wn.WATER):
                if s[2] == share:
                    r, l = z["short"][j], z["long"][j]; m = len(r); assert np.allclose(r[:min(m, n), 0], t[1:1 + min(m, n)]) and abs(m - n) <= 4, (m, n)
                    pad = lambda x: np.concatenate([x, np.zeros((max(n - len(x), 0), 2))])[:n]; w = np.concatenate([own, np.zeros((max(m - n, 0), 2))])[:m]; cause = wi.causes(z, j, k, "calm", own=w) if both else none
                    D += [(s[1]["v"], "0.5 s", pad(np.nan_to_num(r[:, 1:3]).astype(float)), cause), (s[1]["v"], "2 s", pad(np.repeat(np.nan_to_num(l[:, 1:3]).astype(float) / 4, 4, 0)), cause)]
            D.append((0.0, "not dragged", np.zeros((n, 2)), none)); yield name, k, share, c, dict(main=dict(status="certified", map_bias_bound_m=4.0), check=chk[name]), D, both


def report(R, both):
    L = ["# Flights over wide moving water", "", f"{len({(r['name'], r['k']) for r in R})} new Veraval flights at 100 m, filter of gnss-denied {REV}. Hazardous / misleading: runs with at least one such output, outputs in brackets.", ""]
    def cell(q):
        o = np.array([r["out"] for r in q]); return f"{(o[:, 0] > 0).sum()} ({o[:, 0].sum()}) / {(o[:, 1] > 0).sum()} ({o[:, 1].sum()}) | {100 * o[:, 2].sum() / o[:, 3].sum():.1f} %", int((o[:, 0] > 0).sum())
    for bound, title in (("main", "fixed 4 m"), ("check", "the map check's own")):
        L += [f"## Map bound: {title}", "", "| Fits over | Water | Share | Runs | Without warning: hazardous / misleading runs (outputs) | Trusted | With warning: hazardous / misleading | Trusted | Time told as lost |", "|" + "---|" * 9]
        for fit in ("0.5 s", "2 s", "not dragged"):
            for v, s in [(None, None)] + sorted({(r["speed"], r["share"]) for r in R if r["fit"] == fit}):
                q = [r for r in R if r["bound"] == bound and r["fit"] == fit and (v is None or (r["speed"], r["share"]) == (v, s))]; a, b = ([r for r in q if r["told"] == w] for w in (False, True)); x, n = cell(a); y, m = cell(b) if both else ("- | -", None)
                L.append(f"| {fit} | " + ("**all** | |" if v is None else f"{v:g} m/s | {100 * s:.0f} % |") + f" {len(a)} | {x} | {y} | {100 * sum(r['out'][4] for r in b) / max(sum(r['out'][3] for r in b), 1):.0f} % |")
                if v is None and fit != "not dragged":
                    print(f"W1 {bound} {fit}: control {n} hazardous runs of {len(a)}" + (f", with warning {m}: {100 * (1 - m / n):.0f} % fewer" if both and n else ""))
        L.append("")
    print("\n".join(L)); (OUT / ("wide_water.md" if both else "wide_water_control.md")).write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    both = sys.argv[1] == "both"
    if not (DIR / REV).exists():
        DIR.mkdir(parents=True, exist_ok=True); top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=ROOT, text=True).strip()
        a = subprocess.run(["git", "archive", REV, "gnss-denied/sim/s0", "gnss-denied/px4"], cwd=top, capture_output=True, check=True); subprocess.run(["tar", "x", "-C", DIR], input=a.stdout, check=True); (DIR / REV).touch()
    J = list(jobs(both)); import weather_ground_cost as wc; wc.DIR = DIR
    with Pool(3, initializer=ready) as pool:
        R = [r for q in pool.imap(job, J) for r in q]
    (ROOT / "data" / "swarm_work" / f"wide_{sys.argv[1]}.json").write_text(json.dumps(R)); report(R, both)
