"""Heat of a real board file, not a scaled one: the lumped and the 2-D model of size_thermal.py / heat2d.py on the copper cover and the
FET, shunt and wire-pad positions measured by board_facts.py. 23 Dec 2026.
    $K tools/kpy.py gens/limits/heat_real.py gens/limits/facts_esc40.json [facts.json ...]
heat2d.py scales the 46 mm board's cover and positions to the side; both are switched off here."""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import size_thermal as st, heat2d as h2
st.cover_at = lambda c, side: dict(c)
GATE = 110.0
for f in sys.argv[1:]:
    a = json.load(open(f)); W = a["w"]; k = 46.0 / int(round(W))
    fx = {"fets": {r: [v[0] * k, v[1] * k, v[2]] for r, v in a["fets"].items()}, "wires": {r: [v[0] * k, v[1] * k] + v[2:] for r, v in a["wires"].items()},
          "shunt": {r: [v[0] * k, v[1] * k] for r, v in a["shunt"].items()}}
    ca = {l.replace(".Cu", ""): v[1] for l, v in a["cover"].items()}; cz = {l.replace(".Cu", ""): v[0] for l, v in a["cover"].items()}
    b = st.Board(W, cover=ca, coverz=cz)
    r = h2.solve(b, fx, ca)
    def lim(fn):
        lo, hi = 0.0, 30.0
        for _ in range(30):
            m = (lo + hi) / 2; lo, hi = (m, hi) if fn(m) <= GATE else (lo, m)
        return lo
    print("%s: 4S 10 A lumped Tj %.1f | 2-D hottest %s Tj %.1f, board max %.1f | 110 C at %.2f A lumped, %.2f A 2-D | 15 A for 4 s: %.1f"
          % (a["board"], b.steady(st.F4, 14.8, 10)[2], r[3], r[5], r[2], lim(lambda i: b.steady(st.F4, 14.8, i)[2]), lim(lambda i: h2.solve(b, fx, ca, i=i)[5]) if "--fast" not in sys.argv else 0,
             b.burst(st.F4, 14.8, 15)))
