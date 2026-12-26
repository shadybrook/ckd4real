"""The flights over Veraval with the second way: shut, open everywhere, by the rule asked at the mirrored place (the fault of 2026-12-26), by the rule as written. Run in sim/s0: python ../../results/second_door/repaired.py day|hard"""
import sys

import numpy as np

sys.path.insert(0, ".")
import india_real as R  # noqa: E402

lev = sys.argv[1]; c = lambda r, x: r[:, R.COLS.index(x)]
load = lambda d: {(p.stem, k): z[k] for p in sorted((R.OUT / d).glob("*.npz")) for z in [np.load(p)] for k in z.files if k.endswith("/rows")}
alone = lambda r: (c(r, "accepted") > 0) & (np.isclose(c(r, "v2_ncc_margin"), 0.15, atol=1e-6) | np.isclose(c(r, "v2_ncc_best"), 0.2, atol=1e-6))
off = lambda r: np.hypot(c(r, "v2_est_x") - c(r, "shot_x"), c(r, "v2_est_y") - c(r, "shot_y"))
names = [(n, d) for n, d in (("shut", lev), ("open everywhere", f"{lev}_second"), ("mirrored (faulty)", f"{lev}_second2_mirror_fault"), ("**by the rule**", f"{lev}_second2")) if (R.OUT / d).exists()]; D = {n: load(d) for n, d in names}; K = sorted(D["**by the rule**"])
print(f"{lev}, {len(K)} flights\n\n| Second way | Matched | Over 10 m off, all | second way alone | Trusted | under 10 m | Hazardous / misleading / trusted while lost | Largest error while trusted | Never trusted |\n|" + "---|" * 9)
for n, v in D.items():
    assert all(np.array_equal(c(v[k], "true_x"), c(D["shut"][k], "true_x")) for k in K); M = [R.measure(v[k]) for k in K]; S = lambda q: sum(m[q] for m in M); N = S("frames"); a = [alone(v[k]) for k in K]; o = [off(v[k]) for k in K]; al, wl = sum(int(x.sum()) for x in a), sum(int((y[x] > 10).sum()) for x, y in zip(a, o))
    print(f"| {n} | {100 * S('accepted') / N:.1f} % | {S('wrong')} of {S('accepted'):,} | {wl} of {al:,}" + (f" = {100 * wl / al:.3f} %" if al else "") + f" | {100 * S('trusted') / N:.1f} % | {100 * S('under10') / N:.1f} % | {S('hazardous')} / {S('misleading')} / {S("trusted_lost")} | {max((x for m in M for x in m['err']), default=float('nan')):.1f} m | {sum(m['trusted'] == 0 for m in M)} |")
B = sorted({k[0] for k in K}); print("\nTrusted per block, in the same order: " + ", ".join(f"{b} " + " / ".join(f"{100 * sum(R.measure(v[k])['trusted'] for k in K if k[0] == b) / sum(len(v[k]) for k in K if k[0] == b):.0f}" for v in D.values()) for b in B))
