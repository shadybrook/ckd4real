"""Build the balloon-net L1 board inside KiCad's Python (pcbnew).

    <kicad python> hw/pcb.py place|extract|apply|check

place:   new 4-layer board from hw/out/netlist.json (board_spec.py): outline, footprints,
         nets, In1 GND plane, In2 +3V3 plane, net classes, silk labels; reports courtyard overlaps.
extract: dump pads/zones for hw/route_grid.py -> hw/out/route_in.json
apply:   add hw/out/route_out.json tracks and vias, pour GND on F/B, fill, save.
hw/build.py runs the whole chain (spec, place, extract, route, apply, DRC, fab files).
"""
import json
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
BOARD = os.environ.get("BOARD", "L1")          # L1 flight board, or S1 Iridium power board (hw/build.py S1)
OUT = os.path.join(HERE, "out" if BOARD == "L1" else "out-" + BOARD.lower())
NAME = "balloon-net-" + BOARD
PCB = os.path.join(OUT, NAME + ".kicad_pcb")
PRO = os.path.join(OUT, NAME + ".kicad_pro")
FPLIB = os.environ.get("KICAD_FPLIB", "")
LOCAL = os.path.join(HERE, "lib")
MM, TO = pcbnew.FromMM, pcbnew.ToMM
OX, OY = 100.0, 100.0
DEFAULT = dict(track=0.15, clearance=0.15, via=0.45, drill=0.25)
POWER = dict(track=0.5, clearance=0.15, via=0.6, drill=0.3)
RAIL = dict(track=0.3, clearance=0.15, via=0.6, drill=0.3)
LAYERS = (("F.Cu", "F_Cu"), ("In1.Cu", "In1_Cu"), ("In2.Cu", "In2_Cu"), ("B.Cu", "B_Cu"))


def P(x, y):
    return pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))


def nl():
    return json.load(open(os.path.join(OUT, "netlist.json")))


def write_project(n):
    def cls(name, d, prio):
        return {"name": name, "priority": prio, "track_width": d["track"], "clearance": d["clearance"],
                "via_diameter": d["via"], "via_drill": d["drill"], "microvia_diameter": 0.3, "microvia_drill": 0.1,
                "diff_pair_width": 0.2, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "wire_width": 6,
                "bus_width": 12, "line_style": 0, "schematic_color": "rgba(0, 0, 0, 0.000)",
                "pcb_color": "rgba(0, 0, 0, 0.000)"}
    pro = json.load(open(PRO)) if os.path.exists(PRO) else {}
    pro.setdefault("meta", {"filename": NAME + ".kicad_pro", "version": 3})
    dset = pro.setdefault("board", {}).setdefault("design_settings", {})
    dset.setdefault("rules", {}).update({
        "min_clearance": 0.15, "min_track_width": 0.1, "min_copper_edge_clearance": 0.3,
        "min_via_diameter": 0.45, "min_through_hole_diameter": 0.25, "min_via_annular_width": 0.05,
        "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25})
    sev = dset.setdefault("rule_severities", {})
    sev["missing_courtyard"] = "error"
    sev["lib_footprint_issues"] = "ignore"        # Wio-E5 lives in the project library
    sev["lib_footprint_mismatch"] = "ignore"
    pro["net_settings"] = {"classes": [cls("Default", DEFAULT, 2147483647), cls("Power", POWER, 0), cls("Rail", RAIL, 1)],
                           "meta": {"version": 4},
                           "netclass_patterns": [{"netclass": "Power", "pattern": x} for x in n["power_nets"]]
                           + [{"netclass": "Rail", "pattern": x} for x in n["rail_nets"]]}
    json.dump(pro, open(PRO, "w"), indent=2)


def zone(board, layer, net, W, H, inset, priority, rc):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net)
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(MM(0.2))
    z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.2))
    z.SetThermalReliefSpokeWidth(MM(0.3))
    o = z.Outline()
    o.NewOutline()
    for x, y in outline_pts(W - 2 * inset, H - 2 * inset, max(0.0, rc - inset)):
        o.Append(MM(OX + inset + x), MM(OY + inset + y))
    board.Add(z)
    return z


