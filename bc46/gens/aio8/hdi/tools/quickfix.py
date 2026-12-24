"""Scripted quick fixes for short opens (study/FC2_FIX_LIST.md sections 1 and 2): plan copper for one open, or add it.
    <kicad python> tools/quickfix.py plan  <board> <drc.json> <out.json>   candidates for every quick-fixable open
    <kicad python> tools/quickfix.py apply <board> <cand.json> <i>         add candidate i to <board>, refill, save
Driven by tools/quickfix_run.py, which keeps a fix only if KiCad DRC shows one open fewer and no new violation.
A quick-fixable open: a straight segment on one signal layer, with at most a via near each end (an escape track from the
end to the via on the end's own layer), all clear of other nets' tracks, vias and pads at the net's own width, 0.15 mm
clearance (the strictest on the board), and vias clear of copper by 0.15 mm and of holes by the 0.25 mm hole rule,
and out of rule areas that forbid vias or tracks (the no-via areas under J2, J3 and U12 on the FC).
No via inside a pad (no via-in-pad: it would need filled vias). Pours and planes refill, so they are not obstacles.
Every pcbnew process here does one job and ends with os._exit: KiCad 10's SWIG types break after ZONE_FILLER, and
Python can segfault in Py_FinalizeEx (16 Dec 2026, study/SPLIT.md).
"""
import json, math, os, re, sys
import pcbnew

mm, nm = pcbnew.ToMM, pcbnew.FromMM
CLR, HOLE_CLR, INNER_MIN_W = 0.15, 0.25, 0.15
RADII = (0.0, 0.45, 0.6, 0.8, 1.0, 1.3)
ANGLES = [k * math.pi / 8 for k in range(16)]


def load(path):
    b = pcbnew.LoadBoard(path)
    cu = [b.GetLayerName(l) for l in b.GetEnabledLayers().CuStack()]
    planes = {b.GetLayerName(z.GetLayer()) for z in b.Zones()
              if not z.GetIsRuleArea() and b.GetLayerName(z.GetLayer()).startswith("In")}
    return b, cu, planes


