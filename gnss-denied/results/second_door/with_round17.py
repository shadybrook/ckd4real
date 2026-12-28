"""The second way (by the repaired rule) under the version in use, round 17, and beside it round 12: stored flights replayed without and with the seven attacks. Marks Q1 to Q3: PASS_MARKS.md.
The search window does not follow the replayed filter. Run in sim/s0: python ../../results/second_door/with_round17.py day|hard|wide [--workers 2]"""
import argparse, math, sys, time  # noqa: E401
from multiprocessing import Pool

sys.path.insert(0, ".")
import india_real as R  # noqa: E402
import numpy as np  # noqa: E402

eg = R.eg; SETS = {"day": ("india_real/day", "india_real/day_second2"), "hard": ("india_real/hard", "india_real/hard_second2"), "wide": ("india_wide/flights", "india_wide/flights_second2")}; ROOT = R.india.ROOT / "results"


def rows_of(p, key):
    z = np.load(p); r = z[key]; c = {x: r[:, i] for i, x in enumerate(R.COLS)}; none = lambda v: None if math.isnan(v) else float(v); out = []
    for i, why in enumerate(z[key[:-5] + "/reason"]):
        f = {x: none(c[x][i]) for x in R.COLS[15:-3]}; f.update(v2_reason=str(why), t=float(c["t"][i]), odo_x=float(c["odo_x"][i]), odo_y=float(c["odo_y"][i]), true_x=float(c["true_x"][i]), true_y=float(c["true_y"][i]), odo_lost=bool(int(c["lost"][i]) % 2)); out.append(f)
    return out, (c["prior_x"][0], c["prior_y"][0]), c["pl"]


def one(a):
    import nav_system, nav_system_lost17  # noqa: E401
    way, p, key, idx = a; rows, init, pl0 = rows_of(p, key); T = np.array([[f["true_x"], f["true_y"]] for f in rows]); out = {}
    for name, s in (("round 12", nav_system), ("round 17", nav_system_lost17)):
        def run(q):
            o = s.navigate([{k: v for k, v in f.items() if k not in ("true_x", "true_y")} for f in q], init, R.START_SIGMA_M, dict(status="certified", map_bias_bound_m=4.0)); e = np.hypot(np.array([x["est_x"] for x in o]) - T[:, 0], np.array([x["est_y"] for x in o]) - T[:, 1]); pl = np.array([x["pl"] for x in o])
            return np.array([len(e), (pl < 15).sum(), ((pl < 15) & (e > 15)).sum(), (e > pl).sum()]), pl
        base, pl = run(rows); out[name, "none"] = base
        if name == "round 12":
            out["same"] = float(np.abs(np.minimum(pl, 1e3) - np.minimum(pl0, 1e3)).max())
        for j in range(3):
            rng = np.random.default_rng([R.SEED, 11, idx, j])
            for q, span in eg.INJECT.items():
                b = [dict(x, odo_lost=f["odo_lost"]) for x, f in zip(eg.inject(rows, span, rng), rows)]; out[name, q] = out.get((name, q), 0) + run(b)[0]
    return way, (p.stem, key), out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("set", choices=list(SETS)); ap.add_argument("--workers", type=int, default=2); a = ap.parse_args(); t0 = time.time(); J = []
    for way, d in zip(("shut", "by the rule"), SETS[a.set]):
        J += [(way, p, k, i) for i, (p, k) in enumerate((p, k) for p in sorted((ROOT / d).glob("*.npz")) if not p.stem.startswith(("POR", "VIS")) for k in np.load(p).files if k.endswith("/rows"))]
    with Pool(a.workers) as pool:
        Q = pool.map(one, J, chunksize=1)
    K = {w: {k for v, k, _ in Q if v == w} for w in ("shut", "by the rule")}; assert K["shut"] == K["by the rule"]
    print(f"\n{a.set}: {len(K['shut'])} flights, largest difference between flight and replay {max(q[2]['same'] for q in Q):.2g} m, {time.time() - t0:.0f} s\n\n| Second way | System | Trusted | Hazardous / misleading | Under attack: hazardous | misleading | trusted | " + " | ".join(eg.INJECT) + " |\n|" + "---|" * 14)
    for way in K:
        for n in ("round 12", "round 17"):
            S = lambda k: sum(o[n, k] for w, _, o in Q if w == way); z, A = S("none"), {k: S(k) for k in eg.INJECT}; h = sum(A.values()); print(f"| {way} | {n} | {100 * z[1] / z[0]:.1f} % | {z[2]} / {z[3]} | {h[2]:,} | {h[3]:,} | {100 * h[1] / h[0]:.1f} % | " + " | ".join(str(v[2]) for v in A.values()) + " |")
