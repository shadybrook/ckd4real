"""BC46 gate rf_feed: RF lines that are electrically long are 50 ohm grounded coplanar waveguide (PLAN.md section 4;
study/FAB_FACTS.md "RF feeds are not 50 ohm", 21 Dec 2026). Run with KiCad's python through tools/kpy.py:
    <KiCad python> tools/kpy.py loop/check_rf_feed.py <board.kicad_pcb>
Which nets: RF_NETS of gen/bc46.py. A net is a transmission line when its routed length is over lambda/10 at its
frequency (lambda in the board: c / f / sqrt(eps_eff), eps_eff 3.0 for F.Cu over 0.1375 mm 1080 prepreg). Length is the longest
path a signal travels: the longest of the shortest copper routes between any two of the net's pads (owner, 22 Dec
2026), so a branched node (two IC pins tied, forking to two parts) counts by its longest branch pair, not the sum of
its branches; total copper is printed too:
5.8 GHz VTX nets 3.0 mm, 2.4 GHz ELRS / ESP nets 7.2 mm. Shorter nets are lumped and only listed.
For each transmission-line net:
  layer      every track on F.Cu, and no via on the net (a layer change after the PA costs output power)
  width      0.20 mm +/- 10 % (50 ohm at a 0.15-0.20 mm gap over In1.Cu: JLC impedance calculator points,
             FAB_FACTS.md); the fab trims it under impedance control
  reference  In1.Cu GND fill under every point of the track (samples every 0.25 mm)
  coplanar   F.Cu GND copper beside the track on both sides, 0.15-0.35 mm from its edge, for 80 % of its length
  fence      a GND via within 1.2 mm of the track centre on each side, at least every lambda/20 (1.5 mm at 5.8 GHz)
"""
import collections, json, math, os, re, sys
import pcbnew

