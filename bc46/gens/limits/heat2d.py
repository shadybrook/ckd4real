"""2-D conduction check of the one-temperature board model: 1 mm grid, in-plane k*t of the copper actually on the board, air on the
faces, the R_WIRES path split over the real wire pads, heat put in at the real FET / shunt / PA spots (scaled with the side).
    $K tools/kpy.py gens/limits/heat2d.py   -> gens/limits/heat2d.out      (numpy only, dense solve, seconds)"""
import json, math, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import size_thermal as st
import esc_thermal as et
R_VERT = 1.5      # ESTIMATE: 1 oz pad to the inner planes through ~34 vias of 0.3 mm over ~0.3 mm, C/W per FET

def solve(b, fx, kind, i=10.0, heat=(), v=14.8, fet=st.F4):
    n = int(round(b.side)); sc = n / 46.0; dx = b.side * 1e-3 / n
    cm = st.cover_at(kind, b.side)
    kt = 0.0
    for k, c in cm.items():
        t = et.T_OUT if k in "FB" else et.T_IN
        kt += 390 * t * c / (2 - c)                     # perforated plate (Maxwell, 2-D)
    kt += 0.6 * 1.3e-3                                   # FR4 in plane
    N = n * n; A = np.zeros((N, N)); q = np.zeros(N); idx = lambda x, y: y * n + x
    ga = b.ga / N
    for y in range(n):
        for x in range(n):
            p = idx(x, y); A[p, p] += ga
            for ex, ey in ((1, 0), (0, 1)):
                if x + ex < n and y + ey < n:
                    r = idx(x + ex, y + ey); A[p, p] += kt; A[r, r] += kt; A[p, r] -= kt; A[r, p] -= kt
    def cells(px, py, w, h):
        px *= sc; py *= sc
        xs = [x for x in range(n) if abs(x + .5 - px) <= w / 2] or [min(n - 1, max(0, int(px)))]
        ys = [y for y in range(n) if abs(y + .5 - py) <= h / 2] or [min(n - 1, max(0, int(py)))]
        return [idx(x, y) for x in xs for y in ys]
    w = fx["wires"]; g_b, g_m = 0.36, 0.64               # battery / motor share, from size_thermal.wires at h ~ 40
    bat = [k for k in w if w[k][2] == "Pad_3x4mm"]; mot = [k for k in w if w[k][2] != "Pad_3x4mm"]
    for ks, sh in ((bat, g_b), (mot, g_m)):
        for k in ks:
            c = cells(w[k][0], w[k][1], 3, 3)
            for p in c: A[p, p] += b.gw * sh / len(ks) / len(c)
    pf, pc = b.loss(fet, v, i, 1.0)
    fc = {}
    for r, (px, py, side) in fx["fets"].items():
        c = cells(px, py, 3.2, 3.2); fc[r] = c
        for p in c: q[p] += pf / 3 / len(c)
    s = fx["shunt"]["R1"]; psh = (4 * i) ** 2 * 0.25e-3
    for p in cells(s[0], s[1], 6, 3): q[p] += psh / len(cells(s[0], s[1], 6, 3))
    rest = 4 * pc - psh + b.fixed - sum(h[2] for h in heat)
    q += rest / N
    hc = []
    for px, py, pw in heat:
        c = cells(px, py, 4, 4); hc.append(c)
        for p in c: q[p] += pw / len(c)
    T = np.linalg.solve(A, q) + b.ta
    tf = {r: T[c].mean() for r, c in fc.items()}
    hot = max(tf, key=tf.get)
    return T.mean(), T.min(), T.max(), hot, tf[hot], tf[hot] + pf / 3 * (7.5 + R_VERT), [round(T[c].mean(), 1) for c in hc], kt

if __name__ == "__main__":
    e = json.load(open(H + "/facts_esc46.json")); a = json.load(open(H + "/facts_aio8L.json"))
    ca = {k.replace(".Cu", ""): v[1] for k, v in a["cover"].items()}; caz = {k.replace(".Cu", ""): v[0] for k, v in a["cover"].items()}
    print("10 A, 4S, max RDS(on). lumped Tj = model; 2-D Tj = local board under the hottest FET + pf/3 x (RthJC 7.5 + %.1f)" % R_VERT)
    for sd in (46.1, 40.1, 36.1, 32.1):
        b = st.Board(sd); r = solve(b, e, st.COVER_FIN)
        print("ESC %.0f mm: lumped board %.1f Tj %.1f | 2-D board mean %.1f min %.1f max %.1f, hottest %s local %.1f Tj %.1f  (k*t %.3f W/K)"
              % (sd, *b.steady(st.F4, 14.8, 10)[1:], *r[:6], r[7]))
    fx = 4.33 + 4 * et.V_BAT_MAX * et.I_DRV
    pcb = json.load(open(H + "/aio_spots.json")) if os.path.exists(H + "/aio_spots.json") else {}
    heat = [(pcb["U15"][0], pcb["U15"][1], 5 * 0.45 - 0.2), (pcb["U14"][0], pcb["U14"][1], 0.33), (pcb["U2"][0], pcb["U2"][1], 0.5)] if pcb else []
    for faces in (2, 1):
        b = st.Board(46.1, faces=faces, fixed=fx, cover=ca, coverz=caz, vbat=("In4",), gnd=("In1", "In6"))
        r = solve(b, a, ca, heat=heat)
        print("AIO 8 L 46 mm, %d face(s): lumped board %.1f Tj %.1f | 2-D board mean %.1f min %.1f max %.1f, hottest %s local %.1f Tj %.1f; board under PA / RTC6705 / buck %s"
              % (faces, *b.steady(st.F4, 14.8, 10)[1:], *r[:6], r[6]))
        # current at which the board average reaches the FC parts' 85 C ambient limit
        lo, hi = 0, 30
        for _ in range(40):
            m = (lo + hi) / 2; lo, hi = (m, hi) if b.steady(st.F4, 14.8, m)[1] <= 85 else (lo, m)
        print("   board average reaches 85 C at %.1f A continuous; after 15 A for 4 s from cruise the board is %.1f C" % (lo, b.burst(st.F4, 14.8, 15) - b.loss(st.F4, 14.8, 15, 1)[0] / 3 * b.rs))
