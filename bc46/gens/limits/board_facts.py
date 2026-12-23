"""Measured facts of a board file: copper coverage per layer, FET / shunt / wire-pad positions, tallest bodies per face,
part list. Read-only; writes <out.json>.   $K tools/kpy.py gens/limits/board_facts.py <pcb> <out.json>"""
import json, math, os, sys
import pcbnew
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "loop"))
import check_stack as cs
T = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
bb = b.GetBoardEdgesBoundingBox()
W, H = T(bb.GetWidth()), T(bb.GetHeight())
out = {"board": sys.argv[1], "w": W, "h": H, "thickness": T(b.GetDesignSettings().GetBoardThickness()), "cover": {}}
A = (W - 0.1) * (H - 0.1)
for ly in b.GetEnabledLayers().CuStack():
    s = pcbnew.SHAPE_POLY_SET()
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.IsOnLayer(ly) and z.HasFilledPolysForLayer(ly):
            s.BooleanAdd(z.GetFilledPolysList(ly))
    za = s.Area() / 1e12
    for t in b.GetTracks():
        if t.GetClass() != "PCB_VIA" and t.IsOnLayer(ly):
            t.TransformShapeToPolygon(s, ly, 0, 5000, pcbnew.ERROR_INSIDE)
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(ly) and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                p.TransformShapeToPolygon(s, ly, 0, 5000, pcbnew.ERROR_INSIDE)
    s.Simplify()
    out["cover"][b.GetLayerName(ly)] = [round(za / A, 3), round(s.Area() / 1e12 / A, 3)]
pos = lambda o: [round(T(o.GetPosition().x) - 100, 2), round(T(o.GetPosition().y) - 100, 2)]
out["fets"] = {f.GetReference(): pos(f) + ["B" if f.IsFlipped() else "F"] for f in b.GetFootprints() if f.GetValue().startswith("SiZ340")}
out["wires"] = {f.GetReference(): pos(f) + [str(f.GetFPID().GetLibItemName()), f.GetValue()] for f in b.GetFootprints()
                if str(f.GetFPID().GetLibItemName()) in ("Pad_3x4mm", "Pad_1.6x2.4mm")}
out["shunt"] = {f.GetReference(): pos(f) for f in b.GetFootprints() if f.GetReference() == "R1"}
faces = {"F": [], "B": []}
parts = {}
for f in b.GetFootprints():
    n = str(f.GetFPID().GetLibItemName())
    if n.startswith("Fiducial"):
        continue
    h, src = cs.height_of(f)
    faces["B" if f.IsFlipped() else "F"].append((h if h is not None else -1, f.GetReference(), n))
    parts[n] = parts.get(n, 0) + 1
out["tallest"] = {k: sorted(v, reverse=True)[:8] for k, v in faces.items()}
out["unknown_height"] = [x for v in faces.values() for x in v if x[0] < 0]
out["parts"] = parts
nv = {}
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        k = "%.2f/%.2f" % (T(t.GetWidth(pcbnew.F_Cu)), T(t.GetDrillValue())); nv[k] = nv.get(k, 0) + 1
out["vias"] = nv
json.dump(out, open(sys.argv[2], "w"), indent=1)
print(json.dumps({k: out[k] for k in ("w", "h", "cover", "tallest", "unknown_height", "vias")}))