BOARD = sys.argv[1]
B46 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
src = open(os.path.join(B46, "gen", "bc46.py")).read()
RF = set(eval(re.search(r"^RF_NETS = (\{[^}]*\})", src, re.M).group(1)))
F58 = {"VTX_PAOUT", "VTX_PAFEED", "VTX_ATT_IN", "VTX_ATT_OUT", "PA_IN", "PA_OUT", "VTX_ANT"}
EEFF, C = 3.0, 299.792458                     # mm * GHz
lam = lambda f: C / f / math.sqrt(EEFF)
W0, WTOL, GAP_MIN, GAP_MAX = 0.20, 0.10, 0.15, 0.35
b = pcbnew.LoadBoard(BOARD)
T, MM = (lambda v: v / 1e6), pcbnew.FromMM
gnd_f = [z for z in b.Zones() if z.GetNetname() == "GND" and z.IsOnLayer(pcbnew.F_Cu) and not z.GetIsRuleArea()]
gnd_l2 = [z for z in b.Zones() if z.GetNetname() == "GND" and z.IsOnLayer(pcbnew.In1_Cu) and not z.GetIsRuleArea()]
gvias = [(T(t.GetPosition().x), T(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND"]


def in_zone(zs, layer, x, y):
    p = pcbnew.VECTOR2I(MM(x), MM(y))
    return any(z.HitTestFilledArea(layer, p) for z in zs)


def gnd_copper_f(x, y):
    if in_zone(gnd_f, pcbnew.F_Cu, x, y):
        return True
    p = pcbnew.VECTOR2I(MM(x), MM(y))
    for f in b.GetFootprints():
        for pd in f.Pads():
            if pd.GetNetname() == "GND" and pd.IsOnLayer(pcbnew.F_Cu) and pd.HitTest(p):
                return True
    return False


def path_len(net, trk):
    """Longest pad-to-pad copper path (mm): Dijkstra over track endpoints, vias join layers at one point."""
    import heapq
    key = lambda x, y: (round(x, 3), round(y, 3))
    adj = collections.defaultdict(dict)
    segs = [(T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y)) for t in trk]
    def link(a, c, d):
        if a != c and d < adj[a].get(c, 1e9):
            adj[a][c] = adj[c][a] = d
    for x1, y1, x2, y2 in segs:
        link(key(x1, y1), key(x2, y2), math.hypot(x2 - x1, y2 - y1))
    ends = {key(x, y): (x, y) for s_ in segs for x, y in (s_[:2], s_[2:])}
    for k_, (x, y) in ends.items():                        # T junctions: an end on another segment's middle
        for x1, y1, x2, y2 in segs:
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 1e-6:
                continue
            u = ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / L / L
            if 0 < u < 1 and math.hypot(x - x1 - u * (x2 - x1), y - y1 - u * (y2 - y1)) < 0.002:
                link(k_, key(x1, y1), u * L); link(k_, key(x2, y2), (1 - u) * L)
    pads = [pd for f in b.GetFootprints() for pd in f.Pads() if pd.GetNetname() == net]
    pnode = []
    for i, pd in enumerate(pads):
        n_ = ("pad", i)
        for k_, (x, y) in ends.items():
            if pd.HitTest(pcbnew.VECTOR2I(MM(x), MM(y))):
                link(n_, k_, 0.0)
        pnode.append(n_)
    best = 0.0
    for src in pnode:
        dist, q = {src: 0.0}, [(0.0, 0, src)]
        cnt = 0
        while q:
            d, _, n_ = heapq.heappop(q)
            if d > dist.get(n_, 1e9):
                continue
            for m, w in adj[n_].items():
                if d + w < dist.get(m, 1e9):
                    cnt += 1; dist[m] = d + w; heapq.heappush(q, (d + w, cnt, m))
        best = max([best] + [dist[o] for o in pnode if o in dist and o != src])
    return best


_wf = os.path.join(B46, "gen", "rf_waivers.json")
WAIVERS = {k: v for k, v in (json.load(open(_wf)).items() if os.path.exists(_wf) else []) if not k.startswith("_")}
rows, fails, waived = [], 0, 0
for net in sorted(RF):
    trk = [t for t in b.GetTracks() if t.GetNetname() == net and t.GetClass() != "PCB_VIA"]
    vias = [t for t in b.GetTracks() if t.GetNetname() == net and t.GetClass() == "PCB_VIA"]
    Ltot = sum(T(t.GetLength()) for t in trk)
    L = path_len(net, trk)
    f = 5.8 if net in F58 else 2.44
    lim = lam(f) / 10
    if L <= lim:
        rows.append("info %-12s path %4.1f mm (copper %4.1f) <= lambda/10 %.1f mm at %.2f GHz: lumped (widths %s, vias %d)" % (
            net, L, Ltot, lim, f, sorted({round(T(t.GetWidth()), 2) for t in trk}), len(vias)))
        continue
    bad = []
    off = [t for t in trk if t.GetLayer() != pcbnew.F_Cu]
    if off or vias:
        bad.append("layer: %d tracks off F.Cu, %d vias" % (len(off), len(vias)))
    ws = sorted({round(T(t.GetWidth()), 3) for t in trk})
    if any(abs(w - W0) > W0 * WTOL for w in ws):
        bad.append("width %s mm (want %.2f +/- %d %%)" % (ws, W0, WTOL * 100))
    n = ref_miss = cop = 0
    fence_gap, last = 0.0, {1: 0.0, -1: 0.0}
    for t in trk:
        if t.GetLayer() != pcbnew.F_Cu:
            continue
        x1, y1, x2, y2 = T(t.GetStart().x), T(t.GetStart().y), T(t.GetEnd().x), T(t.GetEnd().y)
        l = math.hypot(x2 - x1, y2 - y1)
        if l < 1e-6:
            continue
        ux, uy = (x2 - x1) / l, (y2 - y1) / l
        nx, ny = -uy, ux
        w = T(t.GetWidth())
        k = max(1, int(l / 0.25))
        for i in range(k + 1):
            x, y = x1 + (x2 - x1) * i / k, y1 + (y2 - y1) * i / k
            n += 1
            if not in_zone(gnd_l2, pcbnew.In1_Cu, x, y):
                ref_miss += 1
            sides = 0
            for s in (1, -1):
                if any(gnd_copper_f(x + s * nx * (w / 2 + d), y + s * ny * (w / 2 + d)) for d in (GAP_MIN + 0.03, 0.25, GAP_MAX)):
                    sides += 1
                near = [v for v in gvias if math.hypot(v[0] - x, v[1] - y) <= 1.2 and ((v[0] - x) * nx + (v[1] - y) * ny) * s > 0]
                last[s] = 0.0 if near else last[s] + l / k
                fence_gap = max(fence_gap, last[s])
            cop += sides == 2
    if n and ref_miss:
        bad.append("reference: %d of %d points without In1.Cu GND under them" % (ref_miss, n))
    if n and cop / n < 0.8:
        pct = 100.0 * cop / n
        w = WAIVERS.get(net)
        if w and w["check"] == "coplanar" and round(pct) >= w["min_percent"]:
            waived += 1
            rows.append("WAIVED %s coplanar %.0f %% (floor %d %%, %s): %s" % (net, pct, w["min_percent"], w["owner"], w["reason"][:90] + "..."))
        else:
            bad.append("coplanar: GND both sides for %.0f %% of the length (want 80 %%%s)" % (
                pct, "; waiver floor %d %%" % w["min_percent"] if w and w["check"] == "coplanar" else ""))
    if fence_gap > lam(f) / 20:
        bad.append("fence: %.1f mm without a GND via (want <= %.1f)" % (fence_gap, lam(f) / 20))
    fails += bool(bad)
    rows.append("%s %-12s path %4.1f mm (copper %4.1f) > lambda/10 %.1f mm at %.2f GHz%s" % ("FAIL" if bad else "PASS", net, L, Ltot, lim, f,
                                                                       "".join("\n       - " + x for x in bad)))
print("\n".join(rows))
nline = sum(1 for r in rows if not r.startswith("info"))
nline = sum(1 for r in rows if r.startswith(("PASS", "FAIL")))
print("rf_feed: %d transmission-line nets, %s%s" % (nline, "PASS" if not fails else "FAIL (%d)" % fails,
                                                   ", %d owner waiver(s) applied (gen/rf_waivers.json)" % waived if waived else ""))
sys.stdout.flush()
os._exit(0 if not fails else 1)