def outline_pts(W, H, rc, seg=8):
    import math
    pts = []
    for cx, cy, a0 in ((W - rc, rc, -90), (W - rc, H - rc, 0), (rc, H - rc, 90), (rc, rc, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg)
            pts.append((cx + rc * math.cos(a), cy + rc * math.sin(a)))
    return pts


def keepout(board, rect, layers, name):
    z = pcbnew.ZONE(board)
    z.SetIsRuleArea(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowZoneFills(False)
    ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls)
    z.SetZoneName(name)
    o = z.Outline()
    o.NewOutline()
    x0, y0, x1, y1 = rect
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        o.Append(MM(OX + x), MM(OY + y))
    board.Add(z)


def place():
    n = nl()
    W, H = n["board"]["size"]
    rc = n["board"]["corner_r"]
    write_project(n)
    board = pcbnew.NewBoard(PCB)
    board.SetCopperLayerCount(4)
    ds = board.GetDesignSettings()
    ds.m_TrackMinWidth = MM(0.1)
    ds.m_ViasMinSize = MM(0.45)
    ds.m_MinThroughDrill = MM(0.25)
    ds.m_CopperEdgeClearance = MM(0.3)
    pts = outline_pts(W, H, rc)
    for i in range(len(pts)):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(MM(0.1))
        s.SetStart(P(*pts[i]))
        s.SetEnd(P(*pts[(i + 1) % len(pts)]))
        board.Add(s)
    nets = {}
    for name in n["nets"]:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        nets[name] = ni
    rects = {}
    for p in n["parts"]:
        lib, name = p["fp"].split(":")
        libdir = os.path.join(LOCAL, lib + ".pretty") if lib == "BalloonNet" else os.path.join(FPLIB, lib + ".pretty")
        fp = pcbnew.FootprintLoad(libdir, name)
        if fp is None:
            raise SystemExit("footprint not found: " + p["fp"])
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(p["ref"])
        fp.SetValue(p["value"])
        for k, v in (("LCSC", p["lcsc"]), ("MPN", p["mpn"]), ("Manufacturer", p["mfr"])):
            if v:
                fp.SetField(k, v)
                fp.GetField(k).SetVisible(False)
        if not p["bom"]:
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)
        if p["value"] == "DNP":
            fp.SetDNP(True)
        fp.SetPosition(P(p["x"], p["y"]))
        fp.SetOrientationDegrees(p["rot"])
        fp.Reference().SetLayer(pcbnew.F_Fab)
        if p["fp"].startswith("TestPoint"):            # wire pads: label them on the silkscreen
            v = fp.Value()
            v.SetLayer(pcbnew.F_SilkS)
            v.SetVisible(True)
            v.SetTextSize(pcbnew.VECTOR2I(MM(0.8), MM(0.8)))
            v.SetTextThickness(MM(0.12))
            if p["x"] < 5:                          # left-edge wire pads: label to the right
                v.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
                v.SetPosition(P(p["x"] + 1.9, p["y"]))
            else:
                v.SetPosition(P(p["x"], p["y"] + (1.7 if p["y"] < H / 2 else -1.8)))
        else:
            fp.Value().SetLayer(pcbnew.F_Fab)
        board.Add(fp)
        for pad in fp.Pads():
            net = p["pins"].get(pad.GetNumber())
            if net:
                pad.SetNet(nets[net])
        fp.BuildCourtyardCaches()
        poly = fp.GetCourtyard(pcbnew.F_CrtYd)
        bb = poly.BBox() if poly.OutlineCount() else fp.GetBoundingBox(False)
        rects[p["ref"]] = (TO(bb.GetLeft()) - OX, TO(bb.GetTop()) - OY, TO(bb.GetRight()) - OX, TO(bb.GetBottom()) - OY)
    # planes
    zone(board, pcbnew.In1_Cu, nets["GND"], W, H, 0.3, 0, rc)
    # In2: routed signals (no +3V3 plane; +3V3 is a routed 0.3 mm rail)
    # no copper on F.Cu under the Wio-E5 body (its underside has bare test pads)
    if n["board"].get("wio_keepout", True):
        u1 = next(p for p in n["parts"] if p["ref"] == "U1")
        keepout(board, (u1["x"] - 4.6, u1["y"] - 4.6, u1["x"] + 4.6, u1["y"] + 4.6), [pcbnew.F_Cu], "U1_body")
    # title on the back
    t = pcbnew.PCB_TEXT(board)
    t.SetText(n["board"].get("title", "balloon-net L1  LoRa relay + sand doser"))
    t.SetLayer(pcbnew.B_SilkS)
    t.SetMirrored(True)
    t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))
    t.SetTextThickness(MM(0.15))
    t.SetPosition(P(W / 2, H / 2))
    board.Add(t)
    board.Save(PCB)
    bad = []
    refs = sorted(rects)
    for i, a in enumerate(refs):
        ra = rects[a]
        if ra[0] < 0 or ra[1] < 0 or ra[2] > W or ra[3] > H:
            bad.append((a, "off board", tuple(round(v, 2) for v in ra)))
        for b in refs[i + 1:]:
            rb = rects[b]
            if not (ra[2] <= rb[0] or rb[2] <= ra[0] or ra[3] <= rb[1] or rb[3] <= ra[1]):
                bad.append((a, b, tuple(round(v, 2) for v in ra), tuple(round(v, 2) for v in rb)))
    json.dump({k: [round(v, 3) for v in r] for k, r in rects.items()}, open(os.path.join(OUT, "courtyards.json"), "w"))
    print("placed %d parts on %gx%g mm; courtyard problems: %d" % (len(rects), W, H, len(bad)))
    for b in bad:
        print("  ", b)