def plan(board, drc_path, out):
    b, cu, planes = load(board)
    SIG = [L for L in cu if L not in planes]
    LID = {L: b.GetLayerID(L) for L in cu}
    bb = b.GetBoardEdgesBoundingBox()
    edge = (mm(bb.GetLeft()) + 0.35, mm(bb.GetTop()) + 0.35, mm(bb.GetRight()) - 0.35, mm(bb.GetBottom()) - 0.35)
    width, via = {}, {}
    items = []                                  # (net, kind, layers, item, bbox, label, has_hole)
    def box(it):
        r = it.GetBoundingBox()
        return (mm(r.GetLeft()), mm(r.GetTop()), mm(r.GetRight()), mm(r.GetBottom()))
    for t in b.GetTracks():
        n = t.GetNetname()
        if t.GetClass() == "PCB_VIA":
            d = (mm(t.GetWidth(pcbnew.F_Cu)), mm(t.GetDrillValue()))
            via[n] = max(via.get(n, (0, 0)), d)
            items.append((n, "via", set(cu), t, box(t), "via", True))
        else:
            L = b.GetLayerName(t.GetLayer())
            width[n] = max(width.get(n, 0), mm(t.GetWidth()))
            items.append((n, "track", {L}, t, box(t), "track", False))
    for fp in b.GetFootprints():
        for p in fp.Pads():
            Ls = {b.GetLayerName(l) for l in p.GetLayerSet().CuStack()} & set(cu)
            items.append((p.GetNetname(), "pad", Ls, p, box(p), "%s.%s" % (fp.GetReference(), p.GetNumber()),
                          mm(p.GetDrillSize().x) > 0))

    keepout = [(z, z.GetDoNotAllowVias(), z.GetDoNotAllowTracks(), {b.GetLayerName(l) for l in z.GetLayerSet().CuStack()})
               for z in list(b.Zones()) + [z for fp in b.GetFootprints() for z in fp.Zones()] if z.GetIsRuleArea()]
    def in_keepout(p, vias=False, layer=None):
        v = pcbnew.VECTOR2I(nm(p[0]), nm(p[1]))
        for z, nv, nt, Ls in keepout:
            if ((vias and nv) or (layer and nt and layer in Ls)) and z.Outline().Contains(v):
                return True
        return False

    def near(x0, y0, x1, y1, m):
        return [i for i in items if i[4][0] - m <= max(x0, x1) and i[4][2] + m >= min(x0, x1)
                and i[4][1] - m <= max(y0, y1) and i[4][3] + m >= min(y0, y1)]

    def seg_clear(net, L, a, z, w):
        if L.startswith("In"):
            w = max(w, INNER_MIN_W)
        steps = max(2, int(math.hypot(z[0] - a[0], z[1] - a[1]) / 0.1))
        if any(in_keepout((a[0] + (z[0] - a[0]) * k / steps, a[1] + (z[1] - a[1]) * k / steps), layer=L) for k in range(steps + 1)):
            return False
        seg = pcbnew.SHAPE_SEGMENT(pcbnew.VECTOR2I(nm(a[0]), nm(a[1])), pcbnew.VECTOR2I(nm(z[0]), nm(z[1])), nm(w))
        for n, kind, Ls, it, bx, lab, hole in near(a[0], a[1], z[0], z[1], w / 2 + CLR + 0.05):
            if n == net or L not in Ls:
                continue
            if it.GetEffectiveShape(LID[L]).Collide(seg, nm(CLR) - 1):
                return False
            if hole and kind == "pad" and it.GetEffectiveHoleShape().Collide(seg, nm(HOLE_CLR) - 1):
                return False
        return True

    def via_ok(net, p, vd, vdr):
        if not (edge[0] <= p[0] <= edge[2] and edge[1] <= p[1] <= edge[3]) or in_keepout(p, vias=True):
            return False
        c = pcbnew.VECTOR2I(nm(p[0]), nm(p[1]))
        pad_c, hole_c = pcbnew.SHAPE_CIRCLE(c, nm(vd / 2)), pcbnew.SHAPE_CIRCLE(c, nm(vdr / 2))
        for n, kind, Ls, it, bx, lab, hole in near(p[0], p[1], p[0], p[1], vd / 2 + HOLE_CLR + 0.05):
            for L in Ls:
                if L in planes:
                    continue
                sh = it.GetEffectiveShape(LID[L])
                if n == net:
                    if kind == "pad" and sh.Collide(pad_c, 0):
                        return False                    # no via-in-pad
                    continue
                if sh.Collide(pad_c, nm(CLR) - 1) or sh.Collide(hole_c, nm(HOLE_CLR) - 1):
                    return False
            if n != net and hole and it.GetEffectiveHoleShape().Collide(hole_c, nm(HOLE_CLR) - 1):
                return False
        return True

    def parse(it):
        d = it["description"]
        net = re.search(r"\[([^\]]+)\]", d).group(1)
        m = re.search(r" on ([A-Za-z0-9.]+)", d)
        return net, (m.group(1) if m else "?"), (it["pos"]["x"], it["pos"]["y"]), d

    res = []
    for u in json.load(open(drc_path))["unconnected_items"]:
        (net, la, pa, da), (_, lz, pz, dz) = (parse(i) for i in u["items"])
        if la not in cu or lz not in cu:
            continue
        w = round(width.get(net, 0.15), 3)
        vd, vdr = via.get(net) or (mm(b.GetDesignSettings().GetCurrentViaSize()), mm(b.GetDesignSettings().GetCurrentViaDrill()))

        def ends(p, Lp, L):
            """Ways to reach layer L from end p on layer Lp: [(via point or None, escape length)]."""
            if Lp == L:
                return [(None, 0.0)]
            out = []
            for r in RADII:
                for ang in (ANGLES if r else [0.0]):
                    v = (p[0] + r * math.cos(ang), p[1] + r * math.sin(ang))
                    if via_ok(net, v, vd, vdr) and (r == 0 or seg_clear(net, Lp, p, v, w)):
                        out.append((v, r))
                if len(out) >= 6:
                    break
            return out

        cands = []
        WL = lambda L: w if not L.startswith("In") else max(w, INNER_MIN_W)
        def cand(kind, segs, vias):
            cands.append({"net": net, "kind": kind, "segs": segs, "vias": vias, "via": [vd, vdr],
                          "len": sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q, L, ww in segs), "nvias": len(vias)})
        # 1. via near each end, straight run on one signal layer (a layer an end is on needs no via there)
        for L in SIG:
            ea, ez = ends(pa, la, L), ends(pz, lz, L)
            for va, ra in ea:
                done = False
                for vz, rz in ez:
                    s_, e_ = va or pa, vz or pz
                    if seg_clear(net, L, s_, e_, w):
                        segs = ([[pa, va, la, WL(la)]] if va and ra else []) + ([[vz, pz, lz, WL(lz)]] if vz and rz else [])
                        cand("straight", segs + [[s_, e_, L, WL(L)]], [v for v in (va, vz) if v])
                        done = True
                        break
                if done:
                    break
        # 2. one free point m within 1.5 mm of the run: a bend (same layer) or a single via (layer change)
        x0, x1 = min(pa[0], pz[0]) - 1.5, max(pa[0], pz[0]) + 1.5
        y0, y1 = min(pa[1], pz[1]) - 1.5, max(pa[1], pz[1]) + 1.5
        grid = [(x0 + i * 0.25, y0 + j * 0.25) for i in range(int((x1 - x0) / 0.25) + 1)
                for j in range(int((y1 - y0) / 0.25) + 1)]
        grid.sort(key=lambda m: math.hypot(m[0] - pa[0], m[1] - pa[1]) + math.hypot(pz[0] - m[0], pz[1] - m[1]))
        found = 0
        for m in grid:
            if found >= 3:
                break
            if la == lz and la in SIG:
                if seg_clear(net, la, pa, m, w) and seg_clear(net, la, m, pz, w):
                    cand("bend", [[pa, m, la, WL(la)], [m, pz, la, WL(la)]], []); found += 1
            elif la in SIG and lz in SIG:
                if via_ok(net, m, vd, vdr) and seg_clear(net, la, pa, m, w) and seg_clear(net, lz, m, pz, w):
                    cand("one-via", [[pa, m, la, WL(la)], [m, pz, lz, WL(lz)]], [m]); found += 1
        cands.sort(key=lambda c: (c["nvias"], c["len"]))
        if cands:
            res.append({"open": [net, la, pa, lz, pz, da, dz], "cands": cands[:4]})
    json.dump(res, open(out, "w"), indent=1)
    print("plan: %d quick-fixable opens" % len(res))


