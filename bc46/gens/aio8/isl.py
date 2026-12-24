import sys,os,pcbnew
b=pcbnew.LoadBoard(sys.argv[1]); T=lambda v:pcbnew.ToMM(v)-100
vs=[t for t in b.GetTracks() if t.GetClass()=="PCB_VIA" and t.GetNetname()=="GND"]
pd=[(f.GetReference()+"."+p.GetNumber(),p) for f in b.GetFootprints() for p in f.Pads() if p.GetNetname()=="GND"]
for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname()!="GND": continue
    for l in z.GetLayerSet().Seq():
        ps=z.GetFilledPolysList(l)
        for i in range(ps.OutlineCount()):
            o=pcbnew.SHAPE_POLY_SET(ps.Outline(i)); n=sum(1 for v in vs if v.IsOnLayer(l) and o.Collide(v.GetPosition(),v.GetWidth(pcbnew.F_Cu)//2)); th=[r for r,p in pd if p.IsOnLayer(l) and o.Collide(p.GetPosition(),50000)]
            if n==0: bb=ps.Outline(i).BBox(); print(b.GetLayerName(l),"island no via, %.2f mm2"%(o.Area()/1e12),"x %.2f..%.2f y %.2f..%.2f"%(T(bb.GetLeft()),T(bb.GetRight()),T(bb.GetTop()),T(bb.GetBottom())),"pads",th[:6])
sys.stdout.flush(); os._exit(0)
