"""The loop that lets the software learn from its own mistakes. Four steps, always the same:
  collect  every stored practice flight is read; every second without a trusted position gets a cause, every hazardous, misleading or wrong output is a failure. -> results/loop/BOARD.md, worst first
  keep     the failures and the worst flights of each cause go into results/loop/regressions.json and never leave it
  (a change is built for the cause at the top: marks first, at most two tries per cause, tried on kept flights, judged on new ones)
  check    the filter as it is now flies all kept flights again: nothing kept may get worse. Before every change that is taken into use.
Finals and sealed ground are never read: names in SEALED. A cause is named with the help of the truth; the software itself never sees it.
Usage: python loop.py collect | check [--workers 2] [--system nav_system]"""
import argparse
import json
import math
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "results" / "loop"; SEALED = ("POR", "VIS", "phayeng"); RATE = 2.0
SETS = {"India, ordinary day": "results/india_real/day", "India, hard weather": "results/india_real/hard", "India, monsoon, odometry from pictures": "results/india_live/monsoon_seen", "India, winter fog, odometry from pictures": "results/india_live/winter_seen",
        "India, summer haze, odometry from pictures": "results/india_live/summer_seen", "India, dusk, odometry from pictures": "results/india_live/dusk_seen", "India, day, odometry from pictures": "results/india_live/day_seen", "India, hard, odometry from pictures": "results/india_live/hard_seen", "13 areas of India": "results/india_wide/flights"}
WORST = 3                                                                        # flights kept per set and cause


def flights(folder):
    import india_real as R
    for p in sorted((ROOT / folder).glob("*.npz")):
        if not p.stem.startswith(SEALED):
            z = np.load(p)
            for k in z.files:
                if k.endswith("/rows") and z[k].shape[1] == len(R.COLS):
                    yield str(p.relative_to(ROOT)), k, {x: z[k][:, i] for i, x in enumerate(R.COLS)}, z[k[:-5] + "/reason"]


def causes(c, why):
    """One word per frame without a trusted position, "" for the others."""
    told, far, hit = c["lost"].astype(int) % 2 == 1, np.hypot(c["prior_x"] - c["true_x"], c["prior_y"] - c["true_y"]) > 60, c["accepted"] > 0; off = np.hypot(c["v2_est_x"] - c["shot_x"], c["v2_est_y"] - c["shot_y"]); out = []
    for i in range(len(why)):
        w = str(why[i]); out.append("" if c["pl"][i] < 15 else "motion sensing lost" if told[i] else "no picture" if w == "no_picture" else "drifted out of the search window" if far[i] else "matched and used, not yet sure enough" if c["used"][i] else ("right" if off[i] <= 10 else "wrong") + " match refused by the filter" if hit[i]
                                 else "no match: fog under 1 km" if c["visibility"][i] < 1 else f"no match: {w or 'gates'}")
    return np.array(out)


