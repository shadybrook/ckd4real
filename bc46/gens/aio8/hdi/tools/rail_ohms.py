"""Track resistance from a rail's source pad to every IC supply pad, one or more boards side by side. 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/rail_ohms.py <NET=REF.PAD,...> <board.kicad_pcb> [<board> ...]
Tracks and vias only (zones of the net count as one node where a track or via touches them). 1 oz outer 0.49 mOhm/sq,
2 oz inner (0.061 mm) 0.28 mOhm/sq, 0.20 mm via 1.6 mm deep about 1.3 mOhm. It compares boards; it is not a gate."""
import sys, pcbnew, collections, numpy as np
from shapely.geometry import Point, LineString
SRC = dict(a.split("=") for a in sys.argv[1].split(","))
def solve(path, net, src):
    b = pcbnew.LoadBoard(path); M = lambda p: (round(p.x / 1e6, 4), round(p.y / 1e6, 4)); idx = {}; par = []; R = []
    def node(k):
        if k not in idx: idx[k] = len(par); par.append(len(par))
        return idx[k]
    def find(i):
        while par[i] != i: i = par[i]
        return i
    def join(i, j): par[find(i)] = find(j)
    T = [t for t in b.GetTracks() if t.GetNetname() == net]; pads = [p for p in b.GetPads() if p.GetNetname() == net]
    pts = collections.defaultdict(set)
    CU = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
    for t in T:
        if t.GetClass() == "PCB_VIA":
            for l in CU: pts[l].add(M(t.GetPosition()))
        else: pts[t.GetLayer()] |= {M(t.GetStart()), M(t.GetEnd())}
    for t in T:
        if t.GetClass() == "PCB_VIA":
            p = M(t.GetPosition()); d = t.GetDrill() / 1e6
            for i, j in zip(CU, CU[1:]): R.append((node((i, p)), node((j, p)), 1.3e-3 / 5 * .2 / d))
            for l in CU:
                for q in pts[l]:
                    if q != p and Point(q).distance(Point(p)) < t.GetWidth(pcbnew.F_Cu) / 2e6 - .02: join(node((l, p)), node((l, q)))
            continue
        a, c = M(t.GetStart()), M(t.GetEnd()); l = t.GetLayer(); w = t.GetWidth() / 1e6
        if a == c: node((l, a)); continue
        ls = LineString([a, c]); on = sorted({(round(ls.project(Point(q)), 4), q) for q in pts[l] if ls.distance(Point(q)) < w / 2})
        rs = .49e-3 if l in (pcbnew.F_Cu, pcbnew.B_Cu) else .28e-3
        for (s0, q0), (s1, q1) in zip(on, on[1:]):
            if s1 - s0 < 1e-3: join(node((l, q0)), node((l, q1)))
            else: R.append((node((l, q0)), node((l, q1)), rs * (s1 - s0) / w))
    for p in pads:
        k = node(("pad", p.GetParentFootprint().GetReference() + "." + p.GetNumber()))
        for l in CU:
            if p.IsOnLayer(l):
                for q in pts[l]:
                    if p.HitTest(pcbnew.VECTOR2I(int(round(q[0] * 1e6)), int(round(q[1] * 1e6)))): join(k, node((l, q)))
    z = [z for z in b.Zones() if z.GetNetname() == net and not z.GetIsRuleArea()]
    for n, zz in enumerate(z):
        for l in CU:
            if zz.IsOnLayer(l):
                poly = zz.GetFilledPolysList(l)
                for q in pts[l]:
                    if poly.Contains(pcbnew.VECTOR2I(int(q[0] * 1e6), int(q[1] * 1e6))): join(node(("zone", n, l)), node((l, q)))
    roots = sorted({find(i) for i in range(len(par))}); pos = {r: k for k, r in enumerate(roots)}; n = len(roots); G = np.zeros((n, n))
    for i, j, r in R:
        i, j = pos[find(i)], pos[find(j)]
        if i != j: g = 1 / r; G[i, i] += g; G[j, j] += g; G[i, j] -= g; G[j, i] -= g
    s = pos[find(idx[("pad", src)])]; P = np.linalg.pinv(G); out = {}
    for k, i in idx.items():
        if k[0] == "pad" and k[1][0] == "U" and k[1] != src: j = pos[find(i)]; out[k[1]] = 1e3 * (P[s, s] + P[j, j] - 2 * P[s, j])
    return out
for net, src in SRC.items():
    r = [solve(p, net, src) for p in sys.argv[2:]]
    print("%s from %s, mOhm: worst %s" % (net, src, " | ".join("%.0f" % max(x.values(), default=0) for x in r)))
    for k in sorted(r[0], key=lambda k: -max(x.get(k, 0) for x in r)): print("   %-8s %s" % (k, "  ".join("%6.0f" % x.get(k, -1) for x in r)))