def _outline(poly):
    out = []
    for k in range(poly.OutlineCount()):
        ch = poly.Outline(k)
        out.append([(round(TO(ch.CPoint(i).x) - OX, 4), round(TO(ch.CPoint(i).y) - OY, 4)) for i in range(ch.PointCount())])
    return out


def extract():
    board = pcbnew.LoadBoard(PCB)
    n = nl()
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
    pads = []
    for fp in board.GetFootprints():
        fx, fy = TO(fp.GetPosition().x) - OX, TO(fp.GetPosition().y) - OY
        for pd in fp.Pads():
            rec = {"ref": fp.GetReference(), "num": pd.GetNumber(), "net": pd.GetNetname(),
                   "x": round(TO(pd.GetPosition().x) - OX, 4), "y": round(TO(pd.GetPosition().y) - OY, 4),
                   "drill": round(TO(min(pd.GetDrillSize().x, pd.GetDrillSize().y)) / 2, 4) if pd.HasHole() else 0,
                   "npth": pd.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH, "layers": {}}
            rel = pd.GetFPRelativePosition()
            rec["gate_xy"] = (round(fx + TO(rel.x), 4), round(fy + TO(rel.y), 4))
            for lname, attr in LAYERS:
                ly = getattr(pcbnew, attr)
                if pd.IsOnLayer(ly) and pd.FlashLayer(ly) and not rec["npth"]:
                    poly = pcbnew.SHAPE_POLY_SET()
                    pd.TransformShapeToPolygon(poly, ly, 0, MM(0.002), pcbnew.ERROR_OUTSIDE)
                    rec["layers"][lname] = _outline(poly)
            pads.append(rec)
    areas = []
    zones = [(z, "") for z in board.Zones()]
    for fp in board.GetFootprints():          # footprint keep-outs too (U.FL "top_keepout")
        zones += [(z, fp.GetReference()) for z in fp.Zones()]
    for z, ref in zones:
        if z.GetIsRuleArea():
            areas.append({"ref": ref, "layers": [board.GetLayerName(l) for l in z.GetLayerSet().Seq() if pcbnew.IsCopperLayer(l)],
                          "no_tracks": z.GetDoNotAllowTracks(), "no_vias": z.GetDoNotAllowVias(), "poly": _outline(z.Outline())})
    json.dump({"board": n["board"], "power_nets": n["power_nets"], "rail_nets": n["rail_nets"], "pours": [],
               "plane_nets": n["plane_nets"], "copper_layers": 4, "first_nets": n.get("first_nets", []), "pads": pads, "tracks": [], "vias": [], "areas": areas},
              open(os.path.join(OUT, "route_in.json"), "w"))
    print("extracted %d pads, %d rule areas" % (len(pads), len(areas)))


def apply_routes():
    board = pcbnew.LoadBoard(PCB)
    n = nl()
    W, H = n["board"]["size"]
    r = json.load(open(os.path.join(OUT, "route_out.json")))
    for t in list(board.GetTracks()):
        board.Delete(t)
    for t in r["tracks"]:
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(P(t["x1"], t["y1"]))
        tr.SetEnd(P(t["x2"], t["y2"]))
        tr.SetWidth(MM(t["w"]))
        tr.SetLayer(getattr(pcbnew, t["layer"].replace(".", "_")))
        tr.SetNet(board.FindNet(t["net"]))
        board.Add(tr)
    for v in r["vias"]:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(P(v["x"], v["y"]))
        via.SetWidth(MM(v["d"]))
        via.SetDrill(MM(v["drill"]))
        via.SetNet(board.FindNet(v["net"]))
        board.Add(via)
    have = {(z.GetLayer(), z.GetNetname()) for z in board.Zones() if not z.GetIsRuleArea()}
    for lname, net in n["pours_after"].items():
        layer = getattr(pcbnew, lname.replace(".", "_"))
        if (layer, net) not in have:
            zone(board, layer, board.FindNet(net), W, H, 0.3, 1, n["board"]["corner_r"])
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
    print("applied %d tracks, %d vias; poured GND on F/B" % (len(r["tracks"]), len(r["vias"])))


{"place": place, "extract": extract, "apply": apply_routes}[sys.argv[1]]()