def collect():
    OUT.mkdir(parents=True, exist_ok=True); old = json.loads((OUT / "regressions.json").read_text()) if (OUT / "regressions.json").exists() else {}; keep, text, total = dict(old), [], Counter()
    for name, folder in SETS.items():
        S, T, n, ok, bad = Counter(), defaultdict(list), 0, 0, []
        for p, k, c, why in flights(folder):
            q = causes(c, why); e = np.hypot(c["est_x"] - c["true_x"], c["est_y"] - c["true_y"]); a = c["pl"] < 15; off = np.hypot(c["v2_est_x"] - c["shot_x"], c["v2_est_y"] - c["shot_y"]); f = dict(hazardous=int((a & (e > 15)).sum()), misleading=int((e > c["pl"]).sum()), wrong=int(((c["accepted"] > 0) & (off > 10)).sum())); n += len(q); ok += int(a.sum())
            for w, m in Counter(q[q != ""]).items():
                S[w] += m; T[w].append((m, p, k))
            if any(f.values()):
                bad.append((f, p, k)); keep.setdefault(f"{p}|{k}", dict(why=f"failure: {f}", trusted=int(a.sum()), **f))
            T["all"].append((0, p, k))
        if not n:
            continue
        for w, L in T.items():
            for m, p, k in sorted(L, reverse=True)[:WORST] if w != "all" else []:
                keep.setdefault(f"{p}|{k}", dict(why=f"{m / RATE:.0f} s: {w}", **{x: v for x, v in measure(p, k).items()}))
        F = {x: sum(b[0][x] for b in bad) for x in ("hazardous", "misleading", "wrong")}; total.update(S); text.append(f"\n## {name}\n\n{len(T['all'])} flights, {n / RATE / 60:.0f} min. Trusted **{100 * ok / n:.1f} %**. Failures: hazardous {F['hazardous']}, misleading {F['misleading']}, matches over 10 m off that passed the front end {F['wrong']}.\n\n| Not trusted because | Share of all time |\n|---|---|\n" + "\n".join(f"| {w} | {100 * m / n:.1f} % |" for w, m in S.most_common(8)))
    s = sum(total.values()); head = f"# Loop board: what costs us most\n\nMade by `sim/s0/loop.py collect` from every stored practice flight of the version in use. Simulated flights over real satellite photos. {len(keep)} flights are kept as regressions.\n\n| All sets together, time without a trusted position | Share |\n|---|---|\n" + "\n".join(f"| {w} | {100 * m / s:.1f} % |" for w, m in total.most_common(10)) + "\n"
    (OUT / "BOARD.md").write_text(head + "\n".join(text) + "\n"); (OUT / "regressions.json").write_text(json.dumps(keep, indent=0)); print(head)


def measure(p, k):
    import india_real as R
    m = R.measure(np.load(ROOT / p)[k]); return {x: m[x] for x in ("trusted", "hazardous", "misleading", "wrong")}


def again(a):
    """The stored odometry and matches of one kept flight through the filter as it is now. The search does not follow the filter; a recorded flight without a change comes out the same."""
    import importlib, india_real as R  # noqa: E401
    p, k, system = a; nav_system = importlib.import_module(system); z = np.load(ROOT / p); r = z[k]; c = {x: r[:, i] for i, x in enumerate(R.COLS)}; num = lambda v: None if math.isnan(v) else float(v); rows = [dict({x: num(c[x][i]) for x in R.COLS[15:-3]}, v2_reason=str(w), t=float(c["t"][i]), odo_x=float(c["odo_x"][i]), odo_y=float(c["odo_y"][i]), odo_lost=bool(int(c["lost"][i]) % 2)) for i, w in enumerate(z[k[:-5] + "/reason"])]
    o = nav_system.navigate(rows, (c["prior_x"][0], c["prior_y"][0]), R.START_SIGMA_M, dict(status="certified", map_bias_bound_m=4.0)); e = np.array([math.hypot(x["est_x"] - u, x["est_y"] - v) for x, u, v in zip(o, c["true_x"], c["true_y"])]); pl = np.array([x["pl"] for x in o]); return f"{p}|{k}", dict(trusted=int((pl < 15).sum()), hazardous=int(((pl < 15) & (e > 15)).sum()), misleading=int((e > pl).sum()))


def check(workers, system="nav_system"):
    keep = json.loads((OUT / "regressions.json").read_text())
    with Pool(workers) as pool:
        N = dict(pool.map(again, [(*q.split("|"), system) for q in keep], chunksize=4))
    worse = [q for q in N if any(N[q][x] > keep[q][x] for x in ("hazardous", "misleading"))]; a, b = sum(keep[q]["trusted"] for q in N), sum(N[q]["trusted"] for q in N)
    print(f"{len(N)} kept flights: trusted outputs {a} -> {b}, hazardous {sum(keep[q]['hazardous'] for q in N)} -> {sum(v['hazardous'] for v in N.values())}, misleading {sum(keep[q]['misleading'] for q in N)} -> {sum(v['misleading'] for v in N.values())}"); print("NOTHING KEPT GOT LESS SAFE" if not worse else "WORSE: " + "; ".join(worse[:10])); raise SystemExit(bool(worse))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("collect", "check")); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--system", default="nav_system"); a = ap.parse_args(); collect() if a.what == "collect" else check(a.workers, a.system)
