"""Add hand-computed escape tracks (locked, so tools/nego.* keeps them; tools/nego_escape.py --unlock clears that).
    <KiCad python> tools/kpy.py tools/nego_escape.py <board> <net> <layer> <width> x1,y1 x2,y2 ...   (board mm)
    <KiCad python> tools/kpy.py tools/nego_escape.py <board> <net> --unlock <layer>"""
import os, sys, pcbnew
f, net = sys.argv[1:3]; b = pcbnew.LoadBoard(f)
if sys.argv[3] == "--unlock":
    n = 0
    for t in b.GetTracks():
        if t.GetNetname() == net and t.GetClass() != "PCB_VIA" and b.GetLayerName(t.GetLayer()) == sys.argv[4] and t.IsLocked():
            t.SetLocked(False); n += 1
    print("unlocked", n)
else:
    P = lambda s: pcbnew.VECTOR2I(*[pcbnew.FromMM(float(v) + 100) for v in s.split(",")]); pts = sys.argv[5:]
    code = b.FindNet(net)
    for p, q in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(p)); t.SetEnd(P(q)); t.SetWidth(pcbnew.FromMM(float(sys.argv[4]))); t.SetLayer(b.GetLayerID(sys.argv[3])); t.SetNet(code); t.SetLocked(True); b.Add(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); print("added", len(pts) - 1)
b.Save(f); sys.stdout.flush(); os._exit(0)