def apply(board, cand_path, idx):
    b, cu, planes = load(board)
    c = json.load(open(cand_path))[idx]
    net = b.FindNet(c["net"])
    added = []
    def track(p, q, layer, w):
        if math.hypot(q[0] - p[0], q[1] - p[1]) < 1e-4:
            return
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(nm(p[0]), nm(p[1]))); t.SetEnd(pcbnew.VECTOR2I(nm(q[0]), nm(q[1])))
        t.SetWidth(nm(w)); t.SetLayer(layer); t.SetNet(net); b.Add(t); added.append(t.m_Uuid.AsString())
    def addvia(p):
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(pcbnew.VECTOR2I(nm(p[0]), nm(p[1])))
        v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetWidth(nm(c["via"][0])); v.SetDrill(nm(c["via"][1])); v.SetNet(net); b.Add(v)
        added.append(v.m_Uuid.AsString())
    for v in c["vias"]:
        addvia(v)
    for p, q, Ln, w in c["segs"]:
        track(p, q, b.GetLayerID(Ln), w)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    b.Save(board)
    print("applied %s (%s): %d items" % (c["net"], c["kind"], len(added)))
    print("ADDED " + json.dumps(added))


if __name__ == "__main__":
    try:
        if sys.argv[1] == "plan":
            plan(*sys.argv[2:5])
        else:
            apply(sys.argv[2], sys.argv[3], int(sys.argv[4]))
        code = 0
    except Exception as e:
        import traceback; traceback.print_exc(); code = 1
    sys.stdout.flush(); sys.stderr.flush()
    os._exit(code)
