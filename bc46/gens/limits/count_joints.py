import json, sys, pcbnew
out = {}
for tag, p in (("fc46", "gens/fc9/fin"), ("esc46", "gens/esc3/fin"), ("aio8L", "gens/aio4/start0")):
    b = pcbnew.LoadBoard(p + "/BC46.kicad_pcb"); j = n = 0; lines = set(); area = 0
    for f in b.GetFootprints():
        nm = str(f.GetFPID().GetLibItemName())
        if nm.startswith(("Pad_", "MountingHole", "Fiducial")) or f.IsExcludedFromBOM() or f.IsDNP(): continue
        n += 1; lines.add((f.GetValue(), nm))
        for q in f.Pads():
            if q.GetAttribute() == pcbnew.PAD_ATTRIB_SMD or q.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
                if q.GetNumber(): j += 1
                if q.IsOnLayer(pcbnew.F_Paste) or q.IsOnLayer(pcbnew.B_Paste): area += pcbnew.ToMM(q.GetSize().x) * pcbnew.ToMM(q.GetSize().y)
    out[tag] = {"fitted": n, "lines": len(lines), "joints": j, "paste_mm2": round(area)}
json.dump(out, open("gens/limits/joints.json", "w")); print(out)
